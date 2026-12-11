from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TranscriptPassageReview(Base):
    __tablename__ = "transcript_passage_reviews"
    __table_args__ = (
        UniqueConstraint("user_id", "document_id", "anchor", "version", name="uq_transcript_review_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("raw_documents.id"))
    anchor: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column()
    classification: Mapped[str] = mapped_column(String(32))
    note: Mapped[str] = mapped_column(Text)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TranscriptPollSchedule(Base):
    __tablename__ = "transcript_poll_schedules"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean)
    overlap_days: Mapped[int] = mapped_column()
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_run_id: Mapped[int | None] = mapped_column(ForeignKey("processing_runs.id"))
