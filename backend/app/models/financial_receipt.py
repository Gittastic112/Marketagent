"""One owner's decision about one identified extraction and source capture."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FinancialReceipt(Base):
    __tablename__ = "financial_receipts"
    __table_args__ = (UniqueConstraint("user_id", "candidate_id", "sequence", name="uq_financial_receipt_owner"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(255), ForeignKey("users.id"))
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("financial_extraction_candidates.id"), index=True)
    sequence: Mapped[int]
    supersedes_id: Mapped[int | None] = mapped_column(ForeignKey("financial_receipts.id"))
    policy: Mapped[str] = mapped_column(String(64))
    fingerprint: Mapped[str] = mapped_column(String(64))
    decision: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str] = mapped_column(String(500))
    snapshot: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
