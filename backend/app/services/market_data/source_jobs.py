"""Fenced database leases and an immutable response checkpoint for public OpenFIGI lookups."""
import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from uuid import uuid4

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.processing_run import ProcessingRun
from app.models.raw_document import RawDocument
from app.models.source_job import SourceJob
from app.providers.identity.openfigi import OpenFIGIProvider
from app.providers.market_data.transport import CapturedResponse, WireResponse, response_hash
from app.schemas.data_adapters import IdentityMappingRequest
from app.schemas.source_jobs import SourceJobRead, SourceJobSubmit
from app.services.market_data.adapter_workflow import preserve_adapter_captures
from app.services.market_data.base import MarketDataProviderError

MAX_ATTEMPTS = 3
MAX_FINALIZATION_ATTEMPTS = 3
LEASE_SECONDS = 90
BACKOFF_SECONDS = (5, 15)
TERMINAL = {"succeeded", "failed", "cancelled"}


class IdempotencyConflict(ValueError):
    pass


@dataclass(frozen=True)
class JobClaim:
    job_id: int
    token: str
    request: IdentityMappingRequest
    checkpoint_document_id: int | None


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def submit_job(db: Session, user_id: str, submission: SourceJobSubmit, *, now=None) -> SourceJob:
    now = now or datetime.now(UTC)
    payload = submission.request.model_dump(mode="json")
    digest = response_hash({"workflow": "openfigi-v1", "request": payload})
    same_key = select(SourceJob).where(SourceJob.user_id == user_id,
                                      SourceJob.idempotency_key == submission.idempotency_key)
    job = db.scalar(same_key)
    if job is None:
        run = ProcessingRun(run_type="data_adapter_identity_job", source_type="openfigi",
                            status="queued", started_at=now, metadata_json={
                                "user_id": user_id, "operation": "identity", "provider": "openfigi",
                                "requested_scope": payload, "request_hash": digest, "attempts": [],
                                "request_budget": MAX_ATTEMPTS})
        try:
            db.add(run)
            db.flush()
            job = SourceJob(user_id=user_id, idempotency_key=submission.idempotency_key,
                            request=payload, request_hash=digest, status="queued", submitted_at=now,
                            next_attempt_at=now, attempt_count=0, processing_run_id=run.id)
            db.add(job)
            db.commit()
        except IntegrityError:
            # The losing submission's Processing Run rolls back in the same transaction.
            db.rollback()
            job = db.scalar(same_key)
            if job is None:
                raise
    if job.request_hash != digest:
        raise IdempotencyConflict("This key already belongs to a different request")
    return job


def owned_job(db: Session, user_id: str, job_id: int, *, lock=False) -> SourceJob | None:
    query = select(SourceJob).where(SourceJob.user_id == user_id, SourceJob.id == job_id)
    return db.scalar(query.with_for_update().execution_options(populate_existing=True) if lock else query)


def job_detail(db: Session, job: SourceJob) -> SourceJobRead:
    detail = SourceJobRead.model_validate(job)
    if job.status == "succeeded":
        run = db.get(ProcessingRun, job.processing_run_id)
        return SourceJobRead.model_validate({**detail.model_dump(), "result": run.metadata_json["result_snapshot"]})
    return detail


def latest_jobs(db: Session, user_id: str, limit: int) -> list[SourceJob]:
    return list(db.scalars(select(SourceJob).where(SourceJob.user_id == user_id)
                           .order_by(SourceJob.id.desc()).limit(limit)))


def _event(run: ProcessingRun, kind: str, now: datetime, **details) -> None:
    metadata = dict(run.metadata_json or {})
    events = list(metadata.get("attempts", []))
    events.append({"event": kind, "at": _utc(now).isoformat(), **details})
    run.metadata_json = {**metadata, "attempts": events[-32:]}


def _finish(job: SourceJob, run: ProcessingRun, status: str, now: datetime, code: str | None = None) -> None:
    job.status = status
    job.finished_at = now
    job.last_error_code = code
    job.lease_token = job.lease_expires_at = job.next_attempt_at = None
    run.status = "success" if status == "succeeded" else status
    run.finished_at = now
    run.error_count = int(status == "failed")
    run.error_details_json = {"code": code} if code else None
    _event(run, status, now, attempt=job.attempt_count)


def cancel_job(db: Session, user_id: str, job_id: int, *, now=None) -> SourceJob | None:
    job = owned_job(db, user_id, job_id, lock=True)
    if job is not None and job.status not in TERMINAL:
        _finish(job, db.get(ProcessingRun, job.processing_run_id), "cancelled", now or datetime.now(UTC))
    db.commit()
    return job


def claim_job(db: Session, *, now=None) -> JobClaim | None:
    now = now or datetime.now(UTC)
    due = or_((SourceJob.status.in_(("queued", "retrying"))) & (SourceJob.next_attempt_at <= now),
              (SourceJob.status == "running") & (SourceJob.lease_expires_at <= now))
    job = db.scalar(select(SourceJob).where(due).order_by(SourceJob.id)
                    .with_for_update(skip_locked=True).limit(1).execution_options(populate_existing=True))
    if job is None:
        db.commit()
        return None
    run = db.get(ProcessingRun, job.processing_run_id)
    if job.status == "running":
        _event(run, "lease_expired", now, attempt=job.attempt_count)
    if job.checkpoint_document_id is None:
        if job.attempt_count >= MAX_ATTEMPTS:
            _finish(job, run, "failed", now, "SOURCE_JOB_ATTEMPTS_EXHAUSTED")
            db.commit()
            return None
        job.attempt_count += 1
    else:
        if job.finalization_attempts >= MAX_FINALIZATION_ATTEMPTS:
            _finish(job, run, "failed", now, "SOURCE_JOB_FINALIZATION_EXHAUSTED")
            db.commit()
            return None
        job.finalization_attempts += 1
    job.lease_token = str(uuid4())
    job.lease_expires_at = now + timedelta(seconds=LEASE_SECONDS)
    job.next_attempt_at = None
    job.status = run.status = "running"
    _event(run, "checkpoint_resume" if job.checkpoint_document_id else "lookup_claimed", now,
           attempt=job.attempt_count)
    claim = JobClaim(job.id, job.lease_token, IdentityMappingRequest.model_validate(job.request),
                     job.checkpoint_document_id)
    db.commit()
    return claim


def _leased_job(db: Session, claim: JobClaim, now: datetime) -> SourceJob | None:
    return db.scalar(select(SourceJob).where(SourceJob.id == claim.job_id, SourceJob.status == "running",
        SourceJob.lease_token == claim.token, SourceJob.lease_expires_at > now)
        .with_for_update().execution_options(populate_existing=True))


def checkpoint_response(db: Session, claim: JobClaim, capture: CapturedResponse, *, now=None) -> bool:
    now = now or datetime.now(UTC)
    job = _leased_job(db, claim, now)
    if job is None:
        db.rollback()
        return False
    if job.checkpoint_document_id is None:
        ids, created = preserve_adapter_captures(db, "openfigi", [capture], exact_text=True)
        job.checkpoint_document_id = ids[0]
        job.finalization_attempts = 1
        job.checkpoint_observed_at = capture.observed_at
        job.checkpoint_raw_hash = sha256(capture.raw_text.encode()).hexdigest()
        run = db.get(ProcessingRun, job.processing_run_id)
        run.created_count = created
        run.fetched_count = 1
        run.skipped_duplicate_count = 1 - created
        _event(run, "response_checkpointed", now, attempt=job.attempt_count)
        run.metadata_json = {**run.metadata_json, "source_document_ids": ids,
                             "response_text_sha256": job.checkpoint_raw_hash}
    db.commit()
    return True


def complete_job(db: Session, claim: JobClaim, *, now=None) -> bool:
    now = now or datetime.now(UTC)
    job = _leased_job(db, claim, now)
    if job is None or job.checkpoint_document_id is None:
        db.rollback()
        return False
    doc = db.get(RawDocument, job.checkpoint_document_id)
    run = db.get(ProcessingRun, job.processing_run_id)
    if not doc or not doc.raw_text or sha256(doc.raw_text.encode()).hexdigest() != job.checkpoint_raw_hash:
        _finish(job, run, "failed", now, "SOURCE_JOB_CHECKPOINT_MISMATCH")
    else:
        try:
            # Reconstruct from the captured original. A deduplicated document may have an earlier ingest date.
            response = WireResponse(json.loads(doc.raw_text), doc.raw_text, {}, _utc(job.checkpoint_observed_at))
            result = OpenFIGIProvider().parse_mapping(claim.request, response)
        except (ValueError, MarketDataProviderError) as error:
            code = error.code if isinstance(error, MarketDataProviderError) else "PROVIDER_INVALID_RESPONSE"
            _finish(job, run, "failed", now, code)
        else:
            snapshot = result.model_dump(mode="json")
            run.metadata_json = {**run.metadata_json, "result_snapshot": snapshot,
                                 "result_sha256": response_hash(snapshot)}
            _finish(job, run, "succeeded", now)
    db.commit()
    return True


def fail_attempt(db: Session, claim: JobClaim, code: str, *, retryable: bool, now=None) -> bool:
    now = now or datetime.now(UTC)
    job = _leased_job(db, claim, now)
    if job is None:
        db.rollback()
        return False
    run = db.get(ProcessingRun, job.processing_run_id)
    if retryable and job.attempt_count < MAX_ATTEMPTS:
        job.status = run.status = "retrying"
        job.next_attempt_at = now + timedelta(seconds=BACKOFF_SECONDS[job.attempt_count - 1])
        job.lease_token = job.lease_expires_at = None
        job.last_error_code = code
        _event(run, "retry_scheduled", now, attempt=job.attempt_count, code=code)
    else:
        _finish(job, run, "failed", now, code)
    db.commit()
    return True


async def run_next_job(db: Session) -> bool:
    claim = claim_job(db)
    if claim is None:
        return False
    if claim.checkpoint_document_id is None:
        provider = OpenFIGIProvider(api_key=get_settings().openfigi_api_key)
        try:
            async with asyncio.timeout(45):
                await provider.fetch_mapping(claim.request)
        except MarketDataProviderError as error:
            fail_attempt(db, claim, error.code, retryable=error.retryable)
            return True
        except TimeoutError:
            fail_attempt(db, claim, "PROVIDER_TIMEOUT", retryable=True)
            return True
        if not checkpoint_response(db, claim, provider.captures[0]):
            return True
    complete_job(db, claim)
    return True
