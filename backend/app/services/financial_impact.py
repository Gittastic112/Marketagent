"""Read-only comparison of reviewed evidence with the latest saved DCF."""
from datetime import datetime
from math import isfinite

from sqlalchemy import select

from app.models.dcf import DcfAssumptionSet
from app.schemas.valuation_inputs import DcfAssumptionVersionWrite
from app.services.assumption_versions import preview_assumption_version
from app.services.dated_financial_inputs import RESEARCH_ZONE, dated_financial_inputs
from app.services.draft_source_proposal import SUPPORTED, resolve_selections
from app.services.valuation_review import saved_version_receipt


def financial_impact(db, model):
    day = datetime.now(RESEARCH_ZONE).date()
    version = db.scalar(select(DcfAssumptionSet).where(DcfAssumptionSet.valuation_model_id == model.id)
                        .order_by(DcfAssumptionSet.created_at.desc(), DcfAssumptionSet.id.desc()).limit(1))
    result = dict(model_id=model.id, assumption_set_id=version.id if version else None, as_of=day,
                  currency=version.cash_flow_currency if version else None, status="held", inputs=[], notes=[])

    def hold(reason):
        result["notes"].append(reason)
        return result

    if not version or version.is_stale or not version.outputs or not version.cash_flow_currency:
        return hold("Review the saved model, its currency and any stale assumptions first.")
    receipt = saved_version_receipt(version)
    if receipt.get("financial_scenario"):
        return hold("The saved version has an explicit dated scenario. Review it separately.")
    if (receipt.get("valuation_date") or "") > day.isoformat():
        return hold("The saved research date is in the future.")
    report = dated_financial_inputs(db, model.company_id, valuation_date=day)
    if report["truncated"]:
        return hold("Source history is incomplete. Review the financial records.")
    fields = ("starting_revenue", "cash") if model.model_type in {"fcff_dcf", "distressed"} else ("net_income",)
    rows = {row["metric"]: row for row in report["rows"]}
    refs = []
    for field in fields:
        row = rows.get(SUPPORTED[field][0])
        if not row or not row["sources"] or getattr(version, field) is None:
            continue
        if row["status"] != "available" or row["selected_revision_id"] is None:
            return hold(f"Resolve the period, publication, units or conflicting values for {field.replace('_', ' ')}.")
        refs.append(dict(kind="source_fact_revision", id=row["selected_revision_id"], target_field=field))
    if not refs:
        return hold("No comparable promoted financial inputs were found.")
    prior = {s["ref"]["target_field"]: s for s in receipt.get("sources") or []}
    updates = {}
    for binding in resolve_selections(db, model.company_id, version.cash_flow_currency, day, refs, report=report):
        if binding["status"] != "eligible":
            return hold(binding["reason"])
        field = binding["ref"]["target_field"]
        source = binding["source"]
        previous = prior.get(field, {}).get("source") or {}
        end = str(rows[binding["metric"]]["effective_at"])
        if previous and (str(previous.get("publication_date") or "") > str(source["publication_date"]) or
                         previous["period"].get("accounting_basis") != source["period"].get("accounting_basis")):
            return hold("The financial source is older or uses a different accounting basis.")
        amount = binding["normalized_value"]
        if amount == getattr(version, field):
            continue
        updates[field] = amount
        result["inputs"].append(dict(field=field, saved=getattr(version, field), proposed=amount,
            revision_id=source["revision_id"], href=source["href"], end=end,
            published=source["publication_date"], claim_type=source["claim_type"]))
    if not updates:
        return {**result, "status": "unchanged", "notes": ["Comparable promoted inputs match the saved values."]}
    if len({r["end"] for r in result["inputs"]}) > 1:
        return hold("Changed figures refer to different period ends. Review them separately.")
    try:
        request = DcfAssumptionVersionWrite(base_assumption_set_id=version.id,
            base_assumption_set_updated_at=version.updated_at, valuation_date=day, **updates)
        preview = preview_assumption_version(db, model, request)
    except (ValueError, ArithmeticError):
        return hold("Source selections or model inputs need review before recalculation.")
    old = (preview["previous_output"] or {}).get("intrinsic_value_per_share")
    new = (preview["proposed_output"] or {}).get("intrinsic_value_per_share")
    if old is None or new is None or not isfinite(new - old):
        return hold("A comparable per-share result is unavailable. Review the model diagnostics.")
    return {**result, "status": "preview", "saved": old, "proposed": new, "per_share_change": new - old,
            "notes": [w["message"] for w in preview["diagnostics"] if w.get("message")]}
