from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SourceJob(Base):
    __tablename__ = "source_jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_source_jobs_owner_key"),
        Index("ix_source_jobs_ready", "status", "next_attempt_at", "lease_expires_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    idempotency_key: Mapped[str] = mapped_column(String(80))
    processing_run_id: Mapped[int] = mapped_column(ForeignKey("processing_runs.id"), unique=True)
    request: Mapped[dict] = mapped_column(JSON)
    request_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))
    attempt_count: Mapped[int] = mapped_column(default=0)
    finalization_attempts: Mapped[int] = mapped_column(default=0)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[str | None] = mapped_column(String(36))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checkpoint_document_id: Mapped[int | None] = mapped_column(ForeignKey("raw_documents.id"))
    checkpoint_observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checkpoint_raw_hash: Mapped[str | None] = mapped_column(String(64))
    last_error_code: Mapped[str | None] = mapped_column(String(80))


class SourceWorkerHeartbeat(Base):
    __tablename__ = "source_worker_heartbeats"

    worker_role: Mapped[str] = mapped_column(String(40), primary_key=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    release_id: Mapped[str | None] = mapped_column(String(40))
