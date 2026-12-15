"""Replay exact annual filing evidence before offering explicit, atomic review."""
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
import hashlib
import hmac
import json
import secrets
import re
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import get_settings
from app.models import Company, FinancialExtractionCandidate as Candidate, RawDocument
from app.services.financial_receipts import _sources, record_reviews
from app.services.filing_comparison import compare_filings
from app.services.financial_statement_identity import FinancialStatementIdentityService, IDENTITIES
from app.services.sec_xbrl_extractor import (
    COMPARISON_FIELDS, ANNUAL_DURATION_METRICS, COMPONENT_EXTRACTION_METHOD, COMPONENT_METRICS, EXTRACTION_METHOD,
    SEC_COMPANY_FACTS_URL, company_sec_cik, companyfacts_payload_sha256, select_annual_facts,
)


def _locator(row):
    return row.source_locator_json if isinstance(row.source_locator_json, dict) else {}


def _capture(company, document, history):
    """Rehash the stored original, then replay the production selection policy."""
    payload = document.raw_payload_json or {}
    cik = str(company_sec_cik(company) or "")
    if not isinstance(payload, dict) or not cik.isdigit() or company.market != "US":
        return {}
    url = SEC_COMPANY_FACTS_URL.format(cik=cik.zfill(10))
    facts = payload.get("companyfacts")
    if (not isinstance(facts, dict) or str(facts.get("cik")).zfill(10) != cik.zfill(10)
            or payload.get("source_url") != url or document.url != url):
        return {}
    digest = companyfacts_payload_sha256(facts)
    if (digest != payload.get("payload_sha256") or document.content_hash not in
            {f"sec-companyfacts:{company.id}:{digest}", f"sec-companyfacts:{digest}"}):
        return {}
    try:
        native = facts["facts"]["us-gaap"]
        chosen = select_annual_facts(native, company.currency)
        if history is not None:
            history.append(native)
        matched = {}
        for key, item in chosen.items():
            obs = item["observation"]
            unit, concept = item["unit"], item["concept"]
            if (obs.get("form") != "10-K" or not re.fullmatch(r"\d{10}-\d{2}-\d{6}", str(obs.get("accn")))
                    or obs.get("dimensions") or obs.get("segment") or obs.get("restated") or not obs.get("filed")
                    or date.fromisoformat(obs["filed"]) < date.fromisoformat(obs["end"])
                    or (key[0] in ANNUAL_DURATION_METRICS) != bool(obs.get("start"))):
                continue
            values = [r for r in native[concept]["units"][unit] if isinstance(r, dict)
                      and all(r.get(k) == obs.get(k) for k in ("accn", "start", "end", "filed"))]
            if any(r.get("val") != obs["val"] or any(r.get(k) != obs.get(k) for k in COMPARISON_FIELDS)
                   for r in values):
                continue
            matched[key] = dict(type="xbrl_fact", namespace="us-gaap", concept=concept, unit=unit,
                **{name: obs[name] for name in COMPARISON_FIELDS if name in obs},
                fiscal_year=key[1], accession=obs["accn"], form="10-K", start=obs.get("start"),
                end=obs["end"], filed=obs["filed"], fact_value=obs["val"], payload_sha256=digest, source_url=url)
        return matched
    except (TypeError, KeyError, ValueError, AttributeError, OverflowError):
        return {}


def _matches(row, captures):
    loc = _locator(row)
    expected = captures.get(row.raw_document_id, {}).get((row.metric_code, row.fiscal_year))
    method = COMPONENT_EXTRACTION_METHOD if row.metric_code in COMPONENT_METRICS else EXTRACTION_METHOD
    return bool(expected and row.extraction_method == method and row.period_type == "annual"
                and row.confidence_label == "high" and not row.extraction_warnings
                and not any(k in loc for k in ("value_override", "period_review", "dimensions", "segment"))
                and row.unit and row.unit == expected["unit"] and row.value == expected["fact_value"]
                and all(loc.get(k) == v for k, v in expected.items()))


def _identity_holds(rows, currency):
    groups = defaultdict(list)
    for row in rows:
        loc = _locator(row)
        if row.review_status != "rejected" and row.period_type == "annual" and loc.get("accession"):
            groups[(row.fiscal_year, str(loc.get("accession")), str(loc.get("end")))].append(row)
    blocked = set()
    for (year, _, end), group in groups.items():
        period = SimpleNamespace(id=None, year=year, quarter=None, report_date=end, period_type="annual",
            currency=currency, metrics=[SimpleNamespace(metric_name=r.metric_code, unit=r.unit, value=r.value) for r in group])
        result = FinancialStatementIdentityService.evaluate_period(period)
        for rule, check in zip(IDENTITIES, result["checks"], strict=True):
            if check["status"] == "failed":
                blocked.update(r.id for r in group if r.metric_code in rule["required_metrics"])
    return blocked


def _source(row):
    path = "financial-evidence" if row.source_page else "sections"
    return dict(candidate_id=row.id, document_id=row.raw_document_id, metric=row.metric_code,
                value=row.value, unit=row.unit, review_status=row.review_status,
                href=f"/documents/{row.raw_document_id}/{path}?candidate_id={row.id}")


def _classify(row, others, captures, holds):
    loc = _locator(row)
    if loc.get("form") == "10-K/A" or any(_locator(r).get("form") == "10-K/A" for r in others):
        return "amendment", "Compare the original and amendment separately."
    if others:
        if any((r.value, r.unit) != (row.value, row.unit) for r in others):
            return "conflict", "Amounts or units differ. Check the filing dates, scale and scope."
        if any(r.raw_document_id == row.raw_document_id and r.source_page == row.source_page for r in others):
            return "duplicate", "Possible repeat in the same document. Inspect both locations."
        return "related", "Same amount in another record. Verify the period and scope."
    if row.id in holds:
        return "conflict", "The statement does not reconcile. Check the profit and tax lines."
    if not _matches(row, captures):
        return "incomplete", "Check the original, unit, period, scope or source warning individually."
    if row.metric_code in COMPONENT_METRICS:
        return "component", "Matches SEC history. Supporting component only."
    return "statement", "Matches the retained annual SEC observation."


_SESSION_KEY = secrets.token_bytes(32)
_VALID_FOR = timedelta(minutes=15)


def _now():
    return datetime.now(UTC)


def _ticket(company, user, digest, ids, stamp, purpose="review_without_promotion_v1"):
    # The per-process fallback invalidates outstanding local previews on restart.
    configured = get_settings().nextauth_secret
    key = configured.encode() if configured else _SESSION_KEY
    payload = json.dumps([purpose, company, user, digest, sorted(ids), stamp]).encode()
    return stamp + hmac.digest(key, payload, "sha256").hex()[:48]


def queue_preview_token(company, user, digest, ids, issued=None):
    """A queue preview can never be submitted directly as confirmation."""
    stamp = issued or f"{int(_now().timestamp() * 1_000_000):016x}"
    return _ticket(company, user, digest, ids, stamp, purpose="queue_preview_v1")


def review_batch(db, company_id, *, request=None, user_id=None, compare=True, preview=False):
    def read(query):
        return db.execute(query.with_for_update().execution_options(populate_existing=True) if request and not preview else query)
    company = read(select(Company).where(Company.id == company_id)).scalar_one_or_none()
    if not company:
        raise HTTPException(404, "Company not found")
    rows = list(read(select(Candidate).where(Candidate.company_id == company_id).order_by(Candidate.id)).scalars())
    pending = [r for r in rows if r.review_status == "needs_review"]
    documents = {r.raw_document_id for r in (pending if request or not compare else rows) if r.extraction_method in (EXTRACTION_METHOD, COMPONENT_EXTRACTION_METHOD)}
    captures = {}
    history = []
    if documents:
        query = select(RawDocument.id, RawDocument.raw_payload_json, RawDocument.content_hash, RawDocument.url).where(
            RawDocument.id.in_(documents), RawDocument.company_id == company_id,
            RawDocument.document_type == "xbrl_facts").order_by(RawDocument.id)
        for document in read(query):
            captures[document.id] = _capture(company, document, None if request or not compare else history)
    groups = defaultdict(list)
    for row in rows:
        groups[row.metric_code, row.fiscal_year, row.period_type].append(row)
    latest = max((r.fiscal_year for r in rows if r.period_type == "annual" and r.fiscal_year
                  and r.review_status != "rejected" and r.fiscal_year <= date.today().year), default=0)
    holds = _identity_holds(rows, company.currency or "")
    items = []
    for row in pending:
        others = [r for r in groups[row.metric_code, row.fiscal_year, row.period_type] if r.id != row.id]
        kind, reason = _classify(row, others, captures, holds)
        items.append(dict(id=row.id, updated_at=row.updated_at, kind=kind, reason=reason,
            eligible=kind in {"statement", "component"}, historical=bool(row.fiscal_year and row.fiscal_year < latest - 2),
            comparisons=[_source(r) for r in others[:8]]))
    state = [(r.id, r.raw_document_id, r.metric_code, r.fiscal_year, r.period_type, r.value, r.unit, r.review_status,
              r.updated_at, r.source_locator_json, r.source_text, r.source_section, r.source_page, r.extraction_warnings) for r in rows]
    digest = hashlib.sha256(json.dumps([company_id, state, items, _sources(db,company_id,{r.raw_document_id for r in rows},bool(request and not preview))], default=str, sort_keys=True).encode()).hexdigest()
    now = _now()
    micros = int(now.timestamp() * 1_000_000)
    eligible = {i["id"] for i in items if i["eligible"]}
    stamp = f"{micros:016x}"
    if not request:
        fingerprint = _ticket(company_id, user_id, digest, eligible, stamp) if compare else digest
        return dict(company_id=company_id, fingerprint=fingerprint, checked_at=now, items=items,
                    matched_count=len(eligible), exception_count=len(items) - len(eligible),
                    filings=compare_filings(history, company.currency, company_sec_cik(company)) if compare else None)
    selected = set(request.candidate_ids)
    issued = request.fingerprint[:16]
    expected = _ticket(company_id, user_id, digest, eligible if preview else selected, issued)
    valid = hmac.compare_digest(request.fingerprint, expected)
    if preview and not valid:
        valid = hmac.compare_digest(request.fingerprint, queue_preview_token(company_id, user_id, digest, selected, issued))
    if (not user_id or not valid
            or not 0 <= micros - int(issued, 16) < _VALID_FOR.total_seconds() * 1_000_000
            or len(selected) != len(request.candidate_ids) or not selected.issubset(eligible)):
        raise HTTPException(409, "Preview expired or selection or evidence changed. Recheck the sources before confirming.")
    accepted = [r for r in pending if r.id in selected]
    if preview:
        return dict(company_id=company_id, checked_at=now, expires_at=now + _VALID_FOR,
                    fingerprint=_ticket(company_id, user_id, digest, selected, stamp),
                    candidate_ids=sorted(selected), remaining_matches=len(eligible - selected),
                    exception_counts=Counter(i["kind"] for i in items if not i["eligible"]),
                    samples=[dict(**_source(r), fiscal_year=r.fiscal_year) for r in accepted[:3]])
    for row in accepted:
        row.review_status = "reviewed"
        row.source_locator_json = {**_locator(row), "batch_review": {
            "fingerprint": request.fingerprint, "evidence_hash": digest,
            "checked_at": datetime.fromtimestamp(int(issued, 16) / 1_000_000, UTC).isoformat(),
            "at": now.isoformat(), "user_id": user_id, "method": "sec-replay-v1"}}
    record_reviews(db, user_id, accepted, "reviewed", "Confirmed retained SEC observations")
    db.commit()
    return accepted
