"""Durable job ownership, competing workers and abrupt process exit on PostgreSQL."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import json
import multiprocessing
import os
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.orm import Session

from app.models import ProcessingRun, RawDocument, User
from app.models.source_job import SourceJob
from app.providers.market_data import transport
from app.providers.market_data.transport import CapturedResponse, WireResponse
from app.schemas.source_jobs import SourceJobSubmit
from app.services.market_data import source_jobs
from app.services.market_data.source_worker_status import STALE_AFTER_SECONDS, get_worker_status, mark_worker_seen
from test_ingestion_postgres import pg_engine
from test_legacy_preservation_postgres import predecessor


OWNER = "mock-job-owner"
OTHER = "mock-job-colleague"


@pytest.fixture
def users(pg_engine):
    with Session(pg_engine) as db:
        for user_id in (OWNER, OTHER):
            db.add(User(id=user_id, email=f"{user_id}@example.invalid", name="Mock Data researcher"))
        db.commit()


def submission(key="mock-key"):
    return SourceJobSubmit(idempotency_key=key, request={"id_type": "TICKER", "id_value": "MOCK"})


def race(engine, operation):
    gate = Barrier(2)

    def run():
        with Session(engine) as db:
            gate.wait(timeout=10)
            return operation(db)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run) for _ in range(2)]
        return [future.result(timeout=30) for future in futures]


def test_submissions_and_competing_claims_are_atomic_and_owner_scoped(pg_engine, users):
    now = datetime.now(UTC)
    ids = race(pg_engine, lambda db: source_jobs.submit_job(db, OWNER, submission(), now=now).id)
    assert ids[0] == ids[1]
    claims = race(pg_engine, lambda db: source_jobs.claim_job(db, now=now))
    assert [claim.job_id for claim in claims if claim is not None] == [ids[0]]
    with Session(pg_engine) as db:
        assert db.scalar(select(func.count()).select_from(ProcessingRun)) == 1
        conflicting = SourceJobSubmit(idempotency_key="mock-key", request={"id_type": "TICKER", "id_value": "OTHER"})
        with pytest.raises(source_jobs.IdempotencyConflict):
            source_jobs.submit_job(db, OWNER, conflicting, now=now)
        assert source_jobs.cancel_job(db, OTHER, ids[0], now=now) is None
        assert db.get(SourceJob, ids[0]).status == "running"
        other = source_jobs.submit_job(db, OTHER, submission(), now=now)
        assert other.id != ids[0]
        assert db.scalar(select(func.count()).select_from(ProcessingRun)) == 2
        cancelled = source_jobs.cancel_job(db, OWNER, ids[0], now=now)
        assert cancelled.status == "cancelled"
        stale = next(claim for claim in claims if claim is not None)
        assert not source_jobs.fail_attempt(db, stale, "PROVIDER_TIMEOUT", retryable=True, now=now)
        assert db.get(SourceJob, ids[0]).status == "cancelled"


def test_retry_limit_and_clock_survive_new_sessions(pg_engine, users):
    now = datetime.now(UTC)
    with Session(pg_engine) as db:
        job_id = source_jobs.submit_job(db, OWNER, submission(), now=now).id
    for attempt in range(1, source_jobs.MAX_ATTEMPTS + 1):
        with Session(pg_engine) as db:
            claim = source_jobs.claim_job(db, now=now)
            assert claim.job_id == job_id
            assert source_jobs.fail_attempt(db, claim, "PROVIDER_TIMEOUT", retryable=True, now=now)
        with Session(pg_engine) as db:
            job = db.get(SourceJob, job_id)
            assert job.attempt_count == attempt
            if attempt < source_jobs.MAX_ATTEMPTS:
                assert job.status == "retrying" and job.next_attempt_at > now
                assert source_jobs.claim_job(db, now=job.next_attempt_at - timedelta(microseconds=1)) is None
                now = job.next_attempt_at
            else:
                assert job.status == "failed" and job.finished_at is not None
                assert source_jobs.claim_job(db, now=now + timedelta(days=1)) is None
                assert db.get(ProcessingRun, job.processing_run_id).status == "failed"


def mock_response(call_log, observed_at=None):
    def fetch(*args, **kwargs):
        with Path(call_log).open("a") as record:
            record.write("public read\n")
        payload = [{"data": [{"figi": "TEST-FIGI", "ticker": "MOCK"}]}]
        return WireResponse(payload=payload, raw_text=json.dumps(payload), headers={}, observed_at=observed_at or datetime.now(UTC))

    return fetch


def interrupted_worker(schema, call_log, save_checkpoint):
    """Exit without cleanup immediately before/after the response transaction commits."""
    engine = create_engine(os.environ["INGESTION_TEST_DATABASE_URL"],
                           execution_options={"schema_translate_map": {None: schema}})
    checkpoint = source_jobs.checkpoint_response

    def stop(db, claim, capture, **kwargs):
        if save_checkpoint and not checkpoint(db, claim, capture, **kwargs):
            raise AssertionError("Expected the live worker to own its response checkpoint")
        os._exit(73)

    with patch.object(transport, "fetch_fixed", mock_response(call_log)), patch.object(source_jobs, "checkpoint_response", stop):
        with Session(engine) as db:
            asyncio.run(source_jobs.run_next_job(db))


@pytest.mark.parametrize("save_checkpoint", [False, True], ids=["response-before-commit", "committed-before-publication"])
def test_real_worker_exit_recovery_has_one_published_receipt(pg_engine, users, tmp_path, monkeypatch, save_checkpoint):
    with Session(pg_engine) as db:
        job_id = source_jobs.submit_job(db, OWNER, submission()).id
    call_log = tmp_path / "provider-calls"
    schema = pg_engine.get_execution_options()["schema_translate_map"][None]
    child = multiprocessing.get_context("spawn").Process(target=interrupted_worker, args=(schema, call_log, save_checkpoint))
    child.start()
    try:
        child.join(timeout=90)
        assert child.exitcode == 73
    finally:
        if child.is_alive():
            child.kill()
            child.join(timeout=5)

    with Session(pg_engine) as db:
        interrupted = db.get(SourceJob, job_id)
        assert interrupted.status == "running" and interrupted.attempt_count == 1
        assert (interrupted.checkpoint_document_id is not None) == save_checkpoint
        assert db.scalar(select(func.count()).select_from(RawDocument)) == int(save_checkpoint)
        after_lease = interrupted.lease_expires_at + timedelta(seconds=1)

    # Advance the replacement worker and provider clocks past the untouched persisted lease.
    class ReplacementClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return after_lease.astimezone(tz) if tz else after_lease.replace(tzinfo=None)

    monkeypatch.setattr(source_jobs, "datetime", ReplacementClock)
    monkeypatch.setattr(transport, "fetch_fixed", mock_response(call_log, observed_at=after_lease))
    with Session(pg_engine) as db:
        assert asyncio.run(source_jobs.run_next_job(db))
    with Session(pg_engine) as db:
        job = db.get(SourceJob, job_id)
        expected_calls = 1 if save_checkpoint else 2
        assert job.status == "succeeded" and job.attempt_count == expected_calls
        receipt = db.get(ProcessingRun, job.processing_run_id)
        assert receipt.status == "success"
        assert receipt.finished_at == after_lease and receipt.started_at < receipt.finished_at
        assert receipt.metadata_json["source_document_ids"] == [job.checkpoint_document_id]
        assert receipt.metadata_json["result_snapshot"]["candidates"][0]["figi"] == "TEST-FIGI"
        assert db.scalar(select(func.count()).select_from(RawDocument)) == 1
        assert db.scalar(select(func.count()).select_from(ProcessingRun)) == 1
    assert len(call_log.read_text().splitlines()) == expected_calls


def test_late_worker_cannot_replace_a_fresh_response_or_publish_after_cancellation(pg_engine, users):
    now = datetime.now(UTC)
    payload = [{"data": [{"figi": "MOCK-SECOND-ATTEMPT"}]}]
    capture = CapturedResponse("https://api.openfigi.com/v3/mapping", {}, payload, json.dumps(payload), now)
    with Session(pg_engine) as db:
        job_id = source_jobs.submit_job(db, OWNER, submission(), now=now).id
        old_claim = source_jobs.claim_job(db, now=now)
        after_expiry = db.get(SourceJob, job_id).lease_expires_at + timedelta(seconds=1)
    with Session(pg_engine) as db:
        new_claim = source_jobs.claim_job(db, now=after_expiry)
        assert new_claim.token != old_claim.token
        assert source_jobs.checkpoint_response(db, new_claim, capture, now=after_expiry)
    with Session(pg_engine) as db:
        assert not source_jobs.checkpoint_response(db, old_claim, capture, now=after_expiry)
        assert not source_jobs.complete_job(db, old_claim, now=after_expiry)
        cancelled = source_jobs.cancel_job(db, OWNER, job_id, now=after_expiry)
        assert cancelled.status == "cancelled" and cancelled.checkpoint_document_id is not None
    with Session(pg_engine) as db:
        assert not source_jobs.complete_job(db, new_claim, now=after_expiry)
        run = db.get(ProcessingRun, db.get(SourceJob, job_id).processing_run_id)
        assert run.status == "cancelled" and "result_snapshot" not in run.metadata_json
        assert db.scalar(select(func.count()).select_from(RawDocument)) == 1


def test_upgrade_from_previous_release_keeps_existing_run_and_accepts_jobs(predecessor):
    engine, upgrade = predecessor
    upgrade("x6x6x6x6x6x6")
    existing = {"basis": "Mock Data retained before the migration"}
    with Session(engine) as db:
        db.add(User(id=OWNER, email=f"{OWNER}@example.invalid", name="Mock Data pre-upgrade owner"))
        started = datetime.now(UTC)
        run = ProcessingRun(run_type="mock_predecessor", source_type="fixture", status="success",
                            started_at=started, finished_at=started, metadata_json=existing)
        db.add(run)
        db.commit()
        run_id = run.id
    upgrade("z8z8z8z8z8z8")
    with Session(engine) as db:
        assert db.get(ProcessingRun, run_id).metadata_json == existing
        assert {"source_jobs", "source_worker_heartbeats", "research_preset_revisions", "research_replay_requests"} <= set(inspect(engine).get_table_names())
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "z8z8z8z8z8z8"
        job = source_jobs.submit_job(db, OWNER, submission())
        assert job.status == "queued" and job.processing_run_id != run_id
    now = datetime.now(UTC)
    with Session(engine) as db:
        assert get_worker_status(db, now=now).status == "never_seen"
        # Simulate a predecessor worker before installing the release-aware worker.
        db.execute(text("INSERT INTO source_worker_heartbeats (worker_role, last_seen_at) "
                        "VALUES ('valuation-source', :seen)"), {"seen": now})
        db.commit()
    upgrade("head")
    with Session(engine) as db:
        assert db.get(ProcessingRun, run_id).metadata_json == existing
        assert get_worker_status(db, now=now).last_seen_at == now
        assert db.scalar(text("SELECT release_id FROM source_worker_heartbeats")) is None
        mark_worker_seen(db, now=now)
        from app.services.market_data.source_worker_status import RELEASE
        assert db.scalar(text("SELECT release_id FROM source_worker_heartbeats")) == RELEASE
    with Session(engine) as db:
        assert get_worker_status(db, now=now).status == "recent"
        later = now + timedelta(seconds=STALE_AFTER_SECONDS)
        assert get_worker_status(db, now=later).status == "stale"
        mark_worker_seen(db, now=later)
        assert get_worker_status(db, now=later).last_seen_at == later
