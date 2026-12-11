"""Recheck retained public SEC CompanyFacts in an empty, in-memory database."""
import argparse
import hashlib
import json
import re
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Company, FinancialExtractionCandidate, RawDocument
from app.services.sec_xbrl_extractor import MAX_COMPANY_FACTS_BYTES, SEC_COMPANY_FACTS_URL, company_sec_cik, extract_xbrl_candidates


MARKET_ZONE = ZoneInfo("America/New_York")


class ReplayError(ValueError):
    """A safe diagnostic about the selected public source or the replay."""


class StoredResponse:
    def __init__(self, url, body):
        self.url = url
        self.body = body

    def get(self, url, **kwargs):
        if url != self.url:
            raise ReplayError("Extractor requested a different source.")
        return self

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def retained_snapshot(source, company_id, url, as_of):
    scope = (RawDocument.company_id == company_id, RawDocument.document_type == "xbrl_facts",
             RawDocument.url == url, RawDocument.raw_payload_json["provider"].as_string() == "SEC EDGAR")
    payload = select(RawDocument.id, RawDocument.content_hash, RawDocument.raw_payload_json).where(*scope)
    if as_of is None:
        return source.execute(payload.order_by(RawDocument.id.desc()).limit(1)).one_or_none()

    stop = datetime.combine(as_of + timedelta(days=1), time.min, tzinfo=MARKET_ZONE).astimezone(UTC)
    candidates = select(RawDocument.id, RawDocument.raw_payload_json["retrieved_at"].as_string()).where(
        *scope, RawDocument.ingested_at < stop, RawDocument.created_at < stop)
    latest = None
    for document_id, timestamp in source.execute(candidates):
        try:
            retrieved = datetime.fromisoformat(timestamp)
        except (TypeError, ValueError):
            continue
        if retrieved.tzinfo is not None and retrieved < stop:
            key = (retrieved, document_id)
            if latest is None or key > latest:
                latest = key
    if latest is None:
        return None
    return source.execute(payload.where(RawDocument.id == latest[1])).one()


def replay(source, ticker, *, as_of=None):
    companies = source.execute(select(Company.id, Company.cik, Company.currency, Company.market,
        Company.regulatory_id_type, Company.regulatory_id).where(
        Company.ticker == ticker, Company.market == "US", Company.active.is_(True))).all()
    if len(companies) != 1:
        raise ReplayError("Expected one active US company.")
    company = companies[0]
    issuer_cik = company_sec_cik(company)
    if not issuer_cik or not re.fullmatch(r"[0-9]{1,10}", issuer_cik):
        raise ReplayError("Expected a valid SEC issuer identity.")
    cik = issuer_cik.zfill(10)
    url = SEC_COMPANY_FACTS_URL.format(cik=cik)
    snapshot = retained_snapshot(source, company.id, url, as_of)
    if snapshot is None:
        if as_of is not None:
            raise ReplayError(f"No retained native SEC snapshot was verified by {as_of} for this issuer.")
        raise ReplayError("No retained native SEC snapshot for this issuer.")
    metadata = snapshot.raw_payload_json
    body = metadata.get("companyfacts")
    if not isinstance(body, dict) or str(body.get("cik", "")).zfill(10) != cik or metadata.get("source_url") != url:
        raise ReplayError("Stored payload identity does not match the requested source.")
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if len(canonical) > MAX_COMPANY_FACTS_BYTES:
        raise ReplayError("Retained payload exceeds the native extractor's supported size.")
    digest = hashlib.sha256(canonical).hexdigest()
    if (metadata.get("payload_sha256") != digest
            or snapshot.content_hash not in {f"sec-companyfacts:{digest}", f"sec-companyfacts:{company.id}:{digest}"}):
        raise ReplayError("Stored content digest does not match the full canonical payload.")

    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as scratch:
            issuer = Company(ticker=ticker, name=ticker, market="US", currency=company.currency, cik=cik)
            scratch.add(issuer)
            scratch.commit()
            stored = StoredResponse(url, body)
            inputs = {"http_get": stored.get, "user_agent": "Local stored-evidence replay review@invalid.test"}
            first = extract_xbrl_candidates(scratch, issuer.id, **inputs)
            repeat = extract_xbrl_candidates(scratch, issuer.id, **inputs)
            candidates = scratch.scalar(select(func.count()).select_from(FinancialExtractionCandidate))
            snapshots = scratch.scalar(select(func.count()).select_from(RawDocument))
            if as_of is not None:
                for locator in scratch.scalars(select(FinancialExtractionCandidate.source_locator_json)):
                    try:
                        end = date.fromisoformat(locator["end"])
                        filed = date.fromisoformat(locator["filed"])
                    except (KeyError, TypeError, ValueError) as exc:
                        raise ReplayError("A selected filing or period date cannot be verified.") from exc
                    if not end <= filed <= as_of:
                        raise ReplayError("A selected filing or period falls outside the requested cutoff.")
            if candidates == 0 or snapshots != 1:
                raise ReplayError("Expected one scratch snapshot with extractable observations.")
            if (first["fetched_count"], first["created_count"], first["skipped_existing_count"]) != (candidates, candidates, 0):
                raise ReplayError("Initial extraction did not reconcile to the stored candidate count.")
            if (repeat["fetched_count"], repeat["created_count"], repeat["skipped_existing_count"]) != (candidates, 0, candidates):
                raise ReplayError("A repeated extraction changed the scratch candidate set.")
    finally:
        engine.dispose()
    return {"ticker": ticker, "company_id": company.id, "cik": cik, "original_url": url,
            "retained_document_id": snapshot.id, "retrieved_at": metadata.get("retrieved_at"),
            "canonical_bytes": len(canonical), "payload_sha256": digest,
            "selected_fiscal_years": first["selected_fiscal_years"], "missing_core_metrics_by_year": first["missing_core_metrics_by_year"],
            "first_created": candidates, "repeat_created": repeat["created_count"], "repeat_duplicates": repeat["skipped_existing_count"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", action="append", required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, help="Use only originals known by the end of this New York date.")
    args = parser.parse_args()
    if args.as_of and args.as_of > datetime.now(MARKET_ZONE).date():
        parser.error("--as-of must be today or earlier in America/New_York.")
    from app.db.session import SessionLocal
    report = {"checked_at": datetime.now(UTC).isoformat(), "mode": "retained_source_replay", "issuers": []}
    if args.as_of:
        report.update(as_of=args.as_of.isoformat(), cutoff_timezone=MARKET_ZONE.key)
    with SessionLocal() as source:
        if source.get_bind().dialect.name == "postgresql":
            source.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        for ticker in dict.fromkeys(args.ticker):
            try:
                report["issuers"].append(replay(source, ticker, as_of=args.as_of))
            except ReplayError as exc:
                report["issuers"].append({"ticker": ticker, "error": str(exc)})
    print(json.dumps(report, indent=2))
    return int(any("error" in item for item in report["issuers"]))


if __name__ == "__main__":
    raise SystemExit(main())
