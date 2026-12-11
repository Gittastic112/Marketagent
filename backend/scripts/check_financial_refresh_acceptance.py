"""Verify one scheduled financial refresh from stored receipts without fetching or changing data."""
import argparse
from datetime import UTC, date, datetime
import json
import re
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.models import Company, FinancialExtractionCandidate, ProcessingRun, RawDocument
from app.models.dcf import ValuationSetupDraft
from app.models.macro import MacroSeries
from app.models.market_price import MarketPrice
from app.models.user import User
from app.services.filing_guidance_passages import SEC_ORIGINAL, VERSION
from app.services.fred_revision_review import review_for_run
from app.services.macro_ingestion import fred_series_url
from app.services.sec_ingestion import SecFilingMetadata, build_sec_content_hash
from app.services.sec_xbrl_extractor import SEC_COMPANY_FACTS_URL, company_sec_cik, companyfacts_payload_sha256
from app.services.valuation_source_refresh import ANNUAL_FORMS, LOCAL_TIME, RUN_TYPE, WEEKDAYS, ZONE

STEPS = {"FRED DGS10": "fred_ingestion", "FRED NFCI": "fred_ingestion",
         "SEC annual filings": "sec_filing_ingestion", "SEC annual facts": "sec_xbrl_extraction",
         "Prices": "market_data_ingestion", "Draft": None}
PRICE_PROVIDERS = {"alpha_vantage", "fmp", "massive", "nse_mcp", "yfinance_personal"}
PRICE_ERRORS = {"PROVIDER_ENTITLEMENT_REQUIRED", "PROVIDER_NOT_FOUND", "PROVIDER_UNSUPPORTED_IDENTITY",
                "PROVIDER_UNSUPPORTED_SERIES", "PROVIDER_CAPABILITY_UNSUPPORTED", "PROVIDER_INVALID_SYMBOL",
                "MARKET_SYMBOL_MISSING", "PROVIDER_QUOTE_UNAVAILABLE", "PROVIDER_EMPTY_RESPONSE",
                "PROVIDER_NOT_CONFIGURED", "PROVIDER_NOT_SUPPORTED", "PROVIDER_RATE_LIMITED",
                "PROVIDER_AUTHENTICATION_FAILED", "PROVIDER_TIMEOUT", "PROVIDER_UNAVAILABLE",
                "PROVIDER_PARTIAL_HISTORY", "PROVIDER_INVALID_RESPONSE", "PROVIDER_CURRENCY_MISMATCH",
                "PROVIDER_IDENTITY_MISMATCH", "PROVIDER_REJECTED_REQUEST", "MARKET_DATA_INGESTION_FAILED"}
PROVIDER_ERRORS = {"failed", "partial_success", "no_data", "not_available", "not_configured"}
EXITS = {"accepted": 0, "incomplete": 1, "provider_error": 1, "review_required": 1, "missing": 1, "not_scheduled": 1,
         "pending": 2, "in_progress": 2, "unavailable": 3}


def aware(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


def integer(value):
    return type(value) is int and value >= 0


def ticker_label(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Z0-9.^_-]{1,20}", value) else "unverified"


def parsed_date(value):
    try:
        day = date.fromisoformat(value)
        return day if day.isoformat() == value else None
    except (TypeError, ValueError):
        return None


def price_source(db, company, child, entry):
    meta = child.metadata_json
    if child.source_type not in PRICE_PROVIDERS or meta.get("provider") != child.source_type or meta.get("days") != 7:
        return None
    scope = (MarketPrice.company_id == company.id, MarketPrice.provider_name == child.source_type)
    source = {"provider": child.source_type}
    receipt_keys = {"market_price_id", "history_count", "history_first_date", "history_last_date", "quote_source_date"}
    if not receipt_keys.intersection(meta):
        if db.scalar(select(MarketPrice.id).where(*scope).limit(1)) and "coverage" not in entry:
            return {**source, "basis": "legacy issuer/provider receipts; exact quote and bars were not recorded"}
        return None
    if not receipt_keys.issubset(meta) or not integer(meta["market_price_id"]) or not integer(meta["history_count"]):
        return None
    quote = db.execute(select(MarketPrice.provider_symbol, MarketPrice.currency, MarketPrice.market,
                              MarketPrice.exchange, MarketPrice.as_of_date)
        .where(*scope, MarketPrice.id == meta["market_price_id"],
               MarketPrice.price_type.in_(("unknown", "real_time", "delayed", "end_of_day_quote", "manual_quote")))).one_or_none()
    first, last = parsed_date(meta["history_first_date"]), parsed_date(meta["history_last_date"])
    quote_day = parsed_date(meta["quote_source_date"])
    if (quote is None or not first or not last or not first <= last <= aware(child.finished_at).date()
            or meta["history_count"] != child.fetched_count - 1 or meta["history_count"] < 1
            or meta["quote_source_date"] is not None and (not quote_day or quote_day != quote.as_of_date
                                                         or quote_day > aware(child.finished_at).date())
            or any(k in entry and entry[k] != meta[k] for k in receipt_keys)
            or "provider" in entry and entry["provider"] != child.source_type):
        return None
    bars = set(db.scalars(select(MarketPrice.as_of_date).distinct().where(*scope,
        MarketPrice.price_type == "end_of_day", MarketPrice.as_of_date.between(first, last),
        MarketPrice.provider_symbol == quote.provider_symbol, MarketPrice.currency == quote.currency,
        MarketPrice.market == quote.market, MarketPrice.exchange == quote.exchange)))
    if first not in bars or last not in bars or len(bars) < meta["history_count"]:
        return None
    return {**source, "market_price_id": meta["market_price_id"], "quote_source_date": meta["quote_source_date"],
            "history_first_date": first.isoformat(), "history_last_date": last.isoformat(),
            "basis": "linked quote and retained daily bars in the reported range"}


def verified_filings(db, company, metadata, fetched):
    scan = metadata.get("guidance_passages")
    if not isinstance(scan, dict) or scan.get("version") != VERSION:
        return None
    docs = scan.get("documents")
    if (not isinstance(docs, list) or not docs or scan.get("documents_requested") != fetched
            or len(docs) != fetched or scan.get("documents_scanned") != fetched
            or scan.get("status") not in {"no_match", "candidates_found"}):
        return None
    originals = []
    for item in docs:
        if (not isinstance(item, dict) or item.get("status") != "scanned" or not integer(item.get("document_id"))
                or not isinstance(item.get("accession"), str) or not re.fullmatch(r"\d{10}-\d{2}-\d{6}", item["accession"])):
            return None
        row = db.execute(select(RawDocument.url, RawDocument.raw_payload_json["form_type"].as_string(),
                                RawDocument.raw_payload_json["filing_date"].as_string(), RawDocument.content_hash)
            .where(RawDocument.id == item["document_id"], RawDocument.company_id == company.id,
                   RawDocument.document_type == "sec_filing_metadata",
                   RawDocument.raw_text.is_not(None), RawDocument.raw_text != "",
                   RawDocument.raw_payload_json["source_kind"].as_string() == "sec_edgar",
                   RawDocument.raw_payload_json["accession_number"].as_string() == item.get("accession"))).one_or_none()
        if not row or not SEC_ORIGINAL.fullmatch(row[0] or "") or row[1] not in ANNUAL_FORMS:
            return None
        cik = company_sec_cik(company)
        if not cik or not cik.isdigit() or row[0].split("/")[-3].lstrip("0") != cik.lstrip("0"):
            return None
        if row[0].split("/")[-2].replace("-", "") != item["accession"].replace("-", ""):
            return None
        filed = parsed_date(row[2])
        if not filed or build_sec_content_hash(SecFilingMetadata(item["accession"], row[1], filed)) != row[3]:
            return None
        originals.append({"document_id": item["document_id"], "url": row[0], "filed": filed.isoformat()})
    if len(originals) != len({item["document_id"] for item in originals}):
        return None
    return {"originals": originals, "scanned": len(originals), "outlook": scan["status"], "scan_truncated": scan.get("truncated") is True}


def companyfacts_source(db, company, child):
    meta = child.metadata_json
    cik = company_sec_cik(company) or ""
    if (child.source_type != "sec" or meta.get("provider") != "SEC companyfacts"
            or not re.fullmatch(r"[0-9]{1,10}", cik)):
        return None
    url = SEC_COMPANY_FACTS_URL.format(cik=cik.zfill(10))
    payload = RawDocument.raw_payload_json
    digest = payload["payload_sha256"].as_string()
    query = select(RawDocument.id, RawDocument.content_hash, digest, payload["retrieved_at"].as_string(),
                   payload["companyfacts"]).where(
        RawDocument.company_id == company.id, RawDocument.document_type == "xbrl_facts", RawDocument.url == url,
        RawDocument.ingested_at <= child.finished_at, payload["source_url"].as_string() == url,
        payload["provider"].as_string() == "SEC EDGAR")
    pin_keys = {"companyfacts_receipt_version", "raw_document_id", "payload_sha256", "source_url"}
    pinned = bool(pin_keys.intersection(meta))
    if pinned:
        sha = meta.get("payload_sha256")
        if (type(meta.get("companyfacts_receipt_version")) is not int or meta["companyfacts_receipt_version"] != 1
                or not integer(meta.get("raw_document_id")) or not isinstance(sha, str)
                or not re.fullmatch("[0-9a-f]{64}", sha) or meta.get("source_url") != url):
            return None
        query = query.where(RawDocument.id == meta["raw_document_id"], digest == sha)
    else:
        # Older receipts cannot identify their fetched payload. Use only supporting evidence already
        # present when the child finished. A later candidate or snapshot cannot corroborate this run.
        query = query.join(FinancialExtractionCandidate, FinancialExtractionCandidate.raw_document_id == RawDocument.id).where(
            FinancialExtractionCandidate.company_id == company.id, FinancialExtractionCandidate.created_at <= child.finished_at,
            FinancialExtractionCandidate.source_locator_json["payload_sha256"].as_string() == digest
        ).order_by(RawDocument.ingested_at.desc(), RawDocument.id.desc())
    snapshot = db.execute(query.limit(1)).one_or_none()
    if not snapshot:
        return None
    doc_id, identity, sha, retrieved_at, original = snapshot
    if (not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha)
            or identity not in {f"sec-companyfacts:{company.id}:{sha}", f"sec-companyfacts:{sha}"}
            or not isinstance(original, dict) or str(original.get("cik", "")).zfill(10) != cik.zfill(10)
            or not isinstance(original.get("facts"), dict) or not isinstance(original["facts"].get("us-gaap"), dict)
            or not original["facts"]["us-gaap"]):
        return None
    try:
        if pinned and retrieved_at is None:
            return None
        if retrieved_at is not None:
            retrieved = datetime.fromisoformat(retrieved_at)
            if retrieved.tzinfo is None or retrieved > aware(child.finished_at):
                return None
        if companyfacts_payload_sha256(original) != sha:
            return None
    except (TypeError, ValueError, RecursionError):
        return None
    return {"issuer_source_url": url, "retained_issuer_snapshot_id": doc_id, "payload_sha256": sha,
            "linkage": "run_pinned_snapshot" if pinned else "legacy_issuer_evidence",
            "basis": ("The receipt identifies the fetched document and its verified canonical payload digest."
                      if pinned else "Issuer evidence existed by run completion. The receipt did not identify its fetched snapshot.")}


def check_source(db, name, company, child, entry):
    meta = child.metadata_json
    if name.startswith("FRED "):
        series = name.split()[1]
        url = fred_series_url(series)
        if not integer(meta.get("macro_series_id")):
            return None
        stored = db.scalar(select(MacroSeries.id).where(MacroSeries.id == meta.get("macro_series_id"),
            MacroSeries.name == series, MacroSeries.provider_name == "FRED", MacroSeries.source_url == url))
        if child.source_type == "macro" and meta.get("series_id") == series and meta.get("source_url") == url and stored:
            return {"series": series, "series_id": stored, "url": url}
    elif name == "SEC annual filings":
        if child.source_type == "sec" and meta.get("provider") == "SEC submissions" and meta.get("forms") == list(ANNUAL_FORMS):
            return verified_filings(db, company, meta, child.fetched_count)
    elif name == "SEC annual facts":
        return companyfacts_source(db, company, child)
    elif name == "Prices":
        return price_source(db, company, child, entry)
    return None


def check_step(db, name, company, entries, parent, owner, used_children, now):
    company_id = company.id if company else None
    row = {"step": name, "company_id": company_id, "status": "incomplete"}
    if len(entries) != 1:
        return {**row, "reason": "missing_step" if not entries else "duplicate_step"}
    entry = entries[0]
    status = entry.get("status")
    if not isinstance(status, str):
        return {**row, "reason": "step_status"}
    if status in PROVIDER_ERRORS and entry.get("run_id") is None:
        return {**row, "status": "provider_error" if name != "Draft" else "incomplete", "reason": status}
    if status != "success" and status not in PROVIDER_ERRORS:
        return {**row, "reason": "step_status"}
    if name == "Draft":
        draft_id = entry.get("draft_id")
        if integer(draft_id) and db.scalar(select(ValuationSetupDraft.id).where(
                ValuationSetupDraft.id == draft_id, ValuationSetupDraft.company_id == company_id,
                ValuationSetupDraft.user_id == owner)):
            return {**row, "status": "verified", "draft_id": draft_id}
        return {**row, "reason": "draft_identity"}
    run_id = entry.get("run_id")
    child = db.get(ProcessingRun, run_id) if integer(run_id) and run_id not in used_children else None
    if child is None:
        return {**row, "reason": "missing_or_reused_child"}
    used_children.add(run_id)
    meta = child.metadata_json if isinstance(child.metadata_json, dict) else {}
    if (child.run_type != STEPS[name] or child.company_id != company_id or meta.get("user_id") != owner
            or type(meta.get("parent_run_id")) is not int or meta.get("parent_run_id") != parent.id
            or meta.get("is_mock") is True):
        return {**row, "reason": "child_identity"}
    row["child_id"] = run_id
    details = child.error_details_json if isinstance(child.error_details_json, dict) else {}
    errors = details.get("errors")
    revision_only = (name.startswith("FRED ") and status == child.status and status in {"partial_success", "failed"}
                     and isinstance(errors, list) and 0 < child.error_count == len(errors)
                     and all(e == "FRED_OBSERVATION_REVISION_REQUIRES_REVIEW" for e in errors))
    if not revision_only and (child.status in PROVIDER_ERRORS or child.error_count or status in PROVIDER_ERRORS):
        if name == "Prices" and entry.get("coverage") in ("quote_only", "unavailable"):
            row["coverage"] = entry["coverage"]
        if name == "Prices":
            code = details.get("code")
            if isinstance(code, str) and code in PRICE_ERRORS:
                row["error_code"] = code
        return {**row, "status": "provider_error", "reason": status if status in PROVIDER_ERRORS else "child_failed",
                "fetched_count": child.fetched_count, "created_count": child.created_count,
                "skipped_duplicate_count": child.skipped_duplicate_count, "error_count": child.error_count}
    if ((not revision_only and child.status != ("completed" if name == "Prices" else "success")) or not child.finished_at
            or not aware(parent.started_at) <= aware(child.started_at) <= aware(child.finished_at) <= aware(parent.finished_at)):
        return {**row, "reason": "child_status_or_time"}
    counts = {"fetched_count": child.fetched_count, "created_count": child.created_count,
              "skipped_duplicate_count": child.skipped_duplicate_count}
    keys = tuple(k for k in counts if k in entry) if name == "Prices" else counts
    if "created_count" not in keys:
        return {**row, "reason": "missing_result_count"}
    if not all(integer(v) for v in counts.values()) or not all(integer(entry.get(k)) and entry[k] == counts[k] for k in keys):
        return {**row, "reason": "count_mismatch"}
    row.update(counts)
    extra = 0
    if name == "SEC annual filings":
        extra = meta.get("completed_text_count", 0)
    elif name.startswith("FRED "):
        extra = meta.get("skipped_missing_count", 0)
    review = review_for_run(child, as_of=now) if name == "FRED NFCI" else None
    reviewed_at_ingestion = meta.get("reviewed_revision_count", 0) if name.startswith("FRED ") else 0
    if not integer(reviewed_at_ingestion) or (reviewed_at_ingestion and
            (not review or reviewed_at_ingestion != review["reviewed_count"])):
        return {**row, "reason": "unverified_reviewed_count"}
    revisions = (child.error_count if revision_only else 0) + reviewed_at_ingestion
    if (not integer(extra) or not child.fetched_count or child.created_count + child.skipped_duplicate_count + extra + revisions != child.fetched_count
            or name == "SEC annual filings" and entry.get("completed_text_count") != extra
            or name.startswith("FRED ") and not child.created_count + child.skipped_duplicate_count + revisions):
        return {**row, "reason": "no_or_unreconciled_observations"}
    if name == "SEC annual filings":
        row["completed_text_count"] = extra
        scan = meta.get("guidance_passages")
        if isinstance(scan, dict):
            row["documents_scanned"] = scan.get("documents_scanned") if integer(scan.get("documents_scanned")) else None
            row["scan_truncated"] = scan.get("truncated") is True
        if entry.get("guidance_passages") != meta.get("guidance_passages"):
            return {**row, "reason": "filing_receipt_mismatch"}
    if name.startswith("FRED "):
        row["skipped_missing_count"] = extra
    if name == "Prices":
        history = child.fetched_count - 1
        row["history_count"] = history
        row["coverage"] = "quote_and_history" if history > 0 else "quote_only"
        if (history < 1 or "history_count" in entry and (not integer(entry["history_count"]) or entry["history_count"] != history)
                or "coverage" in entry and entry["coverage"] != "quote_and_history"):
            return {**row, "reason": "price_history_unverified"}
    source = check_source(db, name, company, child, entry)
    if not source:
        return {**row, "reason": "source_unverified"}
    if review:
        row["revision_review"] = review
    if revision_only:
        if review and review["clears_pending"]:
            return {**row, "status": "verified", "reason": "historical_revisions_reviewed",
                    "requires_review_count": 0, "error_count": child.error_count, "source": source}
        return {**row, "status": "review_required", "reason": "historical_values_differ",
                "requires_review_count": review["pending_count"] if review else child.error_count,
                "error_count": child.error_count, "source": source}
    return {**row, "status": "verified", "source": source}


def audit(db, day, owner, now, tickers=None, enabled=True):
    zone = ZoneInfo(ZONE)
    due = datetime.combine(day, LOCAL_TIME, tzinfo=zone)
    companies = db.scalars(select(Company).where(Company.active.is_(True), Company.primary_exchange.is_not(None),
        Company.local_symbol.is_not(None)).order_by(Company.id)).all()
    report = {"date": day.isoformat(), "due": due.isoformat(), "expected_company_ids": [c.id for c in companies],
              "expected_tickers": [ticker_label(c.ticker) for c in companies], "scope": "current eligible issuers",
              "financial_evidence": {"status": "not_assessed"}, "steps": []}
    if day.weekday() not in WEEKDAYS:
        return {**report, "status": "not_scheduled"}
    if not owner or not db.scalar(select(User.id).where(User.id == owner)):
        return {**report, "status": "incomplete", "reason": "owner_missing"}
    parents = list(db.scalars(select(ProcessingRun).where(ProcessingRun.run_type == RUN_TYPE,
        ProcessingRun.metadata_json["user_id"].as_string() == owner,
        ProcessingRun.metadata_json["scheduled_for"].as_string() == day.isoformat()).order_by(ProcessingRun.id).limit(2)))
    if not parents:
        if not enabled or not companies or tickers and {c.ticker for c in companies} != set(tickers):
            return {**report, "status": "incomplete", "reason": "schedule_or_universe_mismatch"}
        return {**report, "status": "pending" if now < due else "missing"}
    if len(parents) != 1:
        return {**report, "status": "incomplete", "reason": "duplicate_scheduled_parent"}
    parent = parents[0]
    report["parent_id"] = parent.id
    snapshot = parent.metadata_json.get("target_companies")
    if snapshot is not None:
        if (not isinstance(snapshot, list) or not snapshot or any(not isinstance(i, dict)
                or not integer(i.get("company_id")) or not isinstance(i.get("ticker"), str) for i in snapshot)):
            return {**report, "status": "incomplete", "reason": "invalid_target_snapshot"}
        targets = {i["company_id"]: i["ticker"] for i in snapshot}
        companies = db.scalars(select(Company).where(Company.id.in_(targets)).order_by(Company.id)).all()
        if len(targets) != len(snapshot) or len(companies) != len(targets) or any(c.ticker != targets[c.id] for c in companies):
            return {**report, "status": "incomplete", "reason": "invalid_target_snapshot"}
        report.update(scope="scheduled target snapshot", expected_company_ids=list(targets),
                      expected_tickers=[ticker_label(ticker) for ticker in targets.values()])
    if not companies or tickers and set(report["expected_tickers"]) != set(tickers):
        return {**report, "status": "incomplete", "reason": "universe_mismatch"}
    if (parent.company_id is not None or parent.source_type != "public_sources"
            or parent.metadata_json.get("is_mock") is True
            or aware(parent.started_at) < due or aware(parent.started_at) > now
            or aware(parent.started_at).astimezone(zone).date() != day):
        return {**report, "status": "incomplete", "reason": "parent_identity_or_time"}
    if parent.status in {"queued", "running"}:
        return {**report, "status": "in_progress" if now.astimezone(zone).date() == day else "incomplete",
                "parent_status": parent.status}
    if (not parent.finished_at or not aware(parent.started_at) <= aware(parent.finished_at) <= now):
        return {**report, "status": "incomplete", "reason": "parent_finish_time"}
    meta = parent.metadata_json
    entries = meta.get("steps")
    if not isinstance(entries, list):
        return {**report, "status": "incomplete", "reason": "missing_steps"}
    expected = [(n, None) for n in STEPS if n.startswith("FRED ")]
    expected += [(n, c) for c in companies for n in STEPS if not n.startswith("FRED ")]
    grouped = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str) or (
                entry.get("company_id") is not None and not integer(entry["company_id"])):
            return {**report, "status": "incomplete", "reason": "invalid_step"}
        grouped.setdefault((entry["name"], entry.get("company_id")), []).append(entry)
    used = set()
    for name, company in expected:
        items = grouped.pop((name, company.id if company else None), [])
        report["steps"].append(check_step(db, name, company, items, parent, owner, used, now))
    draft_ids = sorted(r["draft_id"] for r in report["steps"] if "draft_id" in r)
    listed = meta.get("draft_ids")
    report["parent_status"] = parent.status if parent.status in {"success", "partial_success", "failed", "cancelled"} else "unknown"
    financial_steps = {"SEC annual filings", "SEC annual facts", "Draft"}
    verified = {company.id: {r["step"] for r in report["steps"] if r["company_id"] == company.id
                             and r["status"] == "verified" and r["step"] in financial_steps} for company in companies}
    completed = [c.id for c in companies if verified[c.id] == financial_steps]
    drafts_match = (isinstance(listed, list) and all(integer(i) for i in listed) and sorted(listed) == draft_ids
                    and len(draft_ids) == len(companies))
    linked = dict(db.execute(select(ProcessingRun.id, ProcessingRun.run_type).where(
        ProcessingRun.metadata_json["parent_run_id"].as_integer() == parent.id)).all())
    extra_children = set(linked) - used
    consistent = (not any(name in financial_steps for name, _ in grouped)
                  and not any(linked[i] in {"sec_filing_ingestion", "sec_xbrl_extraction"} for i in extra_children)
                  and parent.fetched_count == len(companies) and parent.created_count == len(companies) and drafts_match
                  and parent.status in {"success", "partial_success"})
    report["financial_evidence"] = {"status": "verified" if len(completed) == len(companies) and consistent else "incomplete",
                                    "expected_issuer_count": len(companies), "verified_issuer_count": len(completed),
                                    "verified_company_ids": completed, "owned_drafts_verified": len(draft_ids)}
    for step, key in (("SEC annual filings", "annual_filings"), ("SEC annual facts", "companyfacts")):
        rows = [r for r in report["steps"] if r["step"] == step and r["status"] == "verified"]
        report["financial_evidence"][key] = {k: sum(r[k] for r in rows)
            for k in ("fetched_count", "created_count", "skipped_duplicate_count")}
    if grouped:
        return {**report, "status": "incomplete", "reason": "unexpected_issuer_or_step"}
    if extra_children:
        return {**report, "status": "incomplete", "reason": "unreported_child"}
    if any(r["status"] == "provider_error" for r in report["steps"]):
        return {**report, "status": "provider_error"}
    review_steps = [r for r in report["steps"] if r["status"] == "review_required" or
                    r.get("reason") == "historical_revisions_reviewed"]
    if (review_steps and consistent and parent.status == "partial_success" and parent.error_count == len(review_steps)
            and all(r["status"] in {"verified", "review_required"} for r in report["steps"])):
        return {**report, "status": "review_required" if any(r["status"] == "review_required" for r in review_steps) else "accepted"}
    if (parent.status != "success" or parent.error_count or parent.fetched_count != len(companies)
            or parent.created_count != len(companies) or not drafts_match
            or any(r["status"] != "verified" for r in report["steps"])):
        return {**report, "status": "incomplete"}
    return {**report, "status": "accepted"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--ticker", action="append", help="Expected eligible issuer, repeat for the entire universe")
    args = parser.parse_args(argv)
    try:
        from app.db.session import SessionLocal
        with SessionLocal() as db:
            if db.get_bind().dialect.name == "postgresql":
                db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            with db.no_autoflush:
                settings = get_settings()
                report = audit(db, args.date, settings.valuation_refresh_owner_id, datetime.now(UTC),
                               args.ticker, settings.valuation_refresh_enabled)
    except (ValueError, SQLAlchemyError):
        report = {"date": args.date.isoformat(), "status": "unavailable", "reason": "configuration_or_database"}
    print(json.dumps(report, indent=2, sort_keys=True))
    return EXITS[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
