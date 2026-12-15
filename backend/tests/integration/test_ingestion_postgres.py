"""Opt-in concurrency proof in a disposable PostgreSQL database, never normal data."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal
import os
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Company, MarketPrice, ProcessingRun, RawDocument
from app.providers.filings import ManualFilingCreate
from app.services.filing_manual import create_manual_filing
from app.services.market_data import ingestion
from app.services.market_data.base import MarketQuoteResult, MarketHistoryResult
from app.services import valuation_source_refresh as refresh


def test_competing_financial_candidate_reviews_reject_the_outdated_writer(pg_engine):
    from fastapi import HTTPException
    from app.models import FinancialExtractionCandidate, Source
    from app.services.financial_extraction import override_candidate_value
    identity = company_id(pg_engine)
    with Session(pg_engine) as db:
        source = Source(name="Mock Data concurrent financial review", source_type="manual", active=True)
        db.add(source); db.flush()
        document = RawDocument(company_id=identity, source_id=source.id, document_type="annual_report", title="Mock Data candidate concurrency",
                               raw_text="Revenue 100", content_hash="mock-candidate-concurrency")
        db.add(document); db.flush()
        candidate = FinancialExtractionCandidate(company_id=identity, raw_document_id=document.id, metric_code="revenue",
            reported_label="Revenue", value=100, unit="USD million", fiscal_year=2025, source_text="Revenue 100")
        db.add(candidate); db.commit()
        candidate_id, inspected_at = candidate.id, candidate.updated_at
    start = Barrier(2)
    def write(value):
        with Session(pg_engine) as db:
            start.wait(timeout=10)
            try:
                override_candidate_value(db, candidate_id, value, "USD million", inspected_at)
                return 200, value
            except HTTPException as error:
                return error.status_code, value
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(write, [200, 300]))
    assert sorted(status for status, _ in results) == [200, 409]
    with Session(pg_engine) as db:
        assert db.get(FinancialExtractionCandidate, candidate_id).value == next(value for status, value in results if status == 200)


def test_due_brief_cycle_on_postgres_records_one_audited_snapshot(pg_engine):
    from datetime import time, timedelta
    from app.models import DailyBrief, DailyBriefSchedule, User
    from app.services.daily_brief_schedule import configure_daily_brief_schedule, run_due_daily_brief_schedules
    now = datetime.now(UTC)
    with Session(pg_engine) as db:
        db.add(User(id="mock-due-cycle", email="mock-due@example.invalid", name="Mock Data scheduler"))
        db.commit()
        schedule = configure_daily_brief_schedule(db, user_id="mock-due-cycle", enabled=True,
            timezone_name="UTC", local_time=time(7), days_of_week=list(range(7)), now=now - timedelta(days=1))
        schedule.next_run_at = now - timedelta(minutes=1)
        db.commit()
        first = run_due_daily_brief_schedules(db, user_id="mock-due-cycle", now=now)
        second = run_due_daily_brief_schedules(db, user_id="mock-due-cycle", now=now)
        assert first["briefs_created"] == 1 and second["briefs_created"] == 0
        assert db.scalar(select(func.count()).select_from(DailyBrief)) == 1
        stored = db.scalar(select(DailyBriefSchedule))
        assert stored.last_status == "success" and stored.next_run_at > now
        run = db.scalar(select(ProcessingRun).where(ProcessingRun.run_type == "daily_brief_schedule"))
        assert run.status == "success" and run.finished_at is not None
        assert run.metadata_json["generation_mode"] == "deterministic_no_external_ai"


@pytest.fixture
def pg_engine():
    url = os.getenv("INGESTION_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires a disposable PostgreSQL ingestion environment")
    parsed = make_url(url)
    assert parsed.drivername.startswith("postgresql") and parsed.database.endswith("_e2e")
    base = create_engine(url)
    schema = "ingestion_test_" + uuid4().hex
    with base.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = base.execution_options(schema_translate_map={None: schema})
    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        # Only the isolated schema allocated above; never public or caller data.
        with base.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        base.dispose()


def company_id(engine):
    with Session(engine) as db:
        company = Company(ticker="MOCK", name="Mock Data concurrency", market="US",
                          primary_exchange="NASDAQ", local_symbol="MOCK", currency="USD")
        db.add(company)
        db.commit()
        return company.id


def test_two_due_financial_workers_create_one_scheduled_receipt(pg_engine, monkeypatch):
    from app.core.config import get_settings
    from app.models.user import User

    owner = "financial-worker-fixture"
    with Session(pg_engine) as db:
        db.add(User(id=owner, email="worker@example.invalid", name="Mock Data"))
        db.commit()
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "true")
    monkeypatch.setenv("VALUATION_REFRESH_OWNER_ID", owner)
    get_settings.cache_clear()
    start = Barrier(2)
    due = datetime(2026, 12, 7, 12, tzinfo=UTC)
    def finish(db, run):
        run.status = "success"
        db.commit()
    monkeypatch.setattr(refresh, "execute_refresh", finish)
    def cycle():
        with Session(pg_engine) as db:
            start.wait(timeout=10)
            return refresh.run_refresh_cycle(db, now=due)["processed"]
    with ThreadPoolExecutor(2) as pool:
        results = [pool.submit(cycle) for _ in range(2)]
        assert sum(result.result(timeout=20) for result in results) == 1
    with Session(pg_engine) as db:
        run = db.scalars(select(ProcessingRun).where(ProcessingRun.run_type == refresh.RUN_TYPE)).one()
        assert run.metadata_json["scheduled_for"] == "2026-12-07"
        assert run.metadata_json["user_id"] == owner


@pytest.mark.parametrize("existing", [False, True])
def test_concurrent_sec_retries_keep_one_identity_and_one_text(pg_engine, monkeypatch, existing):
    from app.models import Source
    from app.services import sec_ingestion as sec
    identity = company_id(pg_engine)
    filing = sec.SecFilingMetadata("0000000001-26-000001", "10-K", date(2026, 1, 1),
        filing_url="https://www.sec.gov/Archives/edgar/data/1/mock.htm")
    with Session(pg_engine, autoflush=False) as db:
        source = Source(name="Mock Data SEC concurrency", source_type="sec")
        db.add(source); db.commit()
        source_id = source.id
        if existing:
            sec.ingest_sec_filing_metadata(db, source_id, identity, [filing])
    fetched = Barrier(2)
    def fetch(*args, **kwargs):
        fetched.wait(timeout=10)
        return "Mock Data immutable SEC text"
    monkeypatch.setattr(sec, "fetch_sec_filing_text", fetch)
    def ingest(_):
        with Session(pg_engine, autoflush=False) as db:
            return sec.ingest_sec_filing_metadata(db, source_id, identity, [filing, filing], download_text=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(ingest, range(2)))
    assert sum(r.created_count for r in results) == int(not existing)
    assert sum(r.completed_text_count for r in results) == int(existing)
    assert sum(r.error_count for r in results) == 0
    assert sum(r.skipped_duplicate_count for r in results) == 3
    with Session(pg_engine) as db:
        document = db.scalar(select(RawDocument))
        assert db.scalar(select(func.count()).select_from(RawDocument)) == 1
        assert document.raw_text == "Mock Data immutable SEC text"


def test_concurrent_price_retries_have_one_quote_and_one_daily_close(pg_engine, monkeypatch):
    identity = company_id(pg_engine)
    fetched = Barrier(2)
    class Provider:
        provider_name = "mock_concurrency"
        async def get_quote(self, request):
            return MarketQuoteResult(provider_name=self.provider_name, provider_symbol="MOCK", ticker="MOCK",
                market="US", exchange="NASDAQ", currency="USD", current_price=Decimal("15"),
                source_timestamp=datetime(2026, 10, 9, tzinfo=UTC))
        async def get_historical_prices(self, request, days):
            fetched.wait(timeout=10)
            return [MarketHistoryResult(provider_name=self.provider_name, provider_symbol="MOCK", ticker="MOCK",
                market="US", exchange="NASDAQ", currency="USD", close_price=Decimal("14"), date=date(2026, 10, 9))]
    monkeypatch.setattr(ingestion, "get_market_data_provider", Provider)
    monkeypatch.setattr(ingestion, "check_price_valuation_divergence", lambda *args, **kwargs: None)
    def ingest():
        with Session(pg_engine, autoflush=False) as db:
            return asyncio.run(ingestion.ingest_company_prices(db, company=db.get(Company, identity), user_id="mock"))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: ingest(), range(2)))
    assert sum(row.created_count for row in results) == 2
    assert sum(row.skipped_duplicate_count for row in results) == 2
    with Session(pg_engine) as db:
        assert db.scalar(select(func.count(MarketPrice.id))) == 2
        assert set(db.execute(select(MarketPrice.price_type, MarketPrice.price))) == {("unknown", Decimal("15")), ("end_of_day", Decimal("14"))}
        assert list(db.scalars(select(ProcessingRun.status))) == ["completed", "completed"]


def test_concurrent_manual_retry_retains_one_source_document(pg_engine):
    identity = company_id(pg_engine)
    start = Barrier(2)
    def create():
        with Session(pg_engine, autoflush=False) as db:
            company = db.get(Company, identity)
            start.wait(timeout=10)
            return create_manual_filing(db, company, ManualFilingCreate(
                document_type="annual_report", title="Mock Data", raw_text="Revenue 100")).id
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: create(), range(2)))
    assert results[0] == results[1]
    with Session(pg_engine) as db:
        assert db.scalar(select(func.count(RawDocument.id))) == 1


def test_worker_lock_prevents_overlap_then_recovers_interrupted_children(pg_engine, monkeypatch):
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "false")
    from app.core.config import get_settings
    get_settings.cache_clear()
    with Session(pg_engine) as db:
        parent = ProcessingRun(run_type=refresh.RUN_TYPE, status="running", started_at=datetime.now(UTC),
                               metadata_json={"user_id": "mock"})
        db.add(parent)
        db.commit()
        child = ProcessingRun(run_type="market_data_ingestion", status="running", started_at=datetime.now(UTC),
                              metadata_json={"parent_run_id": parent.id})
        db.add(child)
        db.commit()
        with pg_engine.connect() as lock:
            assert lock.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": refresh.LOCK_ID})
            assert refresh.run_refresh_cycle(db) == {"processed": 0, "locked": True}
            db.refresh(parent)
            assert parent.status == "running"
            lock.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": refresh.LOCK_ID})
        assert refresh.run_refresh_cycle(db) == {"processed": 0, "locked": False}
        db.refresh(parent)
        db.refresh(child)
        assert parent.status == child.status == "failed"
        assert parent.finished_at and child.finished_at


@pytest.mark.filterwarnings("error:Object of type <DcfAssumptionSet> not in session:sqlalchemy.exc.SAWarning")
def test_competing_saved_valuation_versions_keep_one_winner_and_immutable_history(pg_engine):
    from app.models import User
    from app.models.dcf import DcfAssumptionSet, DcfOutput, ValuationModel
    from app.schemas.valuation_inputs import DcfAssumptionVersionWrite
    from app.services.assumption_versions import AssumptionVersionConflict, create_assumption_version
    from test_implied_pricing_integrity import valid_inputs

    identity = company_id(pg_engine)
    with Session(pg_engine) as db:
        db.add(User(id="mock-valuation-owner", email="mock-valuation@example.invalid", name="Mock Data"))
        db.flush()
        model = ValuationModel(company_id=identity, user_id="mock-valuation-owner", name="Mock Data concurrent save")
        db.add(model)
        db.flush()
        old = create_assumption_version(db, model, DcfAssumptionVersionWrite(**valid_inputs()))
        db.commit()
        model_id, old_id, old_updated = model.id, old.id, old.updated_at
        original_output = db.scalar(select(DcfOutput).where(DcfOutput.assumption_set_id == old_id))
        original_equity = original_output.equity_value

    start = Barrier(2)
    def save(story):
        with Session(pg_engine, autoflush=False) as db:
            model = db.get(ValuationModel, model_id)
            start.wait(timeout=10)
            try:
                row = create_assumption_version(db, model, DcfAssumptionVersionWrite(
                    base_assumption_set_id=old_id, base_assumption_set_updated_at=old_updated, story_text=story))
                db.commit()
                return ("created", row.id)
            except AssumptionVersionConflict:
                db.rollback()
                return ("conflict", None)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(save, ["Mock Data writer A", "Mock Data writer B"]))
    assert sorted(status for status, _ in results) == ["conflict", "created"]
    with Session(pg_engine) as db:
        rows = list(db.scalars(select(DcfAssumptionSet).order_by(DcfAssumptionSet.id)))
        assert len(rows) == 2
        assert rows[0].id == old_id and rows[0].story_text is None
        assert rows[0].updated_at == old_updated
        assert rows[1].story_text in {"Mock Data writer A", "Mock Data writer B"}
        assert rows[1].cash == rows[0].cash == 0
        outputs = list(db.scalars(select(DcfOutput).order_by(DcfOutput.id)))
        assert len(outputs) == 2 and outputs[0].equity_value == original_equity


@pytest.mark.filterwarnings("error:Object of type <DcfAssumptionSet> not in session:sqlalchemy.exc.SAWarning")
def test_identical_reviewed_save_retries_share_one_receipt_and_version(pg_engine):
    from app.models import User
    from app.models.dcf import DcfAssumptionSet, DcfDecisionLog, ValuationModel
    from app.schemas.valuation_inputs import DcfAssumptionVersionWrite
    from app.services.assumption_versions import create_assumption_version, preview_assumption_version
    from test_implied_pricing_integrity import valid_inputs

    identity = company_id(pg_engine)
    with Session(pg_engine) as db:
        db.add(User(id="mock-retry-owner", email="mock-retry@example.invalid")); db.flush()
        model = ValuationModel(company_id=identity, user_id="mock-retry-owner", name="Mock Data reviewed retry")
        db.add(model); db.flush()
        old = create_assumption_version(db, model, DcfAssumptionVersionWrite(**valid_inputs()))
        db.commit()
        payload = dict(base_assumption_set_id=old.id, base_assumption_set_updated_at=old.updated_at,
            cash=10, minority_interests=0, preferred_stock=0, employee_options_value=0, valuation_date="2026-11-12")
        preview = preview_assumption_version(db, model, DcfAssumptionVersionWrite(**payload))
        assert preview["ready"]
        command = DcfAssumptionVersionWrite(**payload, preview_hash=preview["preview_hash"],
            submission_id=uuid4(), change_reason="Mock Data concurrent duplicate")
        model_id = model.id
    start = Barrier(2)
    def save(_):
        with Session(pg_engine, autoflush=False) as db:
            model = db.get(ValuationModel, model_id); start.wait(timeout=10)
            row = create_assumption_version(db, model, command); db.commit()
            return row.id
    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(save, range(2)))
    assert ids[0] == ids[1]
    with Session(pg_engine) as db:
        assert db.query(DcfAssumptionSet).count() == 2
        assert db.query(DcfDecisionLog).count() == 1


def test_competing_stale_acknowledgements_record_one_review(pg_engine):
    from app.models import User
    from app.models.dcf import DcfAssumptionSet, ValuationModel, DcfDecisionLog
    from app.schemas.valuation import StaleValuationReviewCreate
    from app.services.valuation_review import acknowledge_stale_review, stale_review_token
    identity = company_id(pg_engine)
    with Session(pg_engine) as db:
        db.add(User(id="mock-reviewer", email="mock-reviewer@example.invalid", name="Mock Data reviewer"))
        db.flush()
        model = ValuationModel(company_id=identity, name="Mock Data review race", user_id="mock-reviewer")
        db.add(model); db.flush()
        row = DcfAssumptionSet(valuation_model_id=model.id, is_stale=True, stale_reason="Mock Data new filing")
        db.add(row); db.commit()
        row_id = row.id
        request = StaleValuationReviewCreate(expected_updated_at=row.updated_at, review_token=stale_review_token(row),
            reason="Mock Data reviewed; retain the assumptions.")
    started = Barrier(2)
    def review(_):
        with Session(pg_engine) as db:
            started.wait(timeout=10)
            try:
                acknowledge_stale_review(db, row_id, request, "mock-reviewer")
                db.commit()
                return 200
            except ValueError:
                db.rollback()
                return 409
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(review, range(2))) == [200, 409]
    with Session(pg_engine) as db:
        assert db.scalar(select(func.count()).select_from(DcfDecisionLog)) == 1
def test_competing_daily_brief_workers_share_one_durable_claim(pg_engine, monkeypatch):
    from datetime import time, timedelta
    from threading import Event as ThreadEvent
    from app.models import User, DailyBriefSchedule, DailyBrief
    from app.services import daily_brief_schedule as schedules
    owner = "mock-concurrent-brief"
    now = datetime.now(UTC)
    with Session(pg_engine) as db:
        db.add(User(id=owner, email="brief@example.invalid", name="Mock Data worker")); db.commit()
        schedule = schedules.configure_daily_brief_schedule(db, user_id=owner, enabled=True, timezone_name="UTC",
            local_time=time(7), days_of_week=list(range(7)), now=now - timedelta(days=1))
        schedule.next_run_at = now - timedelta(minutes=1); db.commit()
        identity = schedule.id
    entered, release = ThreadEvent(), ThreadEvent()
    original = schedules.MorningBriefingEngine.get_or_generate_briefing
    def held(db, user_id, target_date):
        with Session(pg_engine) as observer:
            row = observer.get(DailyBriefSchedule, identity)
            assert row.last_processing_run_id is not None
            assert observer.get(ProcessingRun, row.last_processing_run_id).status == "running"
        entered.set()
        assert release.wait(15)
        return original(db, user_id, target_date)
    monkeypatch.setattr(schedules.MorningBriefingEngine, "get_or_generate_briefing", held)
    def run():
        with Session(pg_engine) as db:
            return schedules.run_due_daily_brief_schedules(db, now=now)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(run)
        try:
            assert entered.wait(15)
            assert pool.submit(run).result(15)["schedules_checked"] == 0
        finally:
            release.set()
        assert first.result(15)["briefs_created"] == 1
    with Session(pg_engine) as db:
        assert db.scalar(select(func.count()).select_from(DailyBrief)) == 1
        assert db.scalar(select(func.count()).select_from(ProcessingRun)) == 1
        assert db.scalar(select(ProcessingRun.status)) == "success"


def test_replacement_brief_worker_does_not_claim_a_late_workers_snapshot(pg_engine, monkeypatch):
    from datetime import time, timedelta
    from threading import Event as ThreadEvent
    from sqlalchemy import event
    from app.models import User, DailyBrief
    from app.services import daily_brief_schedule as schedules

    now = datetime.now(UTC)
    owner = "mock-expired-brief"
    with Session(pg_engine) as db:
        db.add(User(id=owner, email="expired@example.invalid", name="Mock Data expired worker")); db.commit()
        schedule = schedules.configure_daily_brief_schedule(db, user_id=owner, enabled=True,
            timezone_name="UTC", local_time=time(7), days_of_week=list(range(7)), now=now - timedelta(days=1))
        schedule.next_run_at = now - timedelta(minutes=1); db.commit()
    entered, release, replacement_claim = ThreadEvent(), ThreadEvent(), ThreadEvent()
    original = schedules.MorningBriefingEngine.generate_briefing
    def held(*args, **kwargs):
        entered.set()
        assert release.wait(15)
        return original(*args, **kwargs)
    monkeypatch.setattr(schedules.MorningBriefingEngine, "generate_briefing", held)
    def observe_claim(connection, cursor, statement, parameters, context, executemany):
        if entered.is_set() and statement.startswith("UPDATE ") and "SET last_processing_run_id=" in statement:
            replacement_claim.set()
    event.listen(pg_engine, "before_cursor_execute", observe_claim)
    def run(at):
        with Session(pg_engine) as db:
            return schedules.run_due_daily_brief_schedules(db, now=at)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(run, now)
        try:
            assert entered.wait(15)
            replacement = pool.submit(run, now + timedelta(minutes=11))
            # The replacement reaches its claim while the original still holds
            # the owner lock. Its claim can wait; a second committed run is not
            # a prerequisite for releasing the original worker.
            assert replacement_claim.wait(15)
        finally:
            release.set()
            event.remove(pg_engine, "before_cursor_execute", observe_claim)
        assert first.result(15)["schedules_completed"] == 0
        assert replacement.result(15)["briefs_created"] == 0
    with Session(pg_engine) as db:
        assert db.scalar(select(func.count()).select_from(DailyBrief)) == 1
        assert sorted(db.scalars(select(ProcessingRun.status))) == ["failed", "success"]

def test_concurrent_thesis_changes_are_exact_and_failed_insert_is_atomic(pg_engine):
    from sqlalchemy import event
    from fastapi import HTTPException
    from app.api.routers.thesis_notes import create_thesis_change
    from app.schemas.research import ThesisChangeCreate
    from app.models import ThesisChange, ThesisNote, User
    issuer = company_id(pg_engine)
    with Session(pg_engine) as db:
        db.add(User(id="mock-thesis-author", email="mock-thesis@example.invalid"))
        db.flush()
        note = ThesisNote(company_id=issuer, user_id="mock-thesis-author", title="Mock Data", thesis_text="Fixture")
        db.add(note); db.commit()
        identity = note.id
    payload = ThesisChangeCreate(thesis_note_id=identity, change_summary="Synthetic update", drift_score=0.25)
    start = Barrier(2)
    def submit(_):
        with Session(pg_engine) as db:
            start.wait(timeout=10)
            create_thesis_change(identity, payload, db, {"id": "mock-thesis-author"})
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(submit, range(2)))
    with Session(pg_engine) as db:
        with pytest.raises(HTTPException) as denied:
            create_thesis_change(identity, payload, db, {"id": "another-user"})
        assert denied.value.status_code == 404
        def fail_flush(*_):
            raise RuntimeError("Synthetic storage failure")
        event.listen(db, "after_flush", fail_flush, once=True)
        with pytest.raises(RuntimeError, match="Synthetic storage failure"):
            create_thesis_change(identity, payload, db, {"id": "mock-thesis-author"})
        db.rollback()
    with Session(pg_engine) as db:
        assert db.get(ThesisNote, identity).thesis_drift_score == .5
        assert len(db.scalars(select(ThesisChange).where(ThesisChange.thesis_note_id == identity)).all()) == 2

def test_identical_concurrent_pin_submissions_keep_one_original(pg_engine):
    from app.models import ThesisNote, User
    from app.models.thesis_note import ThesisPricePin
    from app.schemas.price_timeline import PricePinCreate
    from app.services.price_timeline import company_timeline, save_pin

    issuer = company_id(pg_engine)
    owner = "mock-pin-owner"
    with Session(pg_engine) as db:
        db.add(User(id=owner, email="mock-pin@example.invalid"))
        db.flush()
        note = ThesisNote(user_id=owner, company_id=issuer, title="Mock Data", thesis_text="Fixture")
        price = MarketPrice(company_id=issuer, ticker="MOCK", provider_symbol="MOCK", market="US",
                            exchange="NASDAQ", currency="USD", provider_name="fixture",
                            price_type="end_of_day", adjustment_state="unadjusted", claim_type="Mock Data",
                            as_of_date=date(2026, 1, 6), price=Decimal("95"))
        db.add_all([note, price])
        db.commit()
        point = company_timeline(db, issuer, owner, None, None).points[0]
        payload = PricePinCreate(thesis_id=note.id, price_id=price.id, fingerprint=point.fingerprint,
                                 request_id=uuid4(), text="Mock Data concurrent pin")

    start = Barrier(2)

    def submit(_):
        with Session(pg_engine) as db:
            start.wait(timeout=10)
            return save_pin(db, issuer, owner, payload).id

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, retry = pool.map(submit, range(2))
    assert first == retry
    with Session(pg_engine) as db:
        pin = db.scalars(select(ThesisPricePin)).one()
        assert pin.id == first and Decimal(pin.anchor["price"]) == 95


def test_concurrent_backdated_purchases_replay_each_accepted_entry(pg_engine):
    from app.api.routers.portfolios import create_portfolio_transaction
    from app.models import Portfolio, PortfolioCashBalance, PortfolioHolding, PortfolioTransaction, User
    from app.schemas.portfolio import PortfolioTransactionCreate

    issuer = company_id(pg_engine)
    owner = {"id": "mock-ledger-owner"}
    with Session(pg_engine) as db:
        db.add(User(id=owner["id"], email="mock-ledger@example.invalid"))
        db.flush()
        portfolio = Portfolio(user_id=owner["id"], name="Mock Data ledger", base_currency="USD")
        db.add(portfolio)
        db.commit()
        portfolio_id = portfolio.id

    def entry(kind, day, quantity, price=0):
        cash = kind == "deposit"
        return PortfolioTransactionCreate(portfolio_id=portfolio_id, company_id=None if cash else issuer,
            ticker="USD" if cash else "MOCK", currency="USD", transaction_date=date(2026, 1, day),
            transaction_type=kind, quantity=quantity, price=price)

    with Session(pg_engine) as db:
        for row in (entry("deposit", 1, 5000), entry("buy", 2, 10, 100), entry("split", 4, 2)):
            create_portfolio_transaction(row, db, owner)

    start = Barrier(2)

    def backdate(quantity):
        with Session(pg_engine) as db:
            start.wait(timeout=10)
            return create_portfolio_transaction(entry("buy", 3, quantity, 100), db, owner).data.id

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert len(set(pool.map(backdate, (1, 2)))) == 2
    with Session(pg_engine) as db:
        assert db.scalars(select(PortfolioHolding.quantity)).one() == 26
        assert db.scalars(select(PortfolioCashBalance.amount)).one() == 3700
        assert db.scalar(select(func.count()).select_from(PortfolioTransaction)) == 5


@pytest.mark.parametrize("race", ["two_confirmations", "new_revision"])
def test_first_model_confirmation_serializes_with_retries_and_publication(pg_engine, race):
    from fastapi import HTTPException
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session
    from app.db.session import get_db
    from app.main import app
    from app.models import Source, User
    from app.models.dcf import DcfAssumptionSet, DcfDecisionLog, ValuationModel, ValuationSetupDraft
    from app.schemas.first_valuation import FirstModelConfirm
    from app.services.first_valuation import confirm_first_model
    from conftest import TEST_USER_ID
    from test_first_valuation import prepared, fact
    with Session(pg_engine) as db:
        db.add(User(id=TEST_USER_ID,name="Mock reviewer",email="first-save-pg@example.invalid"))
        db.commit()
        app.dependency_overrides[get_db] = lambda: db
        try:
            with TestClient(app) as client:
                root, cmd, issuer, source, selection = prepared(client, db)
                preview = client.post(root+"/preview",json=cmd).json()["data"]
                assert preview["ready"], preview["blockers"]
                company_id, source_id, draft_id = issuer.id, source.id, int(root.split("/")[-1])
        finally:
            app.dependency_overrides.pop(get_db,None)
    frozen=FirstModelConfirm(**cmd, preview_hash=preview["preview_hash"],submission_id=uuid4(),reason="Mock Data concurrency")
    barrier=Barrier(2)
    def confirm():
        with Session(pg_engine) as db:
            draft=db.get(ValuationSetupDraft,draft_id)
            barrier.wait(timeout=10)
            try:
                return confirm_first_model(db,draft,frozen)
            except HTTPException as error:
                assert error.status_code==409
                return None
    def publish():
        with Session(pg_engine) as db:
            barrier.wait(timeout=10)
            issuer=db.scalar(select(Company).where(Company.id==company_id).with_for_update())
            fact(db,issuer,db.get(Source,source_id),101,datetime(2026,11,2,tzinfo=UTC),"racing-r2",
                 accounting_basis="us-gaap",consolidation_scope="consolidated")
            db.commit()
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(confirm)
        b=pool.submit(confirm if race=="two_confirmations" else publish)
        first, second=a.result(timeout=30), b.result(timeout=30)
    with Session(pg_engine) as db:
        if race=="two_confirmations":
            assert first and second and first["model_id"]==second["model_id"]
            assert first["replayed"]!=second["replayed"]
        expected=int(first is not None)
        assert db.query(ValuationModel).count()==db.query(DcfAssumptionSet).count()==db.query(DcfDecisionLog).count()==expected
        if first:
            assert db.get(DcfAssumptionSet,first["assumption_set_id"]).starting_revenue==100_000_000
            assert confirm_first_model(db,db.get(ValuationSetupDraft,draft_id),frozen)["replayed"]


def test_concurrent_source_confirmation_only_one_review_receipt(pg_engine):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from app.models import FinancialExtractionCandidate, FinancialMetric
    from app.schemas.financials import ReviewBatchRequest
    from app.services.financial_review_batch import review_batch
    from app.services.sec_xbrl_extractor import extract_xbrl_candidates

    with Session(pg_engine) as db:
        from app.models import User
        db.add_all([User(id=user, email=f"{user}@example.invalid") for user in ("first", "second")])
        company = Company(name="Mock Data group review", ticker="MOCK", cik="1234", market="US", currency="USD")
        db.add(company)
        db.commit()
        issuer = company.id
        obs = dict(start="2024-01-01", end="2024-12-31", filed="2025-02-14", accn="0000001234-25-000001",
                   val=100, fy=2024, fp="FY", form="10-K")
        facts = {"cik": 1234, "facts": {"us-gaap": {"Revenues": {"units": {"USD": [obs]}}}}}
        extract_xbrl_candidates(db, issuer, http_get=lambda *args, **kwargs: SimpleNamespace(
            json=lambda: facts, raise_for_status=lambda: None, status_code=200))
        checks = {user: review_batch(db, issuer, user_id=user) for user in ("first", "second")}
        candidate_id = checks["first"]["items"][0]["id"]
    start = Barrier(2)

    def write(user):
        with Session(pg_engine) as db:
            start.wait(timeout=10)
            try:
                request = ReviewBatchRequest(fingerprint=checks[user]["fingerprint"], candidate_ids=[candidate_id])
                review_batch(db, issuer, request=request, user_id=user)
                return 200, user
            except HTTPException as error:
                return error.status_code, user

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(write, ["first", "second"]))
    assert [status for status, _ in results] == [200, 409]
    with Session(pg_engine) as db:
        row = db.get(FinancialExtractionCandidate, candidate_id)
        assert row.source_locator_json["batch_review"]["user_id"] == results[0][1]
        assert db.scalar(select(FinancialMetric)) is None


def test_deferred_refresh_does_not_block_next_owner_or_run_early(pg_engine, monkeypatch):
    from datetime import timedelta
    from app.core.config import get_settings
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "false")
    get_settings.cache_clear()
    now = datetime.now(UTC).replace(microsecond=0)
    claimed = []

    def finish(db, run):
        claimed.append(run.metadata_json["user_id"])
        run.status = "success"
        db.commit()

    monkeypatch.setattr(refresh, "execute_refresh", finish)
    with Session(pg_engine) as db:
        for meta in [{"user_id":"later", "retry_after_epoch":int(now.timestamp())+60}, {"user_id":"now"}]:
            db.add(ProcessingRun(run_type=refresh.RUN_TYPE, status="queued", started_at=now, metadata_json=meta))
        db.commit()
        assert refresh.run_refresh_cycle(db, now=now)["processed"] == 1
        assert claimed == ["now"]
        assert refresh.run_refresh_cycle(db, now=now+timedelta(seconds=59))["processed"] == 0
        assert refresh.run_refresh_cycle(db, now=now+timedelta(seconds=60))["processed"] == 1
        assert claimed == ["now", "later"]


def test_large_shared_document_preserves_issuer_and_revision_cap(pg_engine):
    """Mock Data scale check. Durations are observations, never flaky CI limits."""
    from time import perf_counter
    from sqlalchemy import insert
    from app.models import FinancialExtractionCandidate, Source, SourceFactRevision
    from app.services.dated_financial_inputs import dated_financial_inputs

    with Session(pg_engine) as db:
        source = Source(name="Mock Data", source_type="filing")
        db.add(source)
        db.flush()
        published = datetime(2026, 1, 15, tzinfo=UTC)
        for i in range(1, 101):
            company = Company(ticker=f"T{i}", name=f"Mock Data {i}", market="US")
            db.add(company)
            db.flush()
            document = RawDocument(company_id=company.id, source_id=source.id, title="Mock Data",
                document_type="annual_report", published_at=published, content_hash=f"scale-{i}",
                raw_payload_json={"source_kind": "manual", "text": "Mock Data" * (120000 if i == 1 else 100)})
            db.add(document)
            db.flush()
            if i == 1:
                target = company.id
                target_document = document.id
            shared = dict(company_id=company.id, raw_document_id=document.id, value=i, unit="USD",
                          period_type="annual")
            ids = range(i * 10000, i * 10000 + (2001 if i == 1 else 200))
            db.execute(insert(FinancialExtractionCandidate), [
                dict(shared, id=k, metric_code="revenue", reported_label="Revenue", fiscal_year=2025,
                     source_text="Mock Data", review_status="promoted") for k in ids])
            db.execute(insert(SourceFactRevision), [
                dict(shared, financial_candidate_id=k, fact_key="revenue", effective_at=date(2025, 12, 31),
                     observed_at=published, revision_number=n) for n, k in enumerate(ids, 1)])
            if i in (20, 100):
                start = perf_counter()
                report = dated_financial_inputs(db, target, valuation_date=date(2026, 2, 1))
                print(f"Mock Data: {i} issuers, {2001 + (i-1)*200} revisions, {(perf_counter()-start)*1000:.1f} ms")
                rows = report["rows"][0]["sources"]
                assert report["truncated"] and len(rows) == 2000
                assert {row["document_id"] for row in rows} == {target_document}
                assert [row["revision_number"] for row in rows] == list(range(2001, 1, -1))


def test_earnings_worker_race_does_not_send_two_requests(pg_engine, monkeypatch):
    from datetime import timedelta
    from app.models import Portfolio, PortfolioHolding, Source, User
    from app.schemas.earnings import EarningsAction
    from app.services import earnings_monitor as monitor

    owner = "mock-earnings-owner"
    now = datetime(2026, 9, 22, 13, tzinfo=UTC)
    calls = []
    monkeypatch.setattr(monitor, "get_valid_sec_user_agent", lambda: "Mock Data")
    monkeypatch.setattr(monitor.sources, "discover", lambda cik: calls.append(cik) or [])
    with Session(pg_engine) as db:
        db.add(User(id=owner, email="mock-earnings@example.invalid", name="Mock Data owner"))
        db.flush()
        company = Company(name="Mock Data issuer", ticker="MOCK", cik="1234", market="US",
                          currency="USD", primary_exchange="NASDAQ", local_symbol="MOCK")
        portfolio = Portfolio(user_id=owner, name="Mock Data earnings")
        db.add_all([company, portfolio, Source(name="Mock Data SEC", source_type="sec")])
        db.flush()
        db.add(PortfolioHolding(portfolio_id=portfolio.id, company_id=company.id, ticker="MOCK",
                                as_of_date=now.date(), quantity=1))
        db.commit()
        monitor.queue(db, owner, company.id, now)
        assert refresh.run_refresh_cycle(db, now=now)["processed"] == 1
        monitor.record(db, owner, company.id, EarningsAction(action="automation", mode="check"), now)
    start = Barrier(2)
    def poll(_):
        with Session(pg_engine) as db:
            start.wait(timeout=10)
            return refresh.run_refresh_cycle(db, now=now + timedelta(days=1))["processed"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(pool.map(poll, range(2))) == 1
    assert calls == ["1234", "1234"]
