"""Typed evidence and reviewed first-model commands."""
from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from app.schemas.dated_inputs import DatedInputSource

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator


class StrictCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


FinancialInputField = Literal["starting_revenue", "net_income", "cash", "debt", "minority_interests",
    "preferred_stock", "employee_options_value", "change_in_nwc", "depreciation", "capex", "diluted_shares",
    "cross_holdings", "operating_leases"]


def _scenario_date(value):
    if type(value) is date:
        return value
    if isinstance(value, str) and len(value) == 10 and value[4] == value[7] == "-":
        return date.fromisoformat(value)
    raise ValueError("Use a calendar date in YYYY-MM-DD format")


ScenarioDate = Annotated[date, BeforeValidator(_scenario_date)]


class DraftSourceRef(StrictCommand):
    kind: Literal["source_fact_revision"]
    id: int = Field(gt=0)
    target_field: FinancialInputField


class FinancialScenarioInput(StrictCommand):
    target_field: FinancialInputField
    period_end: ScenarioDate
    value: float = Field(strict=True, allow_inf_nan=False)
    unit: str = Field(pattern=r"^(?:[A-Z]{3}|shares)$")
    basis: str = Field(min_length=1, max_length=2000)
    provenance: str = Field(min_length=1, max_length=2000)
    evidence_date: ScenarioDate


class FinancialScenarioComparison(StrictCommand):
    valuation_date: ScenarioDate
    scenario_as_of: ScenarioDate | None = None
    inputs: list[FinancialScenarioInput] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def validate_scope(self):
        if self.scenario_as_of is not None and self.scenario_as_of < self.valuation_date:
            raise ValueError("The scenario cutoff must be on or after the historical cutoff")
        keys = {(item.target_field, item.period_end) for item in self.inputs}
        if len(keys) != len(self.inputs):
            raise ValueError("Specify one assumption per input and period")
        if any(item.period_end > self.valuation_date for item in self.inputs):
            raise ValueError("Each historical period must end on or before the valuation date")
        return self


class HistoricalInputComparison(BaseModel):
    status: Literal["available", "withheld"]
    value: float | None = None
    unit: str | None = None
    claim_type: Literal["Fact", "Calculation"] | None = None
    source_href: str | None = None
    revision_id: int | None = None
    candidate_id: int | None = None
    document_id: int | None = None
    document_hash: str | None = None
    basis: str | None = None
    publication_date: date | None = None
    reason: str | None = None


class ConditionalInputComparison(BaseModel):
    status: Literal["conditional", "withheld"]
    value: float | None = None
    unit: str | None = None
    claim_type: Literal["User Assumption"] = "User Assumption"
    basis: str
    provenance: str
    evidence_date: date
    uses_later_evidence: bool
    reason: str | None = None


class FinancialInputComparisonRow(BaseModel):
    target_field: FinancialInputField
    period_end: date
    historical: HistoricalInputComparison
    scenario: ConditionalInputComparison


class FinancialScenarioComparisonRead(BaseModel):
    company_id: int
    valuation_date: date
    scenario_as_of: date
    rows: list[FinancialInputComparisonRow]
    limitations: list[str]


class DraftSourceProposal(StrictCommand):
    expected_updated_at: datetime
    valuation_date: date
    knowledge: Literal["available_by_date"] = "available_by_date"
    selections: list[DraftSourceRef] = Field(max_length=12)

    @model_validator(mode="after")
    def one_revision_per_input(self):
        fields = [item.target_field for item in self.selections]
        if len(set(fields)) != len(fields):
            raise ValueError("Choose one source revision per model input")
        return self


class LeaseSchedule(StrictCommand):
    payments: list[Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]] = Field(min_length=1, max_length=60)
    discount_rate: float = Field(strict=True, ge=0, allow_inf_nan=False)
    currency: str = Field(pattern="^[A-Z]{3}$")
    excluded_from_debt: bool = Field(strict=True)
    adjusted_operations: bool = Field(strict=True)
    rationale: str = Field(min_length=10, max_length=1500)


class LeaseBridge(BaseModel):
    claim_type: Literal["User Assumption"]
    schedule: LeaseSchedule
    present_value: float
    discounted_payments: list[float]
    prior_deduction: float | None
    equity_change: float | None
    basis: str


class FirstModelPreview(StrictCommand):
    lease_schedule: LeaseSchedule | None = None
    lease_basis_confirmed: bool = Field(default=False, strict=True)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    model_type: Literal["fcff_dcf", "financial_services", "distressed"] = "fcff_dcf"
    expected_updated_at: datetime
    valuation_date: date
    knowledge: Literal["available_by_date"] = "available_by_date"
    financial_scenario: FinancialScenarioComparison | None = None

    @model_validator(mode="after")
    def validate_scenario_basis(self):
        if self.financial_scenario:
            if self.financial_scenario.valuation_date != self.valuation_date:
                raise ValueError("The historical cutoff must match the model valuation date")
            fields = [item.target_field for item in self.financial_scenario.inputs]
            if len(set(fields)) != len(fields):
                raise ValueError("Choose one scenario period per model input")
        return self


class FirstModelConfirm(FirstModelPreview):
    submission_id: UUID
    preview_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=1, max_length=2000)


class BoundFinancialSource(BaseModel):
    model_config = ConfigDict(extra="allow")
    ref: DraftSourceRef
    status: Literal["eligible", "held"]
    reason: str | None = None
    conversion: str | None = None
    source: DatedInputSource | None = None


class FirstModelPreviewRead(BaseModel):
    lease_bridge: LeaseBridge | None = None
    draft_id: int
    valuation_date: date
    preview_hash: str
    ready: bool
    blockers: list[str]
    assumptions: dict[str, Any]
    sources: list[BoundFinancialSource]
    financial_scenario: FinancialScenarioComparisonRead | None = None
    diagnostics: list[dict[str, Any]]
    proposed_output: dict[str, float | None] | None
    currency: str | None


class FirstModelSaved(BaseModel):
    model_id: int
    assumption_set_id: int
    replayed: bool
