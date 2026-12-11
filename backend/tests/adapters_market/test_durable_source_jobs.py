import asyncio
from datetime import UTC, datetime, timedelta
import json

import pytest
from sqlalchemy import select

from app.api.dependencies import get_current_user
from app.main import app
from app.models.processing_run import ProcessingRun
from app.models.raw_document import RawDocument
from app.providers.market_data import transport
from app.schemas.source_jobs import SourceJobSubmit
from app.services.market_data import source_jobs as jobs

OWNER = "admin_user_id_fallback"
NOW = datetime(2026, 1, 1, tzinfo=UTC)
PAYLOAD = {"idempotency_key":"mock-job-1", "request":{"id_type":"TICKER", "id_value":"MOCK"}}
ROWS = [{"data":[{"figi":"MOCK-FIGI","ticker":"MOCK"}]}]


def submit(db, key="mock-job-1"):
    return jobs.submit_job(db, OWNER, SourceJobSubmit(**{**PAYLOAD, "idempotency_key":key}), now=NOW)


def captured(when=NOW, text=None):
    raw = json.dumps(ROWS) if text is None else text
    return transport.CapturedResponse("https://api.openfigi.com/v3/mapping",
        {"params":{}, "body":[{"idType":"TICKER", "idValue":"MOCK", "includeUnlistedEquities":False}]},
        json.loads(raw), raw, when)


def test_http_idempotency_conflict_and_owner_boundaries(client, db):
    url = "/api/data-adapters/jobs"
    first = client.post(url + "/openfigi", json=PAYLOAD).json()["data"]
    assert first["status"] == "queued" and first["attempt_count"] == 0 and first["result"] is None
    assert client.post(url + "/openfigi", json=PAYLOAD).json()["data"]["id"] == first["id"]
    changed = {**PAYLOAD, "request":{"id_type":"TICKER","id_value":"DIFFERENT"}}
    assert client.post(url + "/openfigi", json=changed).status_code == 409
    assert db.query(ProcessingRun).filter_by(run_type="data_adapter_identity_job").count() == 1
    show = f"{url}/{first['id']}"
    assert client.get(show).json()["data"]["id"] == first["id"]
    assert "result" not in client.get(url).json()["data"][0]
    app.dependency_overrides[get_current_user] = lambda: {"id":"other-owner"}
    assert client.get(url).json()["data"] == []
    assert client.get(show).status_code == client.post(show + "/cancel").status_code == 404


def test_checkpoint_recovery_and_stale_lease_fencing(db, monkeypatch):
    job = submit(db)
    first = jobs.claim_job(db, now=NOW)
    assert not jobs.claim_job(db, now=NOW)
    assert jobs.checkpoint_response(db, first, captured(), now=NOW)
    resumed_at = NOW + timedelta(seconds=jobs.LEASE_SECONDS)
    second = jobs.claim_job(db, now=resumed_at)
    assert second.token != first.token and second.checkpoint_document_id is not None
    assert not jobs.complete_job(db, first, now=resumed_at)
    assert not jobs.fail_attempt(db, first, "MOCK_FAILURE", retryable=True, now=resumed_at)
    assert jobs.complete_job(db, second, now=resumed_at)
    assert jobs.job_detail(db, job).result.observed_at == NOW
    run = db.get(ProcessingRun, job.processing_run_id)
    assert run.status == "success" and job.attempt_count == 1 and run.finished_at == job.finished_at
    assert run.metadata_json["source_document_ids"] == [second.checkpoint_document_id]
    assert db.get(RawDocument, second.checkpoint_document_id).raw_text == json.dumps(ROWS)


def test_cancel_during_external_or_checkpoint_holds_terminal_result(db):
    job = submit(db)
    first = jobs.claim_job(db, now=NOW)
    jobs.cancel_job(db, OWNER, job.id, now=NOW)
    assert not jobs.checkpoint_response(db, first, captured(), now=NOW)
    assert jobs.cancel_job(db, OWNER, job.id, now=NOW).status == "cancelled"
    assert db.scalar(select(RawDocument.id)) is None
    other = submit(db, "mock-2")
    second = jobs.claim_job(db, now=NOW)
    assert jobs.checkpoint_response(db, second, captured(), now=NOW)
    jobs.cancel_job(db, OWNER, other.id, now=NOW)
    assert not jobs.complete_job(db, second, now=NOW)
    assert other.checkpoint_document_id is not None and jobs.job_detail(db, other).result is None
    assert db.get(ProcessingRun, other.processing_run_id).status == "cancelled"


def test_transient_retry_and_worker_loss_are_bounded(db):
    job = submit(db)
    claim = jobs.claim_job(db, now=NOW)
    assert jobs.fail_attempt(db, claim, "PROVIDER_RATE_LIMITED", retryable=True, now=NOW)
    assert job.next_attempt_at.replace(tzinfo=UTC) == NOW + timedelta(seconds=5)
    assert not jobs.claim_job(db, now=NOW)
    second = jobs.claim_job(db, now=NOW + timedelta(seconds=5))
    assert jobs.fail_attempt(db, second, "PROVIDER_TIMEOUT", retryable=True, now=NOW + timedelta(seconds=5))
    third = jobs.claim_job(db, now=NOW + timedelta(seconds=20))
    assert third is not None
    assert not jobs.claim_job(db, now=NOW + timedelta(seconds=20 + jobs.LEASE_SECONDS))
    assert job.status == "failed" and job.attempt_count == jobs.MAX_ATTEMPTS
    assert db.get(ProcessingRun, job.processing_run_id).error_details_json["code"] == "SOURCE_JOB_ATTEMPTS_EXHAUSTED"


def test_worker_preserves_failed_mapping_and_redacts_error(db, monkeypatch):
    job = submit(db)
    original = '[{"error":"Mock Data rejection with provider internal text"}]'
    monkeypatch.setattr(transport, "fetch_fixed", lambda *args, **kwargs:
                        transport.WireResponse(json.loads(original), original, {}, NOW))
    assert asyncio.run(jobs.run_next_job(db)) and not asyncio.run(jobs.run_next_job(db))
    assert job.status == "failed" and job.last_error_code == "PROVIDER_MAPPING_REJECTED"
    assert db.get(RawDocument, job.checkpoint_document_id).raw_text == original
    assert "internal text" not in str(jobs.job_detail(db, job))


def test_exact_text_dedup_and_per_lookup_observation(db, monkeypatch):
    times = iter((NOW, NOW + timedelta(days=1), NOW + timedelta(days=2)))
    bodies = iter((json.dumps(ROWS), json.dumps(ROWS), json.dumps(ROWS, indent=2)))
    def fetch(*args, **kwargs):
        return transport.WireResponse(ROWS, next(bodies), {}, next(times))
    monkeypatch.setattr(transport, "fetch_fixed", fetch)
    outputs = []
    for key in ("first", "second", "third"):
        job = submit(db, key)
        assert asyncio.run(jobs.run_next_job(db))
        detail = jobs.job_detail(db, job)
        assert detail.result.resolution == "candidate"
        outputs.append(detail)
    assert outputs[0].checkpoint_document_id == outputs[1].checkpoint_document_id
    assert outputs[2].checkpoint_document_id != outputs[0].checkpoint_document_id
    assert outputs[1].result.observed_at == NOW + timedelta(days=1)
    assert db.query(RawDocument).count() == 2


def test_retryable_fetch_preserves_sanitized_code(db, monkeypatch):
    job = submit(db)
    def rejected(*args, **kwargs):
        raise transport.provider_error("openfigi", "PROVIDER_RATE_LIMITED", "Mock Data private detail",
                                       retryable=True)
    monkeypatch.setattr(transport, "fetch_fixed", rejected)
    assert asyncio.run(jobs.run_next_job(db))
    assert job.status == "retrying" and job.last_error_code == "PROVIDER_RATE_LIMITED"
    assert "private detail" not in str(db.get(ProcessingRun, job.processing_run_id).metadata_json)


def test_worker_heartbeat_is_read_only_throttled_and_expires(client, db):
    from app.services.market_data import source_worker_status as worker
    assert client.get("/api/data-adapters/jobs/worker-status").json()["data"]["status"] == "never_seen"
    worker.mark_worker_seen(db, now=NOW)
    worker.mark_worker_seen(db, now=NOW + timedelta(seconds=2))
    assert worker.get_worker_status(db, now=NOW + timedelta(seconds=2)).last_seen_at == NOW
    worker.mark_worker_seen(db, now=NOW + timedelta(seconds=30))
    stale = worker.get_worker_status(db, now=NOW + timedelta(seconds=120))
    assert stale.status == "stale" and stale.last_seen_at == NOW + timedelta(seconds=30)
    worker.mark_worker_seen(db, now=NOW + timedelta(seconds=121))
    assert worker.get_worker_status(db, now=NOW + timedelta(seconds=121)).status == "recent"


def test_finalization_process_death_is_bounded_and_keeps_original(db):
    job = submit(db)
    first = jobs.claim_job(db, now=NOW)
    assert jobs.checkpoint_response(db, first, captured(), now=NOW)
    for i in range(1, jobs.MAX_FINALIZATION_ATTEMPTS):
        resumed = jobs.claim_job(db, now=NOW + timedelta(seconds=i * jobs.LEASE_SECONDS))
        assert resumed.checkpoint_document_id == job.checkpoint_document_id
    assert jobs.claim_job(db, now=NOW + timedelta(seconds=jobs.MAX_FINALIZATION_ATTEMPTS * jobs.LEASE_SECONDS)) is None
    assert job.status == "failed" and job.last_error_code == "SOURCE_JOB_FINALIZATION_EXHAUSTED"
    assert job.attempt_count == 1 and job.finalization_attempts == jobs.MAX_FINALIZATION_ATTEMPTS
    assert db.get(RawDocument, job.checkpoint_document_id).raw_text == json.dumps(ROWS)
