"""Only selection and assumptions enter over HTTP. The server constructs the immutable source snapshot."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, FiniteFloat, model_serializer, model_validator
from app.schemas.portfolio_research import PortfolioResearchInputs
from app.schemas.research_lab import AssetKey, ResearchContract, Weight
from app.schemas.research_presets import Sha256

VERSION = "owned-portfolio-history/v1"
Operation = Literal["allocation", "simulation", "report"]


class PortfolioAssetBounds(ResearchContract):
    min_weight: Weight = 0
    max_weight: Weight = 1


class PortfolioHistoryChoices(ResearchContract):
    operation: Operation
    start_date: date
    end_date: date
    known_at: AwareDatetime
    weight_basis: Literal["equal_weight", "opening_weights"] | None = None
    allow_retrospective_opening: bool = False
    asset_bounds: dict[AssetKey, PortfolioAssetBounds] = Field(default_factory=dict, max_length=40)
    decision_date: date | None = None
    strategy: Literal["buy_and_hold", "constant_weight"] | None = None
    rebalance: Literal["monthly", "quarterly", "yearly", "each_period"] | None = None
    transaction_cost_bps: Annotated[FiniteFloat, Field(ge=0, le=1000)] | None = None

    @model_validator(mode="after")
    def coherent_choices(self):
        if self.start_date >= self.end_date:
            raise ValueError("Choose an end date later than the start.")
        if self.operation == "report" and (self.weight_basis is not None or self.decision_date is not None):
            raise ValueError("An account report uses recorded holdings and activity.")
        if self.allow_retrospective_opening and self.weight_basis != "opening_weights":
            raise ValueError("A retrospective opening assumption applies only to opening weights.")
        if self.asset_bounds and self.operation != "allocation":
            raise ValueError("Per-asset allocation bounds apply only to an opening allocation.")
        if self.operation != "report" and self.decision_date != self.start_date:
            raise ValueError("The historical weighting assumption must be dated at the opening interval.")
        if self.operation != "simulation" and any(
            x is not None for x in (self.strategy, self.rebalance, self.transaction_cost_bps)
        ):
            raise ValueError("Trading costs and rebalancing options apply only to a simulation.")
        if self.rebalance and self.strategy != "constant_weight":
            raise ValueError("Choose constant weights to specify a rebalancing frequency.")
        return self


class PortfolioHistoryRunRequest(PortfolioHistoryChoices):
    expected_dataset_sha256: Sha256
    request_key: UUID

    @model_validator(mode="after")
    def observed_cutoff(self):
        if self.known_at > datetime.now(UTC):
            raise ValueError("The local observation cutoff cannot be in the future.")
        return self


class RecordedPortfolioNav(ResearchContract):
    snapshot_id: int = Field(gt=0)
    day: date
    captured_at: AwareDatetime
    nav_base: Decimal


class FrozenPortfolioHistory(ResearchContract):
    portfolio_history_version: Literal["owned-portfolio-history/v1"] = VERSION
    selection: PortfolioHistoryChoices
    snapshot: PortfolioResearchInputs
    recorded_nav: list[RecordedPortfolioNav] | None = None

    @model_serializer(mode="wrap")
    def preserve_earlier_receipts(self, handler):
        data = handler(self)
        if self.recorded_nav is None:
            data.pop("recorded_nav", None)
        return data

    @model_validator(mode="after")
    def pinned_scope(self):
        s, p = self.selection, self.snapshot
        if (s.start_date, s.end_date, s.known_at) != (p.start_date, p.end_date, p.known_at):
            raise ValueError("Saved source and selection cutoffs must match.")
        if p.compute_input_sha256() != p.input_sha256:
            raise ValueError("The pinned portfolio source hash does not match the saved history.")
        return self
