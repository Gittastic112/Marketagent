"""Contracts for descriptive market measures. No mapping to the weighted score."""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Count = Annotated[int, Field(strict=True, ge=0, le=9007199254740991)]
Quote = Annotated[float, Field(strict=True, gt=0, le=1e14, allow_inf_nan=False)]


class ActivityInputs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    as_of: date
    source: str = Field(min_length=2, max_length=200)
    puts: Count | None = None
    calls: Count | None = None
    shares: Count | None = None
    prior_shares: Count | None = None
    bid: Quote | None = None
    ask: Quote | None = None
    advances: Count | None = None
    declines: Count | None = None
    unchanged: Count | None = None

    @model_validator(mode="after")
    def complete_pairs(self):
        groups = ((self.calls, self.puts), (self.shares, self.prior_shares), (self.bid, self.ask),
                  (self.advances, self.declines, self.unchanged))
        if self.as_of > date.today() or all(group[0] is None for group in groups):
            raise ValueError("Enter a non-future date and at least one complete group.")
        for group in groups:
            if any(item is not None for item in group) and None in group:
                raise ValueError("Complete every field in each selected group.")
        if self.calls == 0 or self.prior_shares == 0 or (self.bid and self.bid > self.ask):
            raise ValueError("Calls and prior volume must be positive. Ask cannot be below bid.")
        if self.advances is not None and self.advances + self.declines + self.unchanged == 0:
            raise ValueError("Breadth requires at least one security.")
        return self


class ActivityPreview(ActivityInputs):
    claim_type: Literal["Calculation"] = "Calculation"
    put_call_ratio: float | None
    relative_volume: float | None
    spread_bps: float | None
    net_breadth_pct: float | None


class ActivityEvidence(BaseModel):
    company_id: int
    ticker: str
    price_ids: tuple[int, int]
    provider: str
    basis: str
    prices: tuple[float, float]
    observed_at: datetime
    volume: int | None
    volume_timestamp: datetime | None


class ActivityGroup(BaseModel):
    market: str
    currency: str
    eligible: int
    covered: int
    volume_covered: int
    dates: list[date]
    advances: int
    declines: int
    unchanged: int
    share_volume: int | None
    turnover_proxy: float | None
    stale: bool
    evidence: list[ActivityEvidence]


class MarketActivity(BaseModel):
    as_of: date
    claim_type: Literal["Calculation"] = "Calculation"
    groups: list[ActivityGroup]
