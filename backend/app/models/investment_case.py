"""A case is an ordered stream. The first revision is the original idea."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CaseRevision(Base):
    __tablename__ = "case_revisions"
    __table_args__ = (
        UniqueConstraint("user_id", "request_id", name="uq_case_request"),
        UniqueConstraint("user_id", "case_id", "revision", name="uq_case_revision"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    case_id: Mapped[str] = mapped_column(String(36))
    revision: Mapped[int]
    request_id: Mapped[str] = mapped_column(String(36))
    request_hash: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(20))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
