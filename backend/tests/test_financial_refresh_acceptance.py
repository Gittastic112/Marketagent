from datetime import UTC, date, datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import hashlib
import json

import pytest
from sqlalchemy import select

from app.models import Company, FinancialExtractionCandidate, ProcessingRun, RawDocument, Source
from app.models.dcf import ValuationSetupDraft
from app.models.macro import MacroSeries
from app.models.market_price import MarketPrice

spec = spec_from_file_location("financial_acceptance", Path(__file__).resolve().parents[1] /
                               "scripts/check_financial_refresh_acceptance.py")
check = module_from_spec(spec)
spec.loader.exec_module(check)
OWNER = "admin_user_id_fallback"
DAY = date(2026, 12, 7)
START = datetime(2026, 12, 7, 12, tzinfo=UTC)
FINISH = START + timedelta(minutes=5)


def company(db, ticker="MOCK"):
    row = Company(ticker=ticker, name="Mock Data acceptance fixture", market="US",
                  primary_exchange="NASDAQ", local_symbol=ticker, cik="123" if ticker == "MOCK" else None)
    db.add(row)
    db.flush()
    return row


def facts_snapshot(issuer, source_id, label, recorded_at=START):
    url = check.SEC_COMPANY_FACTS_URL.format(cik="0000000123")
    payload = {"cik": 123, "entityName": label, "facts": {"us-gaap": {
        "Revenues": {"units": {"USD": [{"end": "2025-12-31", "val": 100}]}}}}}
    sha = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return RawDocument(company_id=issuer.id, source_id=source_id, document_type="xbrl_facts",
        title=label, ingested_at=recorded_at, content_hash=f"sec-companyfacts:{issuer.id}:{sha}", url=url,
        raw_payload_json={"companyfacts": payload, "provider": "SEC EDGAR", "source_url": url,
                          "payload_sha256": sha, "retrieved_at": recorded_at.isoformat()})


def batch(db):
    issuer = company(db)
    parent = ProcessingRun(run_type=check.RUN_TYPE, source_type="public_sources", status="success",
        started_at=START, finished_at=FINISH, fetched_count=1, created_count=1)
    source = Source(name="Mock Data public source responses", source_type="sec")
    draft = ValuationSetupDraft(company_id=issuer.id, user_id=OWNER)
    db.add_all([parent, source, draft])
    db.flush()
    accession = "0000000123-26-000001"
    filing = RawDocument(company_id=issuer.id, source_id=source.id, document_type="sec_filing_metadata",
        content_hash=check.build_sec_content_hash(check.SecFilingMetadata(accession, "10-K", DAY)),
        title="Mock Data filing", raw_text="Mock Data retained original.",
        url="https://www.sec.gov/Archives/edgar/data/123/000000012326000001/mock.htm",
        raw_payload_json={"source_kind":"sec_edgar", "accession_number":accession, "form_type":"10-K", "filing_date":DAY.isoformat()})
    facts = facts_snapshot(issuer, source.id, "Mock Data issuer")
    sha = facts.raw_payload_json["payload_sha256"]
    price = MarketPrice(company_id=issuer.id, ticker=issuer.ticker, price=10, as_of_date=DAY,
                        provider_name="yfinance_personal", currency="USD")
    db.add_all([filing, facts, price])
    db.flush()
    db.add(FinancialExtractionCandidate(company_id=issuer.id, raw_document_id=facts.id, metric_code="revenue",
        reported_label="Revenue", value=100, unit="USD", fiscal_year=2025, period_type="annual",
        created_at=START, source_text="Mock Data retained observation.", source_locator_json={"payload_sha256":sha}))
    steps = []
    for name, kind in check.STEPS.items():
        cid = None if name.startswith("FRED ") else issuer.id
        if name == "Draft":
            steps.append({"name":name, "company_id":cid, "status":"success", "draft_id":draft.id})
            continue
        meta = {"parent_run_id":parent.id, "user_id":OWNER}
        source_type = "sec"
        if name.startswith("FRED "):
            series = name.split()[1]
            model = MacroSeries(name=series, provider_name="FRED", source_url=check.fred_series_url(series))
            db.add(model)
            db.flush()
            source_type = "macro"
            meta.update(series_id=series, macro_series_id=model.id, source_url=model.source_url, skipped_missing_count=0)
        if name == "SEC annual filings":
            meta.update(provider="SEC submissions", forms=list(check.ANNUAL_FORMS), completed_text_count=0,
                guidance_passages={"version":check.VERSION, "status":"no_match", "documents_requested":1,
                    "documents_scanned":1, "truncated":False, "documents":[{"document_id":filing.id,
                        "status":"scanned", "accession":"0000000123-26-000001"}], "passages":[]})
        if name == "SEC annual facts":
            meta["provider"] = "SEC companyfacts"
        if name == "Prices":
            source_type = "yfinance_personal"
            meta.update(provider=source_type, days=7)
        fetched = 2 if name == "Prices" else 1
        child = ProcessingRun(run_type=kind, source_type=source_type, company_id=cid,
            started_at=START, finished_at=FINISH, status="completed" if name == "Prices" else "success",
            fetched_count=fetched, created_count=0, skipped_duplicate_count=fetched, metadata_json=meta)
        db.add(child)
        db.flush()
        step = {"name":name,"status":"success","company_id":cid,"run_id":child.id,"created_count":0}
        if name != "Prices":
            step.update(fetched_count=fetched, skipped_duplicate_count=fetched, completed_text_count=0)
        if name == "SEC annual filings":
            step["guidance_passages"] = meta["guidance_passages"]
        steps.append(step)
    parent.metadata_json = {"user_id":OWNER,"scheduled_for":DAY.isoformat(),"steps":steps,"draft_ids":[draft.id]}
    db.commit()
    return parent


def check_batch(db):
    return check.audit(db, DAY, OWNER, FINISH, ["MOCK"])


def test_legacy_receipt_reconciles_duplicates_and_price_history_without_writes(db):
    parent = batch(db)
    report = check_batch(db)
    assert report["status"] == "accepted" and report["parent_id"] == parent.id
    prices = next(r for r in report["steps"] if r["step"] == "Prices")
    assert prices["fetched_count"] == prices["skipped_duplicate_count"] == 2
    assert prices["history_count"] == 1 and prices["created_count"] == 0
    assert report["financial_evidence"]["verified_issuer_count"] == 1
    assert not db.new and not db.dirty and not db.deleted


def test_schedule_date_owner_universe_and_before_due(db):
    company(db)
    assert check.audit(db, DAY, OWNER, START - timedelta(seconds=1))["status"] == "pending"
    assert check.audit(db, DAY, OWNER, FINISH)["status"] == "missing"
    assert check.audit(db, date(2026,12,6), OWNER, FINISH)["status"] == "not_scheduled"
    assert check.audit(db, DAY, OWNER, START, ["OTHER"])["status"] == "incomplete"
    manual = ProcessingRun(run_type=check.RUN_TYPE, source_type="public_sources", started_at=START,
                           status="success", metadata_json={"user_id":OWNER})
    db.add(manual)
    db.flush()
    assert check_batch(db)["status"] == "missing"


def test_snapshot_keeps_historical_universe_after_an_issuer_is_added(db):
    parent = batch(db)
    issuer = db.scalar(select(Company).where(Company.ticker == "MOCK"))
    parent.metadata_json = {**parent.metadata_json, "target_companies":[{"company_id":issuer.id,"ticker":"MOCK"}]}
    company(db, "ADDED")
    db.commit()
    assert check_batch(db)["status"] == "accepted"
    parent.status = "running"
    db.commit()
    assert check_batch(db)["status"] == "in_progress"


@pytest.mark.parametrize("problem", ["other_owner", "wrong_parent", "wrong_company", "no_price_history",
                                      "forged_duplicate", "wrong_sec_original", "missing_step", "duplicate_parent",
                                      "wrong_draft", "provider_failure", "mock_prices"])
def test_incomplete_or_error_never_returns_acceptance_or_raw_provider_data(db, problem):
    parent = batch(db)
    metadata = dict(parent.metadata_json)
    steps = [dict(s) for s in metadata["steps"]]
    price = next(s for s in steps if s["name"] == "Prices")
    child = db.get(ProcessingRun, price["run_id"])
    if problem == "other_owner":
        child.metadata_json = {**child.metadata_json, "user_id":"private-string"}
    elif problem == "wrong_parent":
        child.metadata_json = {**child.metadata_json, "parent_run_id":123456}
    elif problem == "wrong_company":
        child.company_id = company(db, "OTHER").id
        db.get(Company, child.company_id).active = False
    elif problem == "no_price_history":
        child.fetched_count = child.skipped_duplicate_count = 1
    elif problem == "forged_duplicate":
        price["skipped_duplicate_count"] = 9
    elif problem == "wrong_sec_original":
        doc = db.scalar(select(RawDocument).where(RawDocument.document_type == "sec_filing_metadata"))
        doc.url = "https://not-sec.invalid/private-string"
    elif problem == "missing_step":
        steps.pop(0)
    elif problem == "duplicate_parent":
        db.add(ProcessingRun(run_type=check.RUN_TYPE, source_type="public_sources", status="queued",
                            started_at=START, metadata_json={"user_id":OWNER,"scheduled_for":DAY.isoformat()}))
    elif problem == "wrong_draft":
        metadata["draft_ids"] = [999]
    elif problem == "provider_failure":
        price.update(status="failed", warnings=["private-string"])
        child.status = "failed"
        child.error_count = 1
        child.error_details_json = {"code":"PROVIDER_ENTITLEMENT_REQUIRED","private":"private-string"}
        parent.status = "partial_success"
    elif problem == "mock_prices":
        child.source_type = "mock"
    parent.metadata_json = {**metadata,"steps":steps}
    db.commit()
    result = check_batch(db)
    assert result["status"] == ("provider_error" if problem == "provider_failure" else "incomplete")
    if problem in {"provider_failure", "no_price_history", "mock_prices"}:
        assert result["financial_evidence"]["status"] == "verified"
    if problem == "provider_failure":
        assert next(r for r in result["steps"] if r["step"] == "Prices")["error_code"] == "PROVIDER_ENTITLEMENT_REQUIRED"
    if problem in {"wrong_sec_original", "wrong_draft"}:
        assert result["financial_evidence"]["status"] == "incomplete"
    assert "private-string" not in str(result)


@pytest.mark.parametrize(("issue", "expected"), [
    (None, "review_required"), ("all_revised", "review_required"),
    ("mixed_errors", "provider_error"), ("unreconciled_counts", "incomplete"),
    ("wrong_source", "incomplete"), ("wrong_parent_count", "incomplete"),
    ("other_provider_failed", "provider_error"),
])
def test_fred_revisions_have_a_separate_review_outcome(db, issue, expected):
    parent = batch(db)
    steps = [dict(s) for s in parent.metadata_json["steps"]]
    step = next(s for s in steps if s["name"] == "FRED NFCI")
    child = db.get(ProcessingRun, step["run_id"])
    child.status = "failed" if issue == "all_revised" else "partial_success"
    child.skipped_duplicate_count = 0 if issue == "all_revised" else 1
    errors = ["FRED_OBSERVATION_REVISION_REQUIRES_REVIEW"]
    if issue == "mixed_errors":
        errors.append("FRED_OBSERVATION_INVALID")
    child.error_count = len(errors)
    child.error_details_json = {"errors": errors}
    child.fetched_count = child.skipped_duplicate_count + child.error_count
    step.update(status=child.status, fetched_count=child.fetched_count,
                skipped_duplicate_count=child.skipped_duplicate_count)
    if issue == "unreconciled_counts":
        step["fetched_count"] += 1
    if issue == "wrong_source":
        child.metadata_json = {**child.metadata_json, "series_id": "DGS10"}
    if issue == "other_provider_failed":
        price = next(s for s in steps if s["name"] == "Prices")
        price["status"] = "failed"
        db.get(ProcessingRun, price["run_id"]).status = "failed"
    parent.status = "partial_success"
    parent.error_count = 2 if issue in {"wrong_parent_count", "other_provider_failed"} else 1
    parent.metadata_json = {**parent.metadata_json, "steps": steps}
    db.commit()
    report = check_batch(db)
    assert report["status"] == expected
    assert report["financial_evidence"]["status"] == "verified"
    if expected == "review_required":
        held = next(row for row in report["steps"] if row["step"] == "FRED NFCI")
        assert held["requires_review_count"] == 1 and held["source"]["series"] == "NFCI"
        assert held["child_id"] == child.id and check.EXITS[expected] == 1


@pytest.mark.parametrize("current_receipt", [False, True])
def test_reviewed_nfci_pair_reconciles_legacy_and_new_counts(db, current_receipt):
    parent = batch(db)
    steps = [dict(s) for s in parent.metadata_json["steps"]]
    step = next(s for s in steps if s["name"] == "FRED NFCI")
    child = db.get(ProcessingRun, step["run_id"])
    pair = dict(observation_date="2025-01-10", stored_observation_id=187, retained_basis="stored_observation",
                retained_value=-0.493, incoming_value=-0.496, reported_realtime_start="2026-12-02",
                reported_realtime_end="2026-12-02")
    child.metadata_json = {**child.metadata_json, "revision_evidence": {
        "truncated": False, "total_count": 1, "observations": [pair]}}
    child.skipped_duplicate_count = 0
    if current_receipt:
        child.metadata_json = {**child.metadata_json, "reviewed_revision_count": 1}
        step["reviewed_revision_count"] = 1
    else:
        child.status = "failed"
        child.error_count = 1
        child.error_details_json = {"errors": ["FRED_OBSERVATION_REVISION_REQUIRES_REVIEW"]}
        parent.status = "partial_success"
        parent.error_count = 1
    step.update(status=child.status, skipped_duplicate_count=0)
    parent.metadata_json = {**parent.metadata_json, "steps": steps}
    db.commit()
    report = check.audit(db, DAY, OWNER, datetime(2026, 12, 11, tzinfo=UTC), ["MOCK"])
    assert report["status"] == "accepted"
    assert next(s for s in report["steps"] if s["step"] == "FRED NFCI")["revision_review"]["pending_count"] == 0
    if not current_receipt:
        assert check_batch(db)["status"] == "review_required"
        assert report["parent_status"] == "partial_success" and child.error_count == 1


@pytest.mark.parametrize("issue", [None, "missing_quote", "missing_bar", "contradictory_history", "wrong_quote_day"])
def test_new_price_receipt_links_actual_quote_and_retained_history(db, issue):
    parent = batch(db)
    steps = [dict(s) for s in parent.metadata_json["steps"]]
    step = next(s for s in steps if s["name"] == "Prices")
    child = db.get(ProcessingRun, step["run_id"])
    quote = db.scalar(select(MarketPrice))
    quote.price_type = "end_of_day_quote"
    bar = MarketPrice(company_id=quote.company_id, ticker="MOCK", price=10, as_of_date=DAY,
                      provider_name=quote.provider_name, currency=quote.currency, price_type="end_of_day")
    db.add(bar)
    db.flush()
    record = {"market_price_id":quote.id, "history_count":1, "history_first_date":DAY.isoformat(),
              "history_last_date":DAY.isoformat(), "quote_source_date":DAY.isoformat()}
    if issue == "wrong_quote_day":
        record["quote_source_date"] = (DAY - timedelta(days=1)).isoformat()
    if issue == "missing_quote":
        record["market_price_id"] = 9999
    elif issue == "missing_bar":
        bar.price_type = "manual"
    elif issue == "contradictory_history":
        record["history_count"] = 2
    child.metadata_json = {**child.metadata_json, **record}
    step.update(record, coverage="quote_and_history", fetched_count=2, skipped_duplicate_count=2,
                provider="yfinance_personal")
    parent.metadata_json = {**parent.metadata_json, "steps":steps}
    db.commit()
    result = check_batch(db)
    assert result["status"] == ("incomplete" if issue else "accepted")
    assert result["financial_evidence"]["status"] == "verified"
    if issue is None:
        assert next(r for r in result["steps"] if r["step"] == "Prices")["source"]["market_price_id"] == quote.id


@pytest.mark.parametrize("defect", [None, "wrong_digest", "missing_id", "missing_digest", "missing_url",
                                    "missing_version", "unknown_id", "wrong_issuer", "wrong_payload_cik",
                                    "changed_original", "later_original", "later_retrieval", "missing_retrieval", "wrong_url"])
def test_pinned_companyfacts_use_only_that_snapshot_even_when_all_observations_are_duplicates(db, defect):
    parent = batch(db)
    steps = parent.metadata_json["steps"]
    child = db.get(ProcessingRun, next(s["run_id"] for s in steps if s["name"] == "SEC annual facts"))
    original = db.scalar(select(RawDocument).where(RawDocument.document_type == "xbrl_facts"))
    issuer = db.get(Company, child.company_id)
    selected = facts_snapshot(issuer, original.source_id, "Mock Data changed payload",
                              FINISH + timedelta(seconds=1) if defect == "later_original" else START)
    other = facts_snapshot(issuer, original.source_id, "Mock Data unrelated newer payload")
    db.add_all([selected, other])
    db.flush()
    pin = {"companyfacts_receipt_version": 1, "raw_document_id": selected.id,
           "payload_sha256": selected.raw_payload_json["payload_sha256"], "source_url": selected.url}
    if defect in {"missing_id", "missing_digest", "missing_url", "missing_version"}:
        del pin[{"missing_id": "raw_document_id", "missing_digest":"payload_sha256", "missing_url":"source_url",
                 "missing_version":"companyfacts_receipt_version"}[defect]]
    elif defect == "wrong_digest":
        pin["payload_sha256"] = original.raw_payload_json["payload_sha256"]
    elif defect == "unknown_id":
        pin["raw_document_id"] = 999999
    elif defect == "wrong_url":
        pin["source_url"] = "https://example.invalid/facts"
    elif defect == "wrong_issuer":
        selected.company_id = company(db, "OTHER").id
        db.get(Company, selected.company_id).active = False
    elif defect == "changed_original":
        selected.raw_payload_json = {**selected.raw_payload_json, "companyfacts":
                                     {**selected.raw_payload_json["companyfacts"], "entityName":"altered"}}
    elif defect == "wrong_payload_cik":
        substituted = {**selected.raw_payload_json["companyfacts"], "cik": 456}
        sha = hashlib.sha256(json.dumps(substituted, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        selected.raw_payload_json = {**selected.raw_payload_json, "companyfacts": substituted, "payload_sha256": sha}
        selected.content_hash = f"sec-companyfacts:{issuer.id}:{sha}"
        pin["payload_sha256"] = sha
    elif defect == "later_retrieval":
        selected.raw_payload_json = {**selected.raw_payload_json, "retrieved_at":(FINISH + timedelta(seconds=1)).isoformat()}
    elif defect == "missing_retrieval":
        selected.raw_payload_json = {key: value for key, value in selected.raw_payload_json.items() if key != "retrieved_at"}
    child.metadata_json = {**child.metadata_json, **pin}
    db.commit()
    result = check_batch(db)
    row = next(r for r in result["steps"] if r["step"] == "SEC annual facts")
    assert result["status"] == ("incomplete" if defect else "accepted")
    if defect:
        assert row["reason"] == "source_unverified"
    else:
        assert row["source"]["retained_issuer_snapshot_id"] == selected.id
        assert row["source"]["linkage"] == "run_pinned_snapshot"
        assert row["source"]["payload_sha256"] == selected.raw_payload_json["payload_sha256"]
        assert child.created_count == 0 and selected.id != original.id
        assert db.scalar(select(FinancialExtractionCandidate.id).where(
            FinancialExtractionCandidate.raw_document_id == selected.id)) is None


def test_legacy_companyfacts_never_borrow_a_later_candidate_or_document(db):
    parent = batch(db)
    document = db.scalar(select(RawDocument).where(RawDocument.document_type == "xbrl_facts"))
    candidate = db.scalar(select(FinancialExtractionCandidate))
    child = db.get(ProcessingRun, next(s["run_id"] for s in parent.metadata_json["steps"] if s["name"] == "SEC annual facts"))
    issuer = db.get(Company, child.company_id)
    after = FINISH + timedelta(seconds=1)
    newer = facts_snapshot(issuer, document.source_id, "Mock Data later snapshot", after)
    db.add(newer)
    db.flush()
    db.add(FinancialExtractionCandidate(company_id=issuer.id, raw_document_id=newer.id, metric_code="revenue",
        reported_label="Revenue", value=100, unit="USD", fiscal_year=2025, period_type="annual", created_at=after,
        source_text="Mock Data later observation.", source_locator_json={"payload_sha256":newer.raw_payload_json["payload_sha256"]}))
    db.commit()
    result = check_batch(db)
    source = next(r["source"] for r in result["steps"] if r["step"] == "SEC annual facts")
    assert result["status"] == "accepted"
    assert source["retained_issuer_snapshot_id"] == document.id
    assert source["linkage"] == "legacy_issuer_evidence"
    candidate.created_at = after
    db.commit()
    assert check_batch(db)["status"] == "incomplete"
