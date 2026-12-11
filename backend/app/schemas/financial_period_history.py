from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class FinancialPeriodHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    candidate_id: int
    raw_document_id: int
    filing_document_id: int
    companyfacts_document_id: int
    cik: str
    metric_code: str
    value: float
    unit: str
    period_type: Literal["quarterly", "ytd", "transition", "instant"]
    fiscal_year: int
    fiscal_quarter: int | None
    start: date | None
    end: date
    duration_days: int | None
    accounting_basis: str
    consolidation_scope: str
    currency: str | None
    accession: str
    form: str
    published_on: date
    recorded_at: datetime
    revision_number: int
    claim_type: Literal["Fact", "Mock Data", "User Assumption"]
    source_url: str
    source_locator: dict


class FinancialPeriodHistoryPage(BaseModel):
    items: list[FinancialPeriodHistoryRead]
    next_before_id: int | None
