"""Supplemental evidence for a user-selected model revision. No automatic substitutions."""
from datetime import datetime

from sqlalchemy import select

from app.models.dcf import DcfAssumptionSet
from app.services.dated_financial_inputs import RESEARCH_ZONE, dated_financial_inputs
from app.services.draft_source_proposal import SUPPORTED, resolve_selections
from app.services.filing_balance_context import cash_proof
from app.services.financial_review_plan import build_financial_review_plan
from app.services.input_bridges import claim_status, compare_balances, debt_bridge, trade_change
from app.services.valuation_review import saved_version_receipt


def resolve_version_sources(db, model, currency, day, refs, *, lock=False, report=None):
    report = report or dated_financial_inputs(db, model.company_id, valuation_date=day)
    cash = next((ref for ref in refs if ref["target_field"] == "cash"), None)
    proof, balances = None, {}
    if cash and model.company:
        source = next((s for r in report["rows"] if r["metric"] == "cash" for s in r["sources"]
                       if s["revision_id"] == cash["id"] == r["selected_revision_id"]), None)
        if source and source["unit"] == currency:
            proof, balances = cash_proof(db, model.company, source, day, lock=lock)
    selected = resolve_selections(db, model.company_id, currency, day, refs, report=report, cash_context=proof)
    return selected, proof, balances


def input_review(db, model):
    day = datetime.now(RESEARCH_ZONE).date()
    version = db.scalar(select(DcfAssumptionSet).where(DcfAssumptionSet.valuation_model_id == model.id)
        .order_by(DcfAssumptionSet.created_at.desc(), DcfAssumptionSet.id.desc()).limit(1))
    if not version or not model.company or not version.cash_flow_currency:
        raise ValueError("This review requires a saved version, company and currency.")
    currency = version.cash_flow_currency
    receipt = saved_version_receipt(version)
    blocked = (version.is_stale or not version.outputs or receipt.get("financial_scenario")
               or (receipt.get("valuation_date") or "") > day.isoformat())
    report = dated_financial_inputs(db, model.company_id, valuation_date=day)
    rows = {r["metric"]:r for r in report["rows"]}
    fields = ["starting_revenue","cash"] if model.model_type in {"fcff_dcf","distressed"} else ["net_income"]
    refs = [dict(kind="source_fact_revision", target_field=field, id=rows[SUPPORTED[field][0]]["selected_revision_id"])
            for field in fields if rows.get(SUPPORTED[field][0],{}).get("selected_revision_id")]
    bindings, proof, balances = resolve_version_sources(db,model,currency,day,refs,report=report)
    by_field = {item["ref"]["target_field"]:item for item in bindings}
    choices = []
    for field in fields:
        binding = by_field.get(field, {})
        row = rows.get(SUPPORTED[field][0],{})
        saved = getattr(version,field)
        value = binding.get("normalized_value")
        source = binding.get("source") or next(iter(row.get("sources",[])),{})
        reason = binding.get("reason") or "Inspect the missing or competing financial source."
        eligible = False
        if blocked:
            reason = "Review the saved date, stale inputs or explicit scenario before changing a base version."
        elif field == "cash" and not proof:
            reason = ("Missing exact consolidated cash instant. Obtain the original filing, issuer context, "
                      "unit, accession and matching cash amount at the balance date.")
        elif binding.get("status") == "eligible" and saved is not None:
            eligible = saved != value
            reason = ("The validated value equals the saved amount." if not eligible else
                "Cash and cash equivalents only. The saved basis may include investments. Select only to model this narrower scope."
                if field == "cash" else "Use the promoted annual consolidated source in full model units.")
        choices.append(dict(field=field, saved=saved, proposed=value if binding.get("status") == "eligible" else None,
            eligible=eligible, reason=reason, href=source.get("href"), end=row.get("effective_at"),
            published=source.get("publication_date"), revision_id=source.get("revision_id"), claim_type=source.get("claim_type")))
    def period(end):
        return {name:value for (instant,name),value in balances.items() if instant == end}
    end = proof["instant"] if proof else None
    start = max((date for date,_ in balances if end and date < end), default=None)
    closing, opening = period(end), period(start)
    plan = build_financial_review_plan(db,model.company_id,as_of=day)
    checklist = []
    for entry in plan["periods"]:
        for item in entry["fields"]:
            metric, evidence = item["metric"],item["recorded_source"]
            action = item["action"]
            if metric in {"employee_options_value","minority_interests","preferred_stock"}:
                claim = claim_status(metric,(evidence or {}).get("value"),bool(evidence),bool(version.diluted_shares))
                if not claim["supported"]:
                    action = claim["reason"]
            checklist.append(dict(year=entry["year"],metric=metric,status=item["status"],action=action,
                href=(evidence or next(iter(item["source_links"]),{})).get("href")))
    return dict(comparisons=compare_balances(opening, closing, currency, version.cash, version.debt),
        open_count=sum(item["status"] != "recorded_with_source" for item in checklist),
        model_id=model.id, company_id=model.company_id, base_id=version.id, updated_at=version.updated_at,
        as_of=day, currency=currency, fields=choices, proof=proof, facts=list(closing.values())+list(opening.values()),
        debt=debt_bridge(closing,currency), trade=trade_change(opening,closing,currency),
        checklist=checklist,truncated=plan["truncated"] or report["truncated"])
