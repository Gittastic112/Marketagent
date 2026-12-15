from datetime import date, datetime
from typing import Any

from pydantic import BaseModel
from app.schemas.first_valuation import BoundFinancialSource, FinancialScenarioComparisonRead
from app.schemas.valuation_outputs import DiagnosticWarning


class ValuationInputChange(BaseModel):
    field: str
    previous: Any
    proposed: Any


class DriverChange(BaseModel):
    field: str
    revision_id: int
    change: float


class PerShareBridge(BaseModel):
    drivers: list[DriverChange]
    total: float
    interaction: float
    wacc_start: float | None
    wacc_terminal: float | None
    tax_rate: float | None


class ValuationPreviewRead(BaseModel):
    bridge: PerShareBridge | None = None
    model_id: int
    base_assumption_set_id: int | None
    base_assumption_set_updated_at: datetime | None
    valuation_date: date | None
    preview_hash: str
    ready: bool
    missing_fields: list[str]
    changes: list[ValuationInputChange]
    previous_output: dict[str, float | None] | None
    proposed_output: dict[str, float | None] | None
    diagnostics: list[DiagnosticWarning]
    currency: str | None
    limitations: list[str]
    financial_scenario: FinancialScenarioComparisonRead | None = None


class ValuationVersionReceiptRead(BaseModel):
    bridge: PerShareBridge | None = None
    draft_id: int | None = None
    sources: list[BoundFinancialSource] | None = None
    financial_scenario: FinancialScenarioComparisonRead | None = None
    assumption_set_id: int
    previous_assumption_set_id: int | None
    valuation_date: date | None
    reason: str | None
    saved_at: datetime
    preview_hash: str | None


class ImpactInput(BaseModel):
    field: str
    saved: float
    proposed: float
    revision_id: int
    href: str
    end: date
    published: date
    claim_type: str


class FinancialImpactRead(BaseModel):
    model_id: int
    assumption_set_id: int | None
    as_of: date
    currency: str | None
    status: str
    inputs: list[ImpactInput]
    notes: list[str]
    saved: float | None = None
    proposed: float | None = None
    per_share_change: float | None = None


class InputChoice(BaseModel):
    field: str
    saved: float | None
    proposed: float | None
    eligible: bool
    reason: str
    href: str | None
    revision_id: int | None
    end: date | None
    published: date | None
    claim_type: str | None


class BalanceFact(BaseModel):
    concept: str
    context_id: str
    instant: date
    fact_id: str
    amount: int
    unit: str
    entity: str
    decimals: str | None
    scale: int


class FilingProof(BalanceFact):
    document_id: int
    accession: str
    filed: date
    url: str
    sha256: str
    policy: str
    href: str


class DebtBridge(BaseModel):
    policy: str
    included: list[str]
    excluded: list[str]
    missing: list[str]
    amount: int | None
    operating_leases: int | None
    residual: int | None
    reason: str


class TradeBridge(BaseModel):
    policy: str
    included: list[str]
    opening: int | None
    closing: int | None
    change: int | None
    opening_date: date | None
    closing_date: date | None
    cash_effect: int | None
    reason: str


class CoverageRow(BaseModel):
    year: int
    metric: str
    status: str
    action: str
    href: str | None


class BalanceComparison(BaseModel):
    scope: str
    saved: float | None
    amount: int | None
    prior: int | None
    difference: float | None
    movement: int | None
    fact_ids: list[str]
    prior_ids: list[str]
    missing: list[str]


class InputReview(BaseModel):
    comparisons: list[BalanceComparison]
    open_count: int
    model_id: int
    company_id: int
    base_id: int
    updated_at: datetime
    as_of: date
    currency: str
    fields: list[InputChoice]
    proof: FilingProof | None
    facts: list[BalanceFact]
    debt: DebtBridge
    trade: TradeBridge
    checklist: list[CoverageRow]
    truncated: bool
