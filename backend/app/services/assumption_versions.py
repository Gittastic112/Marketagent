"""Create calculation versions from an owned model and an optional optimistic basis."""
from datetime import UTC, date, datetime
import hashlib
import json
from math import isfinite

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company
from app.models.dcf import DcfAssumptionSet, DcfDecisionLog, ValuationModel
from app.schemas.valuation_inputs import DcfAssumptionSetCreate, DcfAssumptionSetWrite, DcfAssumptionVersionWrite
from app.services.assumption_diff_service import AssumptionDiffService
from app.services.dcf import calculate_dcf, require_finite_dcf_result
from app.services.valuation_context import company_calculation_context, saved_model_selection_warnings
from app.services.assumption_provenance import required_fields_by_model, unavailable_discount_component
from app.services.valuation_review import saved_version_receipt, version_receipt_data


COMMAND_FIELDS = {"base_assumption_set_id", "base_assumption_set_updated_at", "submission_id",
                  "preview_hash", "change_reason", "valuation_date", "financial_scenario", "selected_revisions"}
OUTPUT_FIELDS = ("enterprise_value", "equity_value", "intrinsic_value_per_share", "terminal_value_pct_of_ev")


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False).encode()).hexdigest()


class AssumptionVersionConflict(ValueError):
    pass


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _prepare(db, model, request):
    previous = db.scalar(select(DcfAssumptionSet).where(
        DcfAssumptionSet.valuation_model_id == model.id
    ).order_by(DcfAssumptionSet.created_at.desc(), DcfAssumptionSet.id.desc()).limit(1)
        .execution_options(populate_existing=True))
    if request.base_assumption_set_id is not None:
        expected = request.base_assumption_set_updated_at
        if (previous is None or previous.id != request.base_assumption_set_id
                or expected is None or _utc(previous.updated_at) != _utc(expected)):
            raise AssumptionVersionConflict("Saved assumptions changed. Reload the latest version before saving; your submitted inputs were not written.")
        inputs = {field: getattr(previous, field) for field in DcfAssumptionSetCreate.model_fields}
        # A reviewed resave produces a fresh calculation, not a copied stale receipt.
        inputs.update(is_stale=False, stale_reason=None, stale_event_id=None)
        inputs.update(request.model_dump(exclude_unset=True, exclude=COMMAND_FIELDS))
    else:
        inputs = request.model_dump(exclude=COMMAND_FIELDS)
    inputs["valuation_model_id"] = model.id
    basis = _dated_version_basis(db, model, request, previous, inputs)
    validated = DcfAssumptionSetWrite.model_validate(inputs)
    return previous, validated.model_dump(), basis


def _dated_version_basis(db, model, request, previous, inputs):
    prior = saved_version_receipt(previous) if previous and request.base_assumption_set_id else {}
    day = request.valuation_date.isoformat() if request.valuation_date else prior.get("valuation_date")
    scenario = prior.get("financial_scenario")
    prior_inputs = {r["target_field"]: r["scenario"] for r in (scenario or {}).get("rows", [])}
    if "financial_scenario" in request.model_fields_set:
        from app.services.first_valuation import model_financial_scenario

        replacement = request.financial_scenario
        fields = {entry.target_field for entry in replacement.inputs} if replacement else set()
        for field in prior_inputs.keys() - fields:
            if field not in request.model_fields_set or inputs.get(field) is not None:
                raise AssumptionVersionConflict(f"{field}: replace the dated assumption or explicitly clear its value.")
        scenario = None
        if replacement:
            for entry in replacement.inputs:
                if entry.target_field in request.model_fields_set and inputs.get(entry.target_field) != entry.value:
                    raise AssumptionVersionConflict(f"{entry.target_field}: the submitted amount differs from the dated scenario.")
            scenario, issues = model_financial_scenario(db, model.company, replacement, model.model_type, inputs, set())
            if issues:
                raise AssumptionVersionConflict(" ".join(issues))
    elif scenario:
        if day != scenario["valuation_date"] or inputs.get("cash_flow_currency") != previous.cash_flow_currency:
            raise AssumptionVersionConflict("Review the dated scenario against the new valuation date or currency.")
        for field, entry in prior_inputs.items():
            if inputs.get(field) != entry["value"]:
                raise AssumptionVersionConflict(f"{field}: supply a revised dated scenario for the changed amount.")

    scenario_fields = {r["target_field"] for r in (scenario or {}).get("rows", [])}
    selections = {ref.target_field:ref.model_dump() for ref in request.selected_revisions}
    if selections:
        from app.services.dated_financial_inputs import RESEARCH_ZONE
        supported = {"starting_revenue","cash"} if model.model_type in {"fcff_dcf","distressed"} else {"net_income"}
        if (not model.company_id or previous.is_stale or not previous.outputs or scenario
                or not set(selections) <= supported or request.valuation_date > datetime.now(RESEARCH_ZONE).date()
                or (prior.get("valuation_date") or "") > day):
            raise AssumptionVersionConflict("Review the saved model, date, source scope or scenario before changing inputs.")
    refs = [s["ref"] for s in prior.get("sources") or [] if s["ref"]["target_field"] not in scenario_fields | set(selections)
            and inputs.get(s["ref"]["target_field"]) == s["normalized_value"]]
    refs.extend(selections.values())
    sources = []
    if refs:
        from app.services.valuation_bridges import resolve_version_sources
        sources, _, _ = resolve_version_sources(db,model,inputs["cash_flow_currency"],date.fromisoformat(day),
                                                 refs, lock=bool(request.preview_hash))
        ends = set()
        for source in sources:
            field = source["ref"]["target_field"]
            if source["status"] != "eligible":
                raise AssumptionVersionConflict(source.get("reason") or "The selected evidence is unavailable.")
            if field in selections:
                original = source["source"]
                if (inputs.get(field) is None or inputs[field] == source["normalized_value"]
                        or (field == "cash" and not original["locator"].get("original_instance"))):
                    raise AssumptionVersionConflict("Require a changed, comparable input with an exact source context.")
                inputs[field] = source["normalized_value"]
                ends.add(original["period"]["end"])
            if inputs.get(field) != source["normalized_value"]:
                raise AssumptionVersionConflict("A dated input changed. Review the source or enter a new explicit assumption.")
        if len(ends) > 1:
            raise AssumptionVersionConflict("Review different financial periods separately.")
    return {"valuation_date": day, "sources": sources, "financial_scenario": scenario}


def preview_assumption_version(db, model, request):
    previous, inputs, basis = _prepare(db, model, request)
    result = _preview(model, request, previous, inputs, basis)
    if request.selected_revisions:
        _attribute(result, model, request, previous, inputs, basis)
    return result


def _attribute(result, model, request, previous, inputs, basis):
    def estimate(preview, key):
        return (preview.get(key) or {}).get("intrinsic_value_per_share")

    old, new = estimate(result, "previous_output"), estimate(result, "proposed_output")
    if old is None or new is None or not isfinite(new-old):
        raise AssumptionVersionConflict("The per-share results cannot be compared on the saved basis.")
    drivers = []
    for ref in request.selected_revisions:
        single = dict(inputs)
        for other in request.selected_revisions:
            if other.target_field != ref.target_field:
                single[other.target_field] = getattr(previous,other.target_field)
        after = estimate(_preview(model,request,previous,single,basis),"proposed_output")
        if after is None or not isfinite(after-old):
            raise AssumptionVersionConflict("A selected input cannot be isolated.")
        drivers.append(dict(field=ref.target_field, revision_id=ref.id, change=after-old))
    result["bridge"] = dict(drivers=drivers, total=new-old, interaction=new-old-sum(d["change"] for d in drivers),
        wacc_start=previous.wacc_start, wacc_terminal=previous.wacc_terminal, tax_rate=previous.tax_rate)
    return result["bridge"]


def _preview(model, request, previous, inputs, basis):
    missing = sorted(field for field in required_fields_by_model()[model.model_type]
        if (inputs.get(field) is None or inputs.get(field) == "" or inputs.get(field) == {})
        and not unavailable_discount_component(field, inputs.get(field), inputs, model.model_type))
    digest_basis = {"model_id": model.id, "model_type": model.model_type,
        "base_id": previous.id if previous else None,
        "base_updated_at": _utc(previous.updated_at).isoformat() if previous else None,
        "valuation_date": request.valuation_date, "inputs": inputs}
    if basis["financial_scenario"] or basis["sources"]:
        digest_basis["financial_basis"] = basis
    output = None
    diagnostics = []
    if not missing:
        try:
            output, projections, _ = calculate_dcf(DcfAssumptionSet(id=0, **inputs), model_type=model.model_type, include_sensitivity=False,
                **company_calculation_context(model.company))
            diagnostics = [item for item in output.warnings_json or [] if isinstance(item, dict)]
            require_finite_dcf_result(output, projections, model.model_type)
        except (ValueError, ArithmeticError):
            output = None
            diagnostics.append({"severity": "blocking", "module": "calculation_range",
                "message": "The proposed calculation cannot produce finite principal values. Review the inputs."})
    def summary(value):
        if value is None:
            return None
        return {key: getattr(value, key) if isinstance(getattr(value, key), (int, float))
            and isfinite(getattr(value, key)) else None for key in OUTPUT_FIELDS}
    blocked = any(item.get("severity") in {"critical", "blocking"} for item in diagnostics)
    ready = output is not None and not missing and not blocked
    previous_result = previous.outputs if previous else None
    previous_warnings = previous_result.warnings_json if previous_result else None
    previous_safe = bool(previous and not previous.is_stale and previous.diluted_shares and previous.diluted_shares > 0
        and isinstance(previous_warnings, list) and all(isinstance(item, dict)
        and item.get("severity") in {"info", "watch", "warning"} for item in previous_warnings))
    digest = _hash({**digest_basis, "proposed_output": summary(output), "diagnostics": diagnostics})
    return dict(model_id=model.id, base_assumption_set_id=previous.id if previous else None,
        base_assumption_set_updated_at=previous.updated_at if previous else None,
        valuation_date=basis["valuation_date"], financial_scenario=basis["financial_scenario"], preview_hash=digest, ready=ready,
        missing_fields=missing, changes=[dict(field=field, previous=getattr(previous, field) if previous else None,
            proposed=inputs.get(field)) for field in AssumptionDiffService.DIFF_FIELDS
            if (getattr(previous, field) if previous else None) != inputs.get(field)],
        previous_output=summary(previous_result) if previous_safe else None, proposed_output=summary(output) if ready else None,
        diagnostics=diagnostics, currency=inputs.get("cash_flow_currency"), limitations=[
            "Unsaved deterministic calculation. Inputs remain User Assumptions; preview is not source approval.",
            "Valuation date labels the research basis; it does not reconstruct historical market data or alter source selection.",
            "Scenario ranges, sensitivities and memo interpretations must be checked against the saved version.",
        ])


def create_assumption_version(db: Session, model: ValuationModel, request: DcfAssumptionVersionWrite) -> DcfAssumptionSet:
    if model.company_id and (request.base_assumption_set_id or request.financial_scenario):
        # Source publication takes this lock. Keep the reviewed evidence stable through the saved receipt.
        db.execute(select(Company.id).where(Company.id == model.company_id).with_for_update()).one()
    # Model lock serializes the receipt check and atomic save, including retries.
    db.execute(select(ValuationModel.id).where(ValuationModel.id == model.id).with_for_update()).one()
    fingerprint = _hash(request.model_dump(mode="json", exclude_unset=True))
    receipt_type = f"version_save:{request.submission_id}" if request.submission_id else None
    if receipt_type:
        receipt = db.scalar(select(DcfDecisionLog).where(DcfDecisionLog.valuation_model_id == model.id,
            DcfDecisionLog.decision_type == receipt_type))
        if receipt:
            if json.loads(receipt.user_note or "{}").get("request_hash") != fingerprint:
                raise AssumptionVersionConflict("This save request was already used with different inputs. Preview again before saving.")
            return db.get(DcfAssumptionSet, receipt.assumption_set_id)
    if request.selected_revisions and not request.preview_hash:
        raise AssumptionVersionConflict("Preview the sourced change before saving it.")
    previous, inputs, basis = _prepare(db, model, request)
    if inputs.get("diluted_shares") is None:
        raise ValueError("Explicit positive diluted shares are required. No one-share fallback is allowed.")
    if request.preview_hash:
        preview = _preview(model, request, previous, inputs, basis)
        if preview["preview_hash"] != request.preview_hash:
            raise AssumptionVersionConflict("Inputs or saved basis changed after preview. Preview the current proposal before saving.")
        if not preview["ready"]:
            raise ValueError("Resolve the required inputs and blocking diagnostics before saving this preview.")
        if request.selected_revisions:
            basis["bridge"] = _attribute(preview,model,request,previous,inputs,basis)
    row = DcfAssumptionSet(**inputs)
    # Attaching the row adds it to the model's version history immediately.
    if saved_model_selection_warnings(row, model=model):
        raise ValueError("This company's financial classification requires an equity-based model. FCFF assumptions were not saved.")
    row.valuation_model = model
    db.add(row)
    db.flush()
    try:
        output, projections, sensitivities = calculate_dcf(row, model_type=model.model_type,
            **company_calculation_context(model.company))
        require_finite_dcf_result(output, projections, model.model_type)
    except ArithmeticError:
        raise ValueError("The calculation exceeds the supported numeric range. Review the inputs before saving.") from None
    db.add(output)
    db.add_all(projections)
    db.add_all(sensitivities)
    AssumptionDiffService.generate_change_logs(db, row)
    if receipt_type or basis["financial_scenario"] or basis["sources"]:
        db.add(DcfDecisionLog(valuation_model_id=model.id, assumption_set_id=row.id,
            decision_type=receipt_type or f"version_save:assumptions-{row.id}", user_note=json.dumps({"request_hash": fingerprint,
                "previous_assumption_set_id": previous.id if previous else None,
                "reason": request.change_reason, "preview_hash": request.preview_hash,
                **basis})))
    return row


def version_receipts(db, model):
    receipts = db.scalars(select(DcfDecisionLog).where(DcfDecisionLog.valuation_model_id == model.id,
        DcfDecisionLog.decision_type.like("version_save:%"))
        .order_by(DcfDecisionLog.created_at.desc(), DcfDecisionLog.id.desc()).limit(100)).all()
    result = []
    for receipt in receipts:
        snapshot = version_receipt_data(receipt)
        result.append(dict(assumption_set_id=receipt.assumption_set_id, saved_at=receipt.created_at,
            **{key: snapshot.get(key) for key in ("previous_assumption_set_id", "valuation_date", "reason",
                                                  "preview_hash", "draft_id", "sources", "financial_scenario", "bridge")}))
    return result
