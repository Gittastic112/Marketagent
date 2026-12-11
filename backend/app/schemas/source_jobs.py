from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.data_adapters import IdentityMappingRequest, IdentityMappingResult


class SourceJobSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idempotency_key: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._:-]+$")
    request: IdentityMappingRequest


class SourceJobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    processing_run_id: int
    request: IdentityMappingRequest
    request_hash: str
    status: Literal["queued", "running", "retrying", "succeeded", "failed", "cancelled"]
    attempt_count: int
    max_attempts: int = 3
    finalization_attempts: int
    max_finalization_attempts: int = 3
    submitted_at: datetime
    next_attempt_at: datetime | None
    finished_at: datetime | None
    lease_expires_at: datetime | None
    checkpoint_document_id: int | None
    last_error_code: str | None


class SourceJobRead(SourceJobSummary):
    result: IdentityMappingResult | None = None


class SourceWorkerStatus(BaseModel):
    status: Literal["recent", "stale", "never_seen"]
    last_seen_at: datetime | None
    checked_at: datetime
    stale_after_seconds: int
