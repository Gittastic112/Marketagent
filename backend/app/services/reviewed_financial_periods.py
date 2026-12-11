"""Qualified interim facts stay independent of annual financial statements and valuation inputs."""
from datetime import UTC, date, datetime
from hashlib import sha256
import json
from math import isfinite

from fastapi import HTTPException
from sqlalchemy import func, or_, select

from app.models import FinancialPeriodRevision
from app.schemas.financial_period_history import FinancialPeriodHistoryPage
from app.schemas.source_adapters import SecFilingPeriod
from app.services.sec_filing_periods import select_filing_candidates
from app.services.sec_xbrl_extractor import company_sec_cik


METHOD = "sec_companyfacts_filing_period_v1"


def _reject():
    raise HTTPException(422, "The reviewed period cannot be reproduced from the original issuer filing and CompanyFacts observation.")


def _qualified_row(db, company, candidate, user_id, cache):
    from app.services.source_adapters.workflows import read_filing_period

    locator = candidate.source_locator_json or {}
    selection = SecFilingPeriod(accession=locator["accession"], period_type=candidate.period_type,
                                start=locator.get("start"), end=locator["end"], replay_document_id=candidate.raw_document_id)
    if candidate.raw_document_id not in cache:
        cik = str(company_sec_cik(company) or "").zfill(10)
        cache[candidate.raw_document_id] = read_filing_period(db, company, cik, selection)
    complete, filing_document, excerpt, filing, facts = cache[candidate.raw_document_id]
    metadata = excerpt.raw_payload_json
    if filing_document.url != filing["filing_url"] or str(facts["cik"]).zfill(10) != filing["cik"]:
        _reject()
    cutoff = date.fromisoformat(locator["as_of"])
    key = (candidate.raw_document_id, selection.period_type, selection.start, selection.end, cutoff)
    if key not in cache:
        selected = select_filing_candidates(facts, filing, selection, cutoff)
        cache[key] = {item["metric_code"]: item for item in selected["candidates"]}
    original = cache[key].get(candidate.metric_code)
    if (not original or cutoff < date.fromisoformat(filing["filed"]) or candidate.fiscal_year != original["fiscal_year"]
            or locator.get("payload_sha256") != metadata["payload_sha256"]):
        _reject()
    expected_locator = original["source_locator_json"]
    if any(locator.get(key) != expected for key, expected in expected_locator.items()):
        _reject()
    expected_identity = expected_locator["period_identity"]
    source_unit = original["unit"]
    origin = locator.get("value_override")
    overridden = candidate.review_status == "overridden" or origin is not None
    if overridden:
        changes = origin.get("history", []) if isinstance(origin, dict) else []
        if not changes or changes[-1].get("user_id") != user_id:
            raise HTTPException(403, "Only the author can promote this value override.")
        if (origin.get("original_value") != original["value"] or origin.get("original_unit") != source_unit
                or changes[-1].get("after_value") != candidate.value or changes[-1].get("after_unit") != candidate.unit):
            _reject()
    elif candidate.value != original["value"]:
        _reject()
    if candidate.unit != source_unit or not isfinite(candidate.value):
        _reject()
    start, end = selection.start, selection.end
    scope = {key: expected_identity[key] for key in ("category", "fiscal_year", "fiscal_quarter", "start", "end",
                                                     "accounting_basis", "consolidation_scope", "currency")}
    scope.update(metric=candidate.metric_code, issuer=filing["cik"], source_unit=source_unit)
    scope_hash = sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()
    claim = "User Assumption" if overridden else "Mock Data" if locator.get("claim_type") == "Mock Data" else "Fact"
    return FinancialPeriodRevision(
        company_id=company.id, candidate_id=candidate.id, raw_document_id=candidate.raw_document_id, reviewed_by=user_id,
        filing_document_id=filing_document.id, companyfacts_document_id=complete.id,
        review_scope=f"user:{user_id}" if overridden else "source", scope_hash=scope_hash, claim_type=claim, cik=filing["cik"],
        metric_code=candidate.metric_code, value=candidate.value, unit=candidate.unit, period_type=candidate.period_type,
        fiscal_year=candidate.fiscal_year, fiscal_quarter=filing["fiscal_quarter"], start=start, end=end,
        duration_days=(end - start).days + 1 if start else None, accounting_basis="us-gaap", consolidation_scope="entity-wide",
        currency=expected_identity["currency"], accession=filing["accession"], form=filing["form"],
        published_on=date.fromisoformat(filing["filed"]), recorded_at=datetime.now(UTC), source_url=filing["filing_url"],
        source_locator=dict(locator),
    )


def prepare_period_revisions(db, company, candidates, user_id):
    if not candidates:
        return []
    if not user_id:
        raise HTTPException(401, "A signed-in reviewer is required.")
    cache = {}
    by_filing = {}
    sequences = {}
    prepared = []
    for candidate in candidates:
        try:
            row = _qualified_row(db, company, candidate, user_id, cache)
        except (KeyError, TypeError, ValueError):
            _reject()
        scope = row.scope_hash, row.review_scope
        filing_key = (*scope, row.accession)
        filters = (FinancialPeriodRevision.company_id == company.id, FinancialPeriodRevision.scope_hash == row.scope_hash,
                   FinancialPeriodRevision.review_scope == row.review_scope)
        prior = by_filing.get(filing_key) or db.scalar(select(FinancialPeriodRevision).where(
            *filters, FinancialPeriodRevision.accession == row.accession))
        if prior is not None:
            if (prior.value, prior.unit, prior.form, prior.published_on, prior.claim_type) != (
                    row.value, row.unit, row.form, row.published_on, row.claim_type):
                raise HTTPException(409, "Conflicting reviewed values for the same issuer, metric, period and filing.")
            prepared.append((candidate, prior))
            continue
        if scope not in sequences:
            sequences[scope] = db.scalar(select(func.max(FinancialPeriodRevision.revision_number)).where(*filters)) or 0
        sequences[scope] += 1
        row.revision_number = sequences[scope]
        by_filing[filing_key] = row
        prepared.append((candidate, row))
    return prepared


def store_period_revisions(db, prepared):
    if prepared:
        db.add_all([revision for _, revision in prepared])
        db.flush()
        for candidate, revision in prepared:
            candidate.source_locator_json = {**candidate.source_locator_json, "reviewed_period_revision_id": revision.id}
            candidate.review_status = "promoted"


def period_history(db, company_id, user_id, *, public_on=None, recorded_as_of=None, before_id=None, limit=50):
    table = FinancialPeriodRevision
    query = select(table).where(table.company_id == company_id, or_(table.review_scope == "source", table.reviewed_by == user_id))
    if public_on is not None:
        query = query.where(table.published_on <= public_on)
    if recorded_as_of is not None:
        if recorded_as_of.utcoffset() is None:
            raise HTTPException(422, "The recording cutoff requires a timezone offset.")
        query = query.where(table.recorded_at <= recorded_as_of)
    if before_id is not None:
        query = query.where(table.id < before_id)
    rows = db.scalars(query.order_by(table.id.desc()).limit(limit + 1)).all()
    return FinancialPeriodHistoryPage(items=rows[:limit], next_before_id=rows[limit - 1].id if len(rows) > limit else None)
