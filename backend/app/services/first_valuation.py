"""Preview and atomically confirm the first version of an owned valuation."""
import json
import math
from datetime import datetime
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from app.models import Company, FinancialExtractionCandidate, RawDocument
from app.models.dcf import DcfAssumptionSet, DcfDecisionLog
from app.schemas.first_valuation import FinancialScenarioComparisonRead
from app.schemas.publication import document_publication
from app.services.assumption_versions import OUTPUT_FIELDS, _hash
from app.services.dated_financial_inputs import RESEARCH_ZONE, dated_financial_inputs
from app.services.dcf import calculate_dcf, require_finite_dcf_result
from app.services.draft_source_proposal import SUPPORTED, dated_prior_blockers, resolve_selections
from app.services.sec_xbrl_extractor import company_sec_cik
from app.services.valuation_context import company_calculation_context
from app.services.valuation_setup_draft import ValuationSetupDraftService as Draft


def _accepted_period_inputs():
    """The dated review classified only twelve exact original-source records as complete."""
    receipt = Path(__file__).resolve().parents[3] / "data/reviews/financial-five-input-review-20261112.json"
    try:
        with receipt.open("rb") as stream:
            raw = stream.read(512 * 1024)
    except OSError:
        return {}
    if sha256(raw).hexdigest() != "1d2a4fb5d6d01910b919534f2917841c7ba07c392615a7d56ac820469e950bbe":
        return {}
    return _resolved_receipt_records(raw)


@lru_cache(maxsize=1)
def _resolved_receipt_records(raw):
    review = json.loads(raw)
    resolutions = {(row["ticker"], row["input"], year)
                   for row in review["company_input_matrix"] if row["status"] == "resolved_historical_source_scope"
                   for year in row["fiscal_years"]}
    return {(row["ticker"], row["metric_code"], row["source_locator_json"]["end"]): row
            for row in review["applied_records"] if (row["ticker"], row["metric_code"], row["fiscal_year"]) in resolutions}


def _reviewed_component_day(db, company_id, source, cutoff):
    """Every original in the reviewed calculation must be identifiable and public by the cutoff."""
    components = source["locator"].get("components")
    if not isinstance(components, list) or not 1 <= len(components) <= 32:
        return None
    if any(not isinstance(part, dict) or type(part.get("document_id")) is not int for part in components):
        return None
    ids = {part["document_id"] for part in components}
    if source["document_id"] not in ids:
        return None
    originals = db.execute(select(RawDocument.id, RawDocument.content_hash, RawDocument.url, RawDocument.document_type,
        RawDocument.published_at, RawDocument.raw_payload_json["source_kind"].as_string().label("source_kind"),
        RawDocument.raw_payload_json["publication_precision"].as_string().label("precision"))
        .where(RawDocument.company_id == company_id, RawDocument.id.in_(ids)))
    originals = {doc.id: doc for doc in originals}
    days = []
    for part in components:
        doc = originals.get(part["document_id"])
        if (not doc or not doc.content_hash
                or doc.content_hash != part.get("document_content_hash") or not doc.url
                or doc.url != part.get("document_url") or doc.document_type == "xbrl_facts"):
            return None
        published = document_publication(doc.published_at, doc.document_type, doc.source_kind, doc.precision)
        day = published.astimezone(RESEARCH_ZONE).date() if isinstance(published, datetime) else published
        if day is None or day > cutoff:
            return None
        days.append(day)
    return max(days)


def _historical_comparison(db, company, day, item, report, approved_inputs):
    field = item.target_field
    metric = SUPPORTED[field][0] if field in SUPPORTED else field
    row = next((row for row in report["rows"] if row["metric"] == metric), None)
    held = {"status": "withheld", "reason": "No reviewed complete input matches this period and historical cutoff."}
    if report["truncated"]:
        return {"status": "withheld", "reason": "The evidence scan was truncated. The historical input is withheld."}
    if not row or row["status"] != "available" or row["normalized_value"] is None:
        return held
    source = next((s for s in row["sources"] if s["revision_id"] == row["selected_revision_id"]
                   and s["availability"] == "available_by_date" and s["claim_type"] in {"Fact", "Calculation"}), None)
    if not source:
        return held
    day_published = source["publication_date"]
    if field in SUPPORTED:
        ref = {"kind": "source_fact_revision", "id": source["revision_id"], "target_field": field}
        binding, = resolve_selections(db, company.id, company.currency, day, [ref], report=report)
        if binding["status"] != "eligible":
            return {"status": "withheld", "reason": binding["reason"]}
        basis = f"Consolidated {SUPPORTED[field][1]} {metric.replace('_', ' ')} ({source['period']['accounting_basis']})"
    else:
        # This dated review approved these exact economic scopes. Other records,
        # including financing subtotals and carrying-value proxies, remain the
        # disclosed components visible in the financial evidence checklist.
        locator = source["locator"]
        candidate = db.get(FinancialExtractionCandidate, source["candidate_id"])
        approved = approved_inputs.get((company.ticker, field, item.period_end.isoformat()))
        if (not approved or not candidate or candidate.review_status != "promoted"
                or candidate.raw_document_id != source["document_id"]
                or candidate.period_type != approved["period_type"] or candidate.fiscal_year != approved["fiscal_year"]
                or (source["value"], source["unit"], source["claim_type"]) != (
                    approved["value"], approved["unit"], approved["claim_type"])
                or row["normalized_unit"] != company.currency):
            return held
        cik = (company_sec_cik(company) or "").lstrip("0")
        expected = approved["source_locator_json"]
        if (not cik or any(not part["document_url"].startswith(f"https://www.sec.gov/Archives/edgar/data/{cik}/")
                           for part in expected["components"])
                or any(locator.get(key) != value for key, value in expected.items())):
            return held
        component_day = _reviewed_component_day(db, company.id, source, day)
        if component_day is None:
            return held
        day_published = max(day_published, component_day)
        basis = locator["reviewed_basis"]
    return {"status": "available", "value": row["normalized_value"], "unit": row["normalized_unit"],
            "claim_type": source["claim_type"], "source_href": source["href"], "basis": basis,
            "revision_id": source["revision_id"], "candidate_id": source["candidate_id"],
            "document_id": source["document_id"], "document_hash": db.scalar(select(RawDocument.content_hash).where(
                RawDocument.id == source["document_id"], RawDocument.company_id == company.id)),
            "publication_date": day_published}


def compare_financial_scenario(db, company, command, *, model_preview=False):
    day = command.valuation_date
    scenario_day = command.scenario_as_of or day
    periods = {item.period_end for item in command.inputs}
    reports = {period: dated_financial_inputs(db, company.id, valuation_date=day, period_end=period)
               for period in periods}
    composite_fields = {"capex", "minority_interests", "preferred_stock"}
    approved_inputs = _accepted_period_inputs() if any(i.target_field in composite_fields for i in command.inputs) else {}
    rows = []
    for item in command.inputs:
        historical = _historical_comparison(db, company, day, item, reports[item.period_end], approved_inputs)
        unit = "shares" if item.target_field == "diluted_shares" else company.currency
        reason = None
        if item.evidence_date > scenario_day:
            reason = "The supplied evidence date is after the scenario cutoff."
        elif not unit or item.unit != unit:
            reason = ("The value must be in full shares." if item.target_field == "diluted_shares"
                      else "The company's stored currency is missing or differs from the supplied unit. No conversion was applied.")
        elif item.target_field == "diluted_shares" and item.value <= 0:
            reason = "A diluted share count must be positive."
        elif item.target_field not in {"net_income", "change_in_nwc"} and item.value < 0:
            reason = "This input requires a nonnegative amount on the stated basis."
        scenario = {"basis": item.basis, "provenance": item.provenance, "evidence_date": item.evidence_date,
                    "uses_later_evidence": item.evidence_date > day, "status": "withheld" if reason else "conditional",
                    "value": None if reason else item.value, "unit": None if reason else item.unit, "reason": reason}
        rows.append({"target_field": item.target_field, "period_end": item.period_end,
                     "historical": historical, "scenario": scenario})
    return {"company_id": company.id, "valuation_date": day, "scenario_as_of": scenario_day, "rows": rows,
            "limitations": ["Historical values require preserved, reviewed originals available by the historical cutoff.",
                "Scenario values are user assumptions for the stated periods. Supplied provenance is unverified.",
                ("The model uses the explicit scenario amounts. Each historical result retains its own disposition."
                 if model_preview else "This comparison saves no data and calculates no valuation. Other model inputs remain unassessed.")]}


def model_financial_scenario(db, company, command, model_type, values, sources):
    comparison = compare_financial_scenario(db, company, command, model_preview=True)
    scenario = FinancialScenarioComparisonRead.model_validate(comparison).model_dump(mode="json")
    issues = []
    for row in scenario["rows"]:
        field = row["target_field"]
        entry = row["scenario"]
        if field in sources:
            issues.append(f"{field}: select either the dated source or the scenario as the model input.")
        elif model_type == "financial_services" and field not in {"net_income", "diluted_shares"}:
            issues.append(f"{field}: this scenario input does not apply to the financial services model.")
        elif entry["status"] != "conditional":
            issues.append(f"{field}: {entry['reason']}")
        elif entry["unit"] != ("shares" if field == "diluted_shares" else values.get("cash_flow_currency")):
            issues.append(f"{field}: the scenario unit must match the model's cash flow currency.")
        else:
            values[field] = entry["value"]
    return scenario, issues


def attach_sources(db, draft, command):
    db.refresh(draft, with_for_update=True)
    Draft._assert_mutable(draft)
    Draft._assert_version(draft, command.expected_updated_at)
    refs = [item.model_dump() for item in command.selections]
    bindings = resolve_selections(db, draft.company_id, draft.assumptions_json.get("cash_flow_currency"),
                                  command.valuation_date, refs)
    metadata = dict(draft.source_metadata_json or {})
    if refs:
        metadata["dated_source_proposal"] = {"valuation_date": command.valuation_date.isoformat(),
            "knowledge": command.knowledge, "selections": refs, "bindings": bindings}
    else:
        metadata.pop("dated_source_proposal", None)
    draft.source_metadata_json = metadata
    db.commit()
    db.refresh(draft)
    return draft


def _lease_bridge(command, values, bound_fields, blockers):
    schedule = command.lease_schedule
    if not schedule:
        return None
    if (command.model_type != "fcff_dcf" or "operating_leases" in bound_fields
            or schedule.currency != values.get("cash_flow_currency")
            or not schedule.adjusted_operations or not schedule.excluded_from_debt):
        blockers.append("Use a single FCFF lease basis in model currency. Exclude leases from debt and adjust operating inputs first.")
        return None
    try:
        payments = [amount / (1 + schedule.discount_rate) ** year
                    for year, amount in enumerate(schedule.payments, 1)]
        pv = math.fsum(payments)
        if not math.isfinite(pv):
            raise ArithmeticError
    except ArithmeticError:
        blockers.append("Lease payments or discount rate exceed the supported range.")
        return None
    prior = values.get("operating_leases")
    values["operating_leases"] = pv
    return dict(claim_type="User Assumption", schedule=schedule.model_dump(mode="json"),
                discounted_payments=payments, present_value=pv, prior_deduction=prior,
                equity_change=None if prior is None else prior - pv,
                basis="End-of-year payments discounted at the supplied borrowing rate. Equity change holds enterprise value fixed.")


def _prepare(db, draft, company, command):
    Draft._assert_mutable(draft)
    Draft._assert_version(draft, command.expected_updated_at)
    blockers, diagnostics = [], []
    values = dict(draft.assumptions_json or {})
    metadata = draft.source_metadata_json or {}
    selection = metadata.get("dated_source_proposal") or {}
    refs = selection.get("selections", [])
    bindings = resolve_selections(db, draft.company_id, values.get("cash_flow_currency"), command.valuation_date, refs)
    if refs and (selection["valuation_date"] != command.valuation_date.isoformat() or bindings != selection["bindings"]):
        blockers.append("The selected date or source revision changed. Inspect and apply the sources again.")
    reviewed = set(draft.reviewed_fields_json or [])
    bound_fields = {ref["target_field"] for ref in refs}
    for binding in bindings:
        target = binding["ref"]["target_field"]
        if target != "net_income" and command.model_type == "financial_services":
            blockers.append(f"{target} does not apply to a financial services model.")
        if binding["status"] == "eligible":
            values[target] = binding["normalized_value"]
            reviewed.add(target)
        else:
            values[target] = None
            blockers.append(binding["reason"])
    scenario = None
    if command.financial_scenario:
        scenario, issues = model_financial_scenario(db, company, command.financial_scenario, command.model_type,
                                                  values, bound_fields)
        blockers.extend(issues)
        applied = {row["target_field"] for row in scenario["rows"]}
        reviewed.update(applied)
        bound_fields.update(applied)
    if ("operating_leases" in bound_fields and values.get("operating_leases")
            and not command.lease_basis_confirmed):
        blockers.append("Confirm the lease deduction is excluded from debt and operating inputs are adjusted.")
    lease_bridge = _lease_bridge(command, values, bound_fields, blockers)
    if lease_bridge:
        bound_fields.add("operating_leases")
        reviewed.add("operating_leases")
    effective = SimpleNamespace(assumptions_json=values, source_metadata_json=metadata, reviewed_fields_json=reviewed)
    blockers.extend(Draft._unresolved_fields(effective, command.model_type))
    if Draft._source_basis_changed(db, draft, company, command.model_type):
        blockers.append("Draft sources or review requirements changed. Refresh and review the draft.")
    used = {k for k,v in values.items() if v is not None} - bound_fields
    if command.model_type == "financial_services":
        used &= set(metadata.get("required_fields_by_model", {}).get("financial_services", [])) | {"current_market_price"}
    blockers.extend(dated_prior_blockers(db, draft, company.id, command.valuation_date, used))
    inputs, excluded, summary = {}, [], None
    if not blockers:
        try:
            inputs, excluded = Draft.calculation_inputs(values, command.model_type)
            output, projections, _ = calculate_dcf(DcfAssumptionSet(id=0, **inputs),
                model_type=command.model_type, include_sensitivity=False, **company_calculation_context(company))
            require_finite_dcf_result(output, projections, command.model_type)
            diagnostics = output.warnings_json or []
            blockers.extend(w.get("message") or "Blocking valuation diagnostic" for w in diagnostics
                            if w.get("severity") in {"critical", "blocking"})
            if not blockers:
                summary = {key: getattr(output, key) for key in OUTPUT_FIELDS}
        except HTTPException as exc:
            blockers.append(str(exc.detail))
        except (ValueError, ArithmeticError):
            blockers.append("The proposed valuation cannot produce a finite result. Review the inputs.")
    settings = command.model_dump(mode="json", exclude={"reason", "submission_id", "preview_hash"})
    if command.lease_schedule is None:
        settings.pop("lease_schedule", None)
    if not command.lease_basis_confirmed:
        settings.pop("lease_basis_confirmed", None)
    if not scenario:
        settings.pop("financial_scenario", None)  # Preserve outstanding pre-upgrade preview hashes.
    basis = {"draft": draft.id, "settings": settings, "assumptions": values, "reviewed": sorted(reviewed),
             "provenance": draft.provenance_json, "source_metadata": metadata, "bindings": bindings,
             "classification": company_calculation_context(company), "blockers": blockers, "diagnostics": diagnostics,
             "proposed_output": summary}
    if lease_bridge:
        basis["lease_bridge"] = lease_bridge
    if scenario:
        basis["financial_scenario"] = scenario
    return dict(draft_id=draft.id, valuation_date=command.valuation_date, lease_bridge=lease_bridge, preview_hash=_hash(basis),
                ready=not blockers and summary is not None, blockers=blockers, assumptions=values,
                sources=bindings, financial_scenario=scenario, diagnostics=diagnostics, proposed_output=summary,
                currency=values.get("cash_flow_currency")), inputs, excluded


def preview_first_model(db, draft, command):
    return _prepare(db, draft, db.get(Company, draft.company_id), command)[0]


def confirm_first_model(db, draft, command):
    # Financial publication takes the company lock first. Both transactions use the
    # same order, including when a newer eligible revision has the same value.
    company = db.scalar(select(Company).where(Company.id == draft.company_id).with_for_update()
                        .execution_options(populate_existing=True))
    db.refresh(draft, with_for_update=True)
    request = command.model_dump(mode="json")
    if command.financial_scenario is None:
        request.pop("financial_scenario", None)
    if command.lease_schedule is None:
        request.pop("lease_schedule", None)
    if not command.lease_basis_confirmed:
        request.pop("lease_basis_confirmed", None)
    request_hash = _hash(request)
    key = f"version_save:{command.submission_id}"
    if draft.promoted_model_id:
        receipt = db.scalar(select(DcfDecisionLog).where(
            DcfDecisionLog.valuation_model_id == draft.promoted_model_id, DcfDecisionLog.decision_type == key))
        if receipt:
            stored = json.loads(receipt.user_note or "{}")
            if stored.get("draft_id") == draft.id and stored.get("request_hash") == request_hash:
                return dict(model_id=draft.promoted_model_id, assumption_set_id=receipt.assumption_set_id, replayed=True)
        raise HTTPException(409, "This draft was already saved with a different submission.")
    preview, inputs, excluded = _prepare(db, draft, company, command)
    if not preview["ready"]:
        raise HTTPException(409, "Resolve the first-model preview: " + ", ".join(preview["blockers"]))
    if preview["preview_hash"] != command.preview_hash:
        raise HTTPException(409, "The first-model preview changed or has unresolved inputs. Preview again.")
    snapshot = {"draft_id": draft.id, "request_hash": request_hash, "previous_assumption_set_id": None,
                "valuation_date": command.valuation_date.isoformat(), "preview_hash": command.preview_hash,
                "reason": command.reason, "sources": preview["sources"], "knowledge": command.knowledge,
                "assumption_provenance": jsonable_encoder(draft.provenance_json or {})}
    for source in preview["sources"]:
        field = source["ref"]["target_field"]
        snapshot["assumption_provenance"][field] = {"source_type": "dated_financial_revision", "binding": source}
    if command.lease_basis_confirmed:
        snapshot["lease_basis_confirmed"] = True
    if preview["lease_bridge"]:
        snapshot["assumption_provenance"]["operating_leases"] = {
            "source_type": "lease_schedule", **preview["lease_bridge"]}
    if preview["financial_scenario"]:
        snapshot["financial_scenario"] = preview["financial_scenario"]
        for row in preview["financial_scenario"]["rows"]:
            snapshot["assumption_provenance"][row["target_field"]] = {"source_type": "financial_scenario",
                "claim_type": "User Assumption", "period_end": row["period_end"], **row["scenario"]}
    model, assumption_id = Draft.store_first_model(db, draft, company, command.name, command.description,
        command.model_type, inputs, excluded, (key, snapshot))
    return dict(model_id=model.id, assumption_set_id=assumption_id, replayed=False)
