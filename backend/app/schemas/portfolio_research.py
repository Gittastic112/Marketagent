from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
import json
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.research_lab import ReportObservation, ResearchDataset

KnowledgeBasis = Literal["as_recorded", "retrospective"]


class OpeningResearchAsset(BaseModel):
    key: str
    ticker: str
    company_id: int | None = None
    mic: str | None = None
    currency: str
    quantity: Decimal
    value_base: Decimal | None = None
    weight: float | None = None


class ResearchPriceSource(BaseModel):
    id: int
    company_id: int
    ticker: str
    date: date
    price: Decimal
    currency: str
    provider: str
    provider_symbol: str | None
    price_type: str
    source_url: str | None
    source_timestamp: datetime
    observed_at: datetime
    adjustment_state: str


class ResearchFxSource(BaseModel):
    id: int
    base_currency: str
    quote_currency: str
    date: date
    rate: Decimal
    provider: str
    source_url: str | None
    source_timestamp: datetime
    observed_at: datetime


class PortfolioResearchInterval(BaseModel):
    start_date: date
    end_date: date
    opening_assets: list[OpeningResearchAsset]
    membership_basis: Literal["reconciled_opening_snapshot", "recorded_activity_only"]
    opening_known_at: datetime | None
    knowledge_basis: KnowledgeBasis
    start_nav: Decimal | None
    end_nav: Decimal | None
    opening_cash_base: Decimal | None
    closing_cash_base: Decimal | None
    net_external_flow: Decimal | None
    fees_base: Decimal | None
    dividends_base: Decimal | None
    taxes_base: Decimal | None
    asset_returns: dict[str, float] | None
    portfolio_return: float | None
    nav_basis: Literal["reconciled_snapshots", "unavailable"]
    benchmark_return: float | None
    benchmark_config_id: int | None = None
    source_snapshot_ids: list[int]
    source_transaction_ids: list[int]
    opening_activity_count: int
    closing_activity_count: int
    interval_transaction_ids: list[int]
    source_market_price_ids: list[int]
    source_fx_observation_ids: list[int]
    exclusions: list[str]


class PortfolioResearchWindow(BaseModel):
    start_date: date
    end_date: date
    dataset: ResearchDataset
    opening_weights: dict[str, float]
    opening_known_at: datetime
    knowledge_basis: KnowledgeBasis


class PortfolioResearchInputs(BaseModel):
    portfolio_id: int
    base_currency: str
    start_date: date
    end_date: date
    known_at: datetime
    origin: Literal["sample", "owned"]
    status: Literal["complete", "partial", "unavailable"]
    input_sha256: str = ""
    dataset: ResearchDataset | None = None
    windows: list[PortfolioResearchWindow] = Field(default_factory=list)
    intervals: list[PortfolioResearchInterval] = Field(default_factory=list)
    report_returns: list[ReportObservation] | None = None
    benchmark_returns: list[ReportObservation] | None = None
    source_transaction_ids: list[int] = Field(default_factory=list)
    price_sources: list[ResearchPriceSource] = Field(default_factory=list)
    fx_sources: list[ResearchFxSource] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    def compute_input_sha256(self) -> str:
        snapshot = self.model_dump(mode="json", exclude={"input_sha256"})
        return sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class SessionProposalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    session: date
    cutoff: AwareDatetime
    basis: Literal["price","total_return"]
    fingerprint: str = Field(pattern="^[a-f0-9]{64}$")
    reason: str = Field(min_length=1,max_length=300)
