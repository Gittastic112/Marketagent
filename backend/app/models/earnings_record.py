"""Owner-scoped earnings evidence, claim versions and reading history."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EarningsRecord(Base):
    __tablename__ = "earnings_records"
    __table_args__ = (UniqueConstraint("user_id", "company_id", "kind", "identity", name="uq_earnings_identity"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    identity: Mapped[str] = mapped_column(String(64))
    details: Mapped[dict] = mapped_column(JSON)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("processing_runs.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
