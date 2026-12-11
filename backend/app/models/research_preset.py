from datetime import UTC, datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ResearchPresetRevision(Base):
    __tablename__ = "research_preset_revisions"
    __table_args__ = (
        UniqueConstraint("user_id", "name_key", "version", name="uq_research_preset_version"),
        CheckConstraint("version >= 1", name="ck_research_preset_version"),
        Index("ix_research_preset_owner_id", "user_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(80))
    name_key: Mapped[str] = mapped_column(String(240))
    version: Mapped[int]
    source_run_id: Mapped[int] = mapped_column(ForeignKey("processing_runs.id"))
    kind: Mapped[str] = mapped_column(String(30))
    input_sha256: Mapped[str] = mapped_column(String(64))
    output_sha256: Mapped[str] = mapped_column(String(64))
    receipt_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))


class ResearchReplayRequest(Base):
    __tablename__ = "research_replay_requests"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    request_key: Mapped[str] = mapped_column(String(36), primary_key=True)
    preset_id: Mapped[int] = mapped_column(ForeignKey("research_preset_revisions.id", ondelete="CASCADE"))
    run_id: Mapped[int] = mapped_column(ForeignKey("processing_runs.id"), unique=True)
