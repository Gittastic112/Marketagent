"""Export recorded local review decisions on native public SEC CompanyFacts.

From the repository root with backend dependencies and a configured database:
PYTHONPATH=backend python backend/scripts/export_financial_review_labels.py --ticker AAPL --ticker NVDA > /tmp/sec-review-labels.json
"""
import argparse
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
import json
import math
import re

from sqlalchemy import String, cast, func, select, text

from app.models import Company, FinancialExtractionCandidate as Candidate, RawDocument, SourceFactRevision as Revision
from app.services.sec_xbrl_extractor import (
    COMPONENT_CONCEPTS, COMPONENT_EXTRACTION_METHOD, EXTRACTION_METHOD,
    SEC_COMPANY_FACTS_URL, US_GAAP_MAPPING, ANNUAL_DURATION_METRICS,
)

ISSUERS = {"AAPL": "0000320193", "NVDA": "0001045810", "META": "0001326801", "GOOGL": "0001652044"}
METHODS = {EXTRACTION_METHOD: US_GAAP_MAPPING, COMPONENT_EXTRACTION_METHOD: COMPONENT_CONCEPTS}
DECISIONS = {"reviewed", "promoted", "overridden", "rejected"}
SERIES_LIMIT = 1024 * 1024


def _day(value):
    try:
        parsed = date.fromisoformat(value)
        return parsed if parsed.isoformat() == value else None
    except (TypeError, ValueError):
        return None


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _observations(db, document_id, concept, unit):
    # Read only this public tag and unit. Never deserialize the multi-megabyte
    # CompanyFacts object or an oversized untrusted series in the client.
    series = RawDocument.raw_payload_json[("companyfacts", "facts", "us-gaap", concept, "units", unit)]
    value = db.scalar(select(func.substr(cast(series, String), 1, SERIES_LIMIT + 1)).where(RawDocument.id == document_id))
    if not isinstance(value, str) or len(value) > SERIES_LIMIT:
        return {}
    try:
        points = json.loads(value)
    except (ValueError, RecursionError):
        return {}
    result = defaultdict(set)
    for point in points if isinstance(points, list) else []:
        if not isinstance(point, dict) or point.get("dimensions") or point.get("segment") or not _number(point.get("val")):
            continue
        key = tuple(point.get(k) for k in ("accn", "form", "filed", "start", "end"))
        if all(k is None or isinstance(k, str) for k in key):
            result[key].add(point["val"])
    return result


def _candidates(db, company_id):
    loc = Candidate.source_locator_json
    scalar_keys = ("type", "namespace", "concept", "start", "end", "form", "filed", "accession", "unit",
                   "source_url", "payload_sha256", "claim_type")
    origin = loc["value_override"]
    return db.execute(select(
        Candidate.id, Candidate.raw_document_id, Candidate.extraction_method, Candidate.metric_code,
        Candidate.review_status, Candidate.value, Candidate.unit.label("candidate_unit"), Candidate.updated_at,
        Candidate.fiscal_year, Candidate.period_type,
        *(loc[k].as_string().label(k) for k in scalar_keys), loc["fact_value"].label("fact_value"),
        loc["dimensions"].label("dimensions"), loc["segment"].label("segment"),
        origin["original_recorded"].as_boolean().label("original_recorded"),
        origin["original_value"].label("original_value"), origin["original_unit"].as_string().label("original_unit"),
        Revision.id.label("revision_id"), Revision.company_id.label("revision_company"),
        Revision.raw_document_id.label("revision_document"), Revision.fact_key.label("revision_metric"),
        Revision.effective_at, Revision.value.label("revision_value"), Revision.unit.label("revision_unit"),
        Revision.period_type.label("revision_period"), Revision.claim_type.label("revision_claim"), Revision.observed_at,
    ).outerjoin(Revision, Revision.financial_candidate_id == Candidate.id).where(
        Candidate.company_id == company_id, Candidate.extraction_method.in_(METHODS),
        Candidate.review_status.in_(DECISIONS)).order_by(
            Candidate.raw_document_id, loc["concept"].as_string(), loc["unit"].as_string(), Candidate.id)).mappings()


def _label(db, row, ticker, company_id, docs, series_cache):
    doc = docs.get(row.raw_document_id)
    metric, concept, unit = row.metric_code, row.concept, row.unit
    if (not doc or row.type != "xbrl_fact" or row.namespace != "us-gaap"
            or METHODS[row.extraction_method].get(concept) != metric or row.source_url != doc.url
            or row.payload_sha256 != doc.digest or row.dimensions or row.segment
            or unit != ("shares" if metric in {"basic_shares", "diluted_shares"} else "USD")
            or row.claim_type not in (None, "Fact", "Source Summary", "User Assumption")
            or not isinstance(row.accession, str) or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", row.accession)
            or row.form not in {"10-K", "10-K/A"} or row.period_type != "annual"):
        return None
    start, end, filed = _day(row.start), _day(row.end), _day(row.filed)
    if (not end or not filed or filed < end or row.fiscal_year != end.year
            or (metric in ANNUAL_DURATION_METRICS and (not start or not 350 <= (end - start).days + 1 <= 380))
            or (metric not in ANNUAL_DURATION_METRICS and row.start is not None)):
        return None
    key = (doc.id, concept, unit)
    if key not in series_cache:
        # The query groups candidates by document, tag and unit. Discard the
        # preceding series so memory use does not grow with all source files.
        series_cache.clear()
        series_cache[key] = _observations(db, *key)
    values = series_cache[key].get((row.accession, row.form, row.filed, row.start, row.end), set())
    if len(values) != 1 or not _number(row.fact_value) or row.fact_value not in values:
        return None
    original = next(iter(values))
    overridden = row.claim_type == "User Assumption" or row.review_status == "overridden" or row.original_recorded is not None
    if overridden:
        if (row.original_recorded is not True or not _number(row.original_value)
                or row.original_value != original or row.original_unit != unit
                or row.claim_type != "User Assumption"):
            return None
    elif row.value != original or row.candidate_unit != unit:
        return None
    if not _number(row.value) or row.candidate_unit not in (unit, f"{unit} million", f"{unit} billion", f"{unit} thousand"):
        return None
    promoted = row.review_status == "promoted"
    if bool(row.revision_id) != promoted:
        return None
    if promoted and (row.revision_company != company_id or row.revision_document != doc.id or row.revision_metric != metric
                     or row.revision_value != row.value or row.revision_unit != row.candidate_unit
                     or row.effective_at != end or row.revision_period != row.period_type
                     or row.revision_claim != ("User Assumption" if overridden else "Fact")):
        return None
    rejected = row.review_status == "rejected"
    decision = "override_recorded" if overridden else "accepted_as_extracted"
    if rejected:
        decision = "rejected_proposal"
    accepted = row.review_status in {"promoted", "reviewed"}
    dates = [doc.ingested_at, row.updated_at, *([row.observed_at] if promoted else [])]
    if any(not isinstance(v, datetime) for v in dates):
        return None
    available = max(v.astimezone(UTC) if v.tzinfo else v.replace(tzinfo=UTC) for v in dates)
    return {
        "ticker": ticker, "issuer_cik": ISSUERS[ticker], "accession": row.accession, "form": row.form,
        "filed": row.filed, "period_start": row.start, "period_end": row.end, "source_url": doc.url,
        "payload_sha256": doc.digest, "issuer_period_group": f"{ISSUERS[ticker]}:{row.end}",
        "concept": concept, "proposed_metric": metric, "original_value": original, "original_unit": unit,
        "decision": decision, "stored_status": row.review_status,
        "accepted_metric": metric if decision == "accepted_as_extracted" else None,
        "accepted_value": row.value if accepted else None,
        "reviewer_value": row.value if overridden and not rejected else None,
        "review_value_unit": row.candidate_unit if not rejected else None,
        "review_value_claim": None if rejected else ("User Assumption" if overridden else "Source Summary"),
        "label_available_by": available.isoformat(),
    }


def export_review_labels(session, tickers):
    # A Core connection avoids autoflushing any unrelated pending ORM changes.
    db = session.connection()
    selected = sorted(set(tickers))
    if not selected or not set(selected).issubset(ISSUERS):
        raise ValueError("Specify at least one supported issuer ticker.")
    counts = Counter(dict.fromkeys(("scoped_candidates", "outside_native_scope", "unreviewed", "unverified",
                                    "conflicting", "duplicate", "emitted"), 0))
    groups = defaultdict(list)
    unmatched = []
    for ticker in selected:
        issuers = db.execute(select(Company.id, Company.cik, Company.regulatory_id_type, Company.regulatory_id)
            .where(Company.ticker == ticker, Company.market == "US")).all()
        cik = ISSUERS[ticker]
        ids = [r.id for r in issuers if str(r.cik or (r.regulatory_id if r.regulatory_id_type == "CIK" else "")).zfill(10) == cik]
        if len(ids) != 1:
            unmatched.append(ticker)
            continue
        company_id, = ids
        classifications = db.execute(select(Candidate.extraction_method, Candidate.review_status, func.count())
            .where(Candidate.company_id == company_id).group_by(Candidate.extraction_method, Candidate.review_status))
        for method, status, n in classifications:
            counts["scoped_candidates"] += n
            if method not in METHODS:
                counts["outside_native_scope"] += n
            elif status not in DECISIONS:
                counts["unreviewed"] += n
        url = SEC_COMPANY_FACTS_URL.format(cik=cik)
        payload = RawDocument.raw_payload_json
        documents = db.execute(select(RawDocument.id, RawDocument.url, RawDocument.content_hash, RawDocument.ingested_at,
            payload["payload_sha256"].as_string().label("digest"), payload["companyfacts"]["cik"].as_string().label("issuer"))
            .where(RawDocument.company_id == company_id, RawDocument.document_type == "xbrl_facts",
                   RawDocument.url == url, payload["source_url"].as_string() == url, payload["provider"].as_string() == "SEC EDGAR"))
        docs = {d.id: d for d in documents if isinstance(d.digest, str) and re.fullmatch(r"[a-f0-9]{64}", d.digest)
                and str(d.issuer).zfill(10) == cik
                and d.content_hash in {f"sec-companyfacts:{d.digest}", f"sec-companyfacts:{company_id}:{d.digest}"}}
        series_cache = {}
        for row in _candidates(db, company_id):
            label = _label(db, row, ticker, company_id, docs, series_cache)
            if label is None:
                counts["unverified"] += 1
                continue
            identity = tuple(label[k] for k in ("issuer_cik", "accession", "form", "filed", "concept", "period_end",
                                                "period_start", "original_unit", "original_value"))
            groups[identity].append(label)
    labels = []
    for identity in sorted(groups):
        records = groups[identity]
        outcomes = {(r["decision"], r["reviewer_value"], r["review_value_unit"]) for r in records}
        if len(outcomes) != 1:
            counts["conflicting"] += len(records)
            continue
        # A pending override and a later recorded acceptance are different labels.
        by_acceptance = defaultdict(list)
        for record in records:
            by_acceptance[record["accepted_value"] is not None].append(record)
        for accepted in sorted(by_acceptance):
            copies = by_acceptance[accepted]
            counts["duplicate"] += len(copies) - 1
            labels.append(min(copies, key=lambda r: (r["label_available_by"], r["payload_sha256"], r["stored_status"])))
    counts["emitted"] = len(labels)
    return {"schema_version": "sec-review-labels-v1", "tickers": selected, "unmatched_tickers": unmatched,
        "counts": dict(counts), "labels": labels, "interpretation": [
            "Recorded application decisions. Reviewer identity and independence are unknown. Rejections supply no correct field or amount.",
            "The digest is cross-checked against the candidate, native document identity and stored digest. The source amount is matched to the retained concept, unit and filing observation. This export does not recompute the whole snapshot digest.",
            "A numerical override records a local User Assumption. Only its current state is exported. A changed value alone supplies no corrected metric label.",
            "label_available_by is the latest of snapshot retrieval, candidate update and promotion recording when present. The exact review time can be unknown.",
            "For issuer holdouts group by CIK. For walk-forward evaluation use filed and label availability times, and keep related accessions, reporting periods and repeated snapshot hashes together."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", choices=sorted(ISSUERS), action="append", required=True)
    args = parser.parse_args()
    from app.db.session import SessionLocal
    with SessionLocal() as db:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        report = export_review_labels(db, args.ticker)
        db.rollback()
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
