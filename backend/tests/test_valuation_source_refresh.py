from datetime import UTC, datetime
import pytest

from sqlalchemy import select

from app.core.config import get_settings
from app.models import Company, ProcessingRun
from app.models.user import User
from app.services import valuation_source_refresh as refresh
from app.services.sec_ingestion import SecFilingMetadata


def configured_company(db):
    company = Company(name="Mock Data company", ticker="Q", market="US", currency="USD",
        cik="1234", primary_exchange="NASDAQ", local_symbol="Q")
    db.add(company)
    db.commit()
    return company


def test_cancel_queued_refresh_preserves_history_and_allows_explicit_requeue(client, db, monkeypatch):
    company = configured_company(db)
    monkeypatch.setattr(refresh, "execute_refresh", lambda *a: pytest.fail("Cancellation must not fetch sources"))
    queued = client.post(f"/companies/{company.id}/valuation-source-refresh").json()["data"]
    response = client.post(f"/valuation-source-refresh/{queued['id']}/cancel")
    assert response.status_code == 200
    canceled = response.json()["data"]
    assert canceled["status"] == "cancelled"
    assert canceled["started_at"] == queued["started_at"]
    assert canceled["finished_at"] is not None
    assert canceled["steps"] == []
    row = db.get(ProcessingRun, queued["id"])
    db.refresh(row)
    assert row.metadata_json["cancelled_by"] == row.metadata_json["user_id"]
    assert client.post(f"/valuation-source-refresh/{row.id}/cancel").json()["data"] == canceled
    assert client.post(f"/companies/{company.id}/valuation-source-refresh").json()["data"]["id"] != queued["id"]
    assert db.get(ProcessingRun, queued["id"]) is not None


@pytest.mark.parametrize("state", ["running", "success", "failed", "wrong_owner", "wrong_type"])
def test_cancel_refuses_active_finished_and_unowned_requests(client, db, state):
    company = configured_company(db)
    queued = client.post(f"/companies/{company.id}/valuation-source-refresh").json()["data"]
    row = db.get(ProcessingRun, queued["id"])
    if state == "wrong_owner":
        row.metadata_json = {**row.metadata_json, "user_id": "other-owner"}
    elif state == "wrong_type":
        row.run_type = "unrelated_operation"
    else:
        row.status = state
    db.commit()
    response = client.post(f"/valuation-source-refresh/{row.id}/cancel")
    assert response.status_code == (404 if state.startswith("wrong_") else 409)
    db.refresh(row)
    assert row.finished_at is None
    assert row.status == ("queued" if state.startswith("wrong_") else state)


def test_queue_is_owned_deduplicated_and_does_not_fetch_in_request(client, db, monkeypatch):
    company = configured_company(db)
    monkeypatch.setattr(refresh, "extract_xbrl_candidates", lambda *a, **k: (_ for _ in ()).throw(AssertionError("No request-time fetch")))
    first = client.post(f"/companies/{company.id}/valuation-source-refresh")
    assert first.status_code == 202
    row = first.json()["data"]
    assert row["status"] == "queued"
    assert client.post(f"/companies/{company.id}/valuation-source-refresh").json()["data"]["id"] == row["id"]
    assert client.get(f"/valuation-source-refresh/{row['id']}").status_code == 200
    run = db.get(ProcessingRun, row["id"])
    run.metadata_json = {**run.metadata_json, "user_id": "someone-else"}
    db.commit()
    assert client.get(f"/valuation-source-refresh/{row['id']}").status_code == 404
    status = client.get(f"/companies/{company.id}/valuation-source-refresh").json()["data"]
    assert status["latest_run"] is None


def test_partial_provider_failure_still_prepares_owned_draft_and_sanitizes_errors(db, monkeypatch):
    company = configured_company(db)
    monkeypatch.setenv("FRED_API_KEY", "dummy-key")
    get_settings.cache_clear()
    monkeypatch.setattr(refresh, "ingest_fred_series", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secret provider URL")))
    monkeypatch.setattr(refresh, "extract_xbrl_candidates", lambda *a, **k: {
        "fetched_count": 4, "created_count": 2, "skipped_existing_count": 2, "warnings": []})
    monkeypatch.setattr(refresh, "fetch_recent_sec_filing_metadata", lambda *a, **k: [])
    from app.services.market_data import ingestion
    from test_market_ingestion_workflow import Provider
    monkeypatch.setattr(ingestion, "get_market_data_provider", lambda: Provider())
    run = refresh.enqueue_company_refresh(db, company.id, "owner")
    result = refresh.execute_refresh(db, run)
    assert result.status == "partial_success"
    assert len(result.metadata_json["draft_ids"]) == 1
    assert "secret provider URL" not in str(result.metadata_json)
    assert "secret provider URL" not in str([row.error_details_json for row in db.scalars(select(ProcessingRun))])
    assert result.metadata_json["steps"][-1]["status"] == "success"
    filing_step = next(step for step in result.metadata_json["steps"] if step["name"] == "SEC annual filings")
    assert filing_step["status"] == "no_data"


def test_annual_filing_refresh_keeps_original_amendment_and_duplicate_identities(db, monkeypatch):
    from datetime import date
    from app.models import RawDocument
    from app.services import sec_ingestion

    company = configured_company(db)
    day = date(2025, 11, 1)
    filings = [SecFilingMetadata(accession, form, day, primary_document="annual.htm",
        filing_url=f"https://www.sec.gov/Archives/edgar/data/1234/{accession}/annual.htm")
        for accession, form in [("0000001234-25-000001", "10-K"), ("0000001234-25-000002", "10-K/A")]]
    def discover(cik, *, form_types, limit):
        assert cik == company.cik and form_types == ("10-K", "10-K/A") and limit == 6
        return filings

    reads = []
    def download(url, **kwargs):
        reads.append(url)
        return "Mock Data original for " + url

    monkeypatch.setattr(refresh, "fetch_recent_sec_filing_metadata", discover)
    monkeypatch.setattr(sec_ingestion, "fetch_sec_filing_text", download)
    run = refresh.enqueue_company_refresh(db, company.id, "owner")
    def step():
        return refresh._source_step(db, run, "SEC annual filings",
            lambda: refresh._refresh_annual_filings(db, company.id, company.cik),
            run_type="sec_filing_ingestion", company_id=company.id)

    assert step()["created_count"] == 2
    assert step()["skipped_duplicate_count"] == 2
    assert len(reads) == 2
    documents = db.scalars(select(RawDocument).where(RawDocument.company_id == company.id)).all()
    assert {doc.raw_payload_json["form_type"] for doc in documents} == {"10-K", "10-K/A"}
    assert all(doc.raw_text.startswith("Mock Data original") for doc in documents)


def test_weekday_schedule_is_once_per_local_day_handles_dst_and_does_not_backfill(db, monkeypatch):
    db.add(User(id="schedule-owner", email="fixture@example.invalid", name="Mock Data"))
    db.commit()
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "true")
    monkeypatch.setenv("VALUATION_REFRESH_OWNER_ID", "schedule-owner")
    get_settings.cache_clear()
    processed = []
    def finish(db, run):
        processed.append(run.metadata_json["scheduled_for"])
        run.status = "success"
        db.commit()
    monkeypatch.setattr(refresh, "execute_refresh", finish)
    # September is EDT: 7 a.m. is 11 UTC.
    assert refresh.run_refresh_cycle(db, now=datetime(2026, 9, 22, 10, 59, tzinfo=UTC))["processed"] == 0
    assert refresh.run_refresh_cycle(db, now=datetime(2026, 9, 22, 11, 0, tzinfo=UTC))["processed"] == 1
    assert refresh.run_refresh_cycle(db, now=datetime(2026, 9, 22, 18, 0, tzinfo=UTC))["processed"] == 0
    assert refresh.run_refresh_cycle(db, now=datetime(2026, 9, 26, 15, 0, tzinfo=UTC))["processed"] == 0
    # November is EST: 7 a.m. is 12 UTC; missed days are not synthesized.
    assert refresh.run_refresh_cycle(db, now=datetime(2026, 11, 2, 11, 59, tzinfo=UTC))["processed"] == 0
    assert refresh.run_refresh_cycle(db, now=datetime(2026, 11, 2, 12, 0, tzinfo=UTC))["processed"] == 1
    assert processed == ["2026-09-22", "2026-11-02"]
    assert refresh.refresh_status(db, "another-user")["enabled"] is False


def test_interrupted_job_is_visible_and_requires_explicit_retry(db, monkeypatch):
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "false")
    get_settings.cache_clear()
    company = configured_company(db)
    run = refresh.enqueue_company_refresh(db, company.id, "owner")
    run.status = "running"
    db.commit()
    refresh.run_refresh_cycle(db)
    db.refresh(run)
    assert run.status == "failed"
    assert run.error_details_json["error_type"] == "worker_interrupted"
    assert refresh.enqueue_company_refresh(db, company.id, "owner").id != run.id


def test_restart_finishes_only_interrupted_parents_running_children(db, monkeypatch):
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "false")
    get_settings.cache_clear()
    company = configured_company(db)
    parent = refresh.enqueue_company_refresh(db, company.id, "owner")
    parent.status = "running"
    children = [ProcessingRun(run_type="market_data_ingestion", status=status, started_at=datetime.now(UTC),
        metadata_json={"parent_run_id": parent_id}) for parent_id, status in
        [(parent.id, "running"), (parent.id, "success"), (parent.id + 99, "running")]]
    db.add_all(children)
    db.commit()
    refresh.run_refresh_cycle(db)
    for child in children:
        db.refresh(child)
    assert children[0].status == "failed" and children[0].finished_at
    assert children[0].error_details_json["error_type"] == "worker_interrupted"
    assert children[1].status == "success"
    assert children[2].status == "running"


@pytest.fixture
def price_refresh(db, monkeypatch):
    from app.services.market_data import ingestion
    from test_market_ingestion_workflow import Provider

    company = configured_company(db)
    monkeypatch.setenv("FRED_API_KEY", "fixture")
    get_settings.cache_clear()
    counts = {"fetched_count": 1, "created_count": 0, "skipped_duplicate_count": 1, "warnings": []}
    monkeypatch.setattr(refresh, "ingest_fred_series", lambda *args, **kwargs: counts)
    monkeypatch.setattr(refresh, "_refresh_annual_filings", lambda *args, **kwargs: counts)
    monkeypatch.setattr(refresh, "extract_xbrl_candidates", lambda *args, **kwargs: counts)
    provider = Provider()
    provider.provider_name = "fmp"
    monkeypatch.setattr(ingestion, "get_market_data_provider", lambda: provider)

    def execute():
        run = refresh.enqueue_company_refresh(db, company.id, "admin_user_id_fallback")
        result = refresh.execute_refresh(db, run)
        step, = [step for step in result.metadata_json["steps"] if step["name"] == "Prices"]
        return result, step

    return provider, execute


def test_price_step_records_quote_and_bar_counts_and_all_existing_identities(price_refresh, monkeypatch):
    provider, execute = price_refresh
    fetch_quote = provider.get_quote
    async def stale_quote(request):
        quote = await fetch_quote(request)
        return quote.model_copy(update={"source_timestamp": datetime(2026, 8, 1, 16, tzinfo=UTC),
                                        "observed_at": datetime(2026, 8, 3, 12, tzinfo=UTC)})
    monkeypatch.setattr(provider, "get_quote", stale_quote)
    first, step = execute()
    assert first.status == step["status"] == "success"
    assert (step["provider"], step["coverage"], step["fetched_count"], step["history_count"]) == ("fmp", "quote_and_history", 2, 1)
    assert (step["created_count"], step["skipped_duplicate_count"]) == (2, 0)
    assert step["quote_source_timestamp"] == "2026-08-01T16:00:00+00:00"
    assert step["quote_observed_at"] == "2026-08-03T12:00:00+00:00"
    assert any("24 hours" in warning for warning in step["warnings"])
    second, again = execute()
    assert second.status == "success"
    assert (again["fetched_count"], again["created_count"], again["skipped_duplicate_count"]) == (2, 0, 2)
    assert second.id != first.id and again["run_id"] != step["run_id"]


def test_combined_price_fetch_keeps_official_trading_date_in_both_receipts(price_refresh, db, monkeypatch):
    from datetime import date

    provider, execute = price_refresh
    fetch_quote = provider.get_quote
    fetch_bars = provider.get_historical_prices
    async def combined(request, days):
        quote = (await fetch_quote(request)).model_copy(update={
            "source_date": date(2026, 8, 7), "source_timestamp": None,
            "observed_at": datetime(2026, 8, 10, 12, tzinfo=UTC)})
        return quote, await fetch_bars(request, days=days)
    monkeypatch.setattr(provider, "get_quote_and_history", combined, raising=False)
    monkeypatch.setattr(provider, "get_quote", lambda *a: pytest.fail("Duplicated quote request"))
    parent, step = execute()
    assert parent.status == "success"
    assert parent.metadata_json["target_companies"] == [{"company_id": parent.company_id, "ticker": "Q"}]
    assert step["quote_source_date"] == "2026-08-07"
    assert step["quote_source_timestamp"] is None
    child = db.get(ProcessingRun, step["run_id"])
    assert child.metadata_json["quote_source_date"] == "2026-08-07"
    assert child.metadata_json["history_count"] == step["history_count"] == 1


def test_price_step_withholds_full_success_for_quote_without_history_or_timestamp(price_refresh, monkeypatch):
    provider, execute = price_refresh
    fetch_quote = provider.get_quote
    async def quote_without_timestamp(request):
        quote = await fetch_quote(request)
        return quote.model_copy(update={"source_timestamp": None, "warnings": ["Mock Data provider qualification"]})
    async def no_bars(request, days):
        assert days == 7
        return []
    monkeypatch.setattr(provider, "get_quote", quote_without_timestamp)
    monkeypatch.setattr(provider, "get_historical_prices", no_bars)
    parent, step = execute()
    assert parent.status == step["status"] == "partial_success"
    assert step["coverage"] == "quote_only" and step["history_count"] == 0 and step["fetched_count"] == 1
    assert step["quote_source_timestamp"] is None and step["quote_observed_at"]
    assert any("No daily history" in warning for warning in step["warnings"])
    assert any("no provider timestamp" in warning for warning in step["warnings"])


@pytest.mark.parametrize("code,expected_status,retryable", [
    ("PROVIDER_NOT_CONFIGURED", "not_configured", False), ("PROVIDER_ENTITLEMENT_REQUIRED", "not_available", False),
    ("PROVIDER_AUTHENTICATION_FAILED", "failed", False), ("PROVIDER_UNSUPPORTED_IDENTITY", "not_available", False),
    ("PROVIDER_RATE_LIMITED", "failed", True), ("PROVIDER_TIMEOUT", "failed", True),
])
def test_price_failure_preserves_safe_provider_code_and_child_receipt(price_refresh, db, monkeypatch, code, expected_status, retryable):
    from app.services.market_data.base import MarketDataProviderError

    provider, execute = price_refresh
    async def unavailable(request):
        raise MarketDataProviderError(code=code, provider="fmp", retryable=retryable, message="private upstream URL")
    monkeypatch.setattr(provider, "get_quote", unavailable)
    parent, step = execute()
    assert parent.status == "partial_success" and step["status"] == expected_status
    assert step["error_code"] == code and step["retryable"] is retryable and step["provider"] == "fmp"
    assert step["coverage"] == "unavailable" and step["fetched_count"] == step["created_count"] == 0
    child = db.get(ProcessingRun, step["run_id"])
    assert child.status == "failed" and child.metadata_json["parent_run_id"] == parent.id
    assert "private upstream URL" not in str((parent.metadata_json, child.error_details_json))


def test_queued_refresh_recovers_from_worker_stop_and_provider_timeout(client, db, price_refresh, monkeypatch):
    """Mock Data. Queue and read every attempt through the owned company API."""
    from app.models import MarketPrice
    from app.services.market_data.base import MarketDataProviderError

    provider, _ = price_refresh
    company = db.scalars(select(Company).where(Company.ticker == "Q")).one()
    queue_path = f"/companies/{company.id}/valuation-source-refresh"
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "false")
    get_settings.cache_clear()

    def enqueue():
        response = client.post(queue_path)
        assert response.status_code == 202
        return response.json()["data"]["id"]

    def receipt(run_id):
        response = client.get(f"/valuation-source-refresh/{run_id}")
        assert response.status_code == 200
        return response.json()["data"]

    def stop_worker(*args):
        raise SystemExit("Mock Data worker stop")

    stopped_id = enqueue()
    with monkeypatch.context() as stopped:
        stopped.setattr(refresh, "_refresh_annual_filings", stop_worker)
        with pytest.raises(SystemExit, match="Mock Data worker stop"):
            refresh.run_refresh_cycle(db)
    assert receipt(stopped_id)["status"] == "running"
    assert refresh.run_refresh_cycle(db)["processed"] == 0
    stopped_receipt = receipt(stopped_id)
    assert stopped_receipt["status"] == "failed" and stopped_receipt["finished_at"]
    interrupted_child = db.scalars(select(ProcessingRun).where(
        ProcessingRun.metadata_json["parent_run_id"].as_integer() == stopped_id,
        ProcessingRun.run_type == "sec_filing_ingestion",
    )).one()
    assert interrupted_child.error_details_json["error_type"] == "worker_interrupted"

    async def timeout(request):
        raise MarketDataProviderError(code="PROVIDER_TIMEOUT", provider=provider.provider_name,
            message="Mock Data upstream private detail", retryable=True)

    timed_out_id = enqueue()
    with monkeypatch.context() as unavailable:
        unavailable.setattr(provider, "get_quote", timeout)
        assert refresh.run_refresh_cycle(db)["processed"] == 1
    timeout_receipt = receipt(timed_out_id)
    price_failure, = [step for step in timeout_receipt["steps"] if step["name"] == "Prices"]
    failed_child = db.get(ProcessingRun, price_failure["run_id"])
    assert timeout_receipt["status"] == "partial_success"
    assert price_failure["error_code"] == "PROVIDER_TIMEOUT" and price_failure["retryable"]
    assert failed_child.status == "failed" and failed_child.finished_at
    assert failed_child.metadata_json["parent_run_id"] == timed_out_id
    assert "upstream private detail" not in str((timeout_receipt, failed_child.error_details_json))
    assert db.scalars(select(MarketPrice)).all() == []
    assert refresh.run_refresh_cycle(db)["processed"] == 0

    recovered_id = enqueue()
    assert len({stopped_id, timed_out_id, recovered_id}) == 3
    assert refresh.run_refresh_cycle(db)["processed"] == 1
    recovered = receipt(recovered_id)
    price_success, = [step for step in recovered["steps"] if step["name"] == "Prices"]
    assert recovered["status"] == price_success["status"] == "success"
    assert price_success["coverage"] == "quote_and_history" and price_success["created_count"] == 2
    assert db.get(ProcessingRun, price_success["run_id"]).metadata_json["parent_run_id"] == recovered_id
    assert client.get(queue_path).json()["data"]["latest_run"]["id"] == recovered_id
    assert receipt(stopped_id) == stopped_receipt and receipt(timed_out_id) == timeout_receipt
