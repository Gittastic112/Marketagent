from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FinancialPeriodRevision(Base):
    __tablename__ = "reviewed_financial_period_revisions"
    __table_args__ = (
        UniqueConstraint("company_id", "scope_hash", "review_scope", "accession", name="uq_reviewed_period_filing"),
        UniqueConstraint("company_id", "scope_hash", "review_scope", "revision_number", name="uq_reviewed_period_sequence"),
        Index("ix_reviewed_period_company_cursor", "company_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"))
    candidate_id: Mapped[int] = mapped_column(ForeignKey("financial_extraction_candidates.id"), unique=True)
    raw_document_id: Mapped[int] = mapped_column(ForeignKey("raw_documents.id"))
    filing_document_id: Mapped[int] = mapped_column(ForeignKey("raw_documents.id"))
    companyfacts_document_id: Mapped[int] = mapped_column(ForeignKey("raw_documents.id"))
    reviewed_by: Mapped[str] = mapped_column(String(255))
    review_scope: Mapped[str] = mapped_column(String(265))
    scope_hash: Mapped[str] = mapped_column(String(64))
    revision_number: Mapped[int] = mapped_column(Integer)
    claim_type: Mapped[str] = mapped_column(String(30))
    metric_code: Mapped[str] = mapped_column(String(80))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(100))
    cik: Mapped[str] = mapped_column(String(10))
    period_type: Mapped[str] = mapped_column(String(20))
    fiscal_year: Mapped[int] = mapped_column(Integer)
    fiscal_quarter: Mapped[int | None] = mapped_column(Integer)
    start: Mapped[date | None] = mapped_column(Date)
    end: Mapped[date] = mapped_column(Date)
    duration_days: Mapped[int | None] = mapped_column(Integer)
    accounting_basis: Mapped[str] = mapped_column(String(50))
    consolidation_scope: Mapped[str] = mapped_column(String(64))
    currency: Mapped[str | None] = mapped_column(String(3))
    accession: Mapped[str] = mapped_column(String(24))
    form: Mapped[str] = mapped_column(String(20))
    published_on: Mapped[date] = mapped_column(Date)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source_url: Mapped[str] = mapped_column(String(500))
    source_locator: Mapped[dict] = mapped_column(JSON)
