from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.workspace import Digest, SourceKey, Text

Id = Annotated[int, Field(strict=True, ge=1, le=2147483647)]


class CaseInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class LinkListing(CaseInput):
    kind: Literal["listing"]
    company_id: Id
    portfolio_id: Id | None = None
    list_id: Id | None = None


class Capture(CaseInput):
    request_id: UUID
    observation: Text
    origin: Text
    observed_on: date
    question: Text
    company_id: Id | None = None
    portfolio_id: Id | None = None
    list_id: Id | None = None


class Decision(CaseInput):
    kind: Literal["decision"]
    choice: Literal["pass", "watch", "investigate", "supported"]
    reason: Text
    reversal: Text | None = None
    due: date | None = None
    next_test: Text | None = None
    support: SourceKey | None = None
    contrary: SourceKey | None = None
    gaps: Text | None = None
    alternative: Text | None = None
    version: Id | None = None

    @model_validator(mode="after")
    def check_test(self):
        if self.choice != "pass" and not (self.due and self.next_test):
            raise ValueError("Add a test and a review date.")
        if self.support and self.support == self.contrary:
            raise ValueError("Select distinct evidence.")
        return self


class Claim(CaseInput):
    kind: Literal["claim"]
    supersedes: Id | None = None
    business: Text
    segment: Text | None = None
    peers: Text
    thesis: Text
    alternative: Text
    implied: Text | None = None
    driver: Literal["revenue","cost","reinvestment","competition","tax","dilution"]
    metric: Text
    unit: Text
    period: Text
    target: float
    low: float | None = None
    high: float | None = None
    expires: date
    counter: Text
    baseline: SourceKey
    comparison: SourceKey | None = None
    support: SourceKey | None = None
    contrary: SourceKey | None = None
    inconclusive: SourceKey | None = None

    @model_validator(mode="after")
    def validate_claim(self):
        sides=[s for s in (self.support,self.contrary,self.inconclusive) if s]
        if len(set(sides)) != len(sides) or (self.low is None)!=(self.high is None) or (
                self.low is not None and not self.low <= self.target <= self.high):
            raise ValueError("Use distinct evidence and an interval containing the prediction.")
        return self


class DriverPath(CaseInput):
    growth_shift: float | None = Field(None,gt=-1,le=5)
    target_operating_margin: float | None = Field(None,ge=-1,le=1)
    tax_rate: float | None = Field(None,ge=0,le=1)
    sales_to_capital_ratio: float | None = Field(None,gt=0)
    diluted_shares: float | None = Field(None,gt=0)
    wacc_start: float | None = Field(None,gt=0,le=1)
    wacc_terminal: float | None = Field(None,gt=0,le=1)
    terminal_growth_rate: float | None = Field(None,gt=-1,le=1)
    cash: float | None = Field(None,ge=0)
    debt: float | None = Field(None,ge=0)


class Forecast(CaseInput):
    kind: Literal["forecast"]
    version: Id
    claim: Id | None = None
    price_id: Id | None = None
    reason: Text
    failure: Text
    central: DriverPath
    stress: DriverPath
    favorable: DriverPath

    @model_validator(mode="after")
    def alternatives(self):
        if (not self.stress.model_dump(exclude_none=True) or not self.favorable.model_dump(exclude_none=True)
                or self.stress==self.favorable):
            raise ValueError("Specify distinct stress and favorable assumptions.")
        return self


class Policy(CaseInput):
    kind: Literal["policy"]
    name: Text
    effective: date
    horizon: Id | None = Field(None,le=36500)
    benchmark: Text | None = None
    minimum_cash: float | None = Field(None,ge=0,le=1e15)
    max_weight: float | None = Field(None,gt=0,le=100)


class Allocation(CaseInput):
    kind: Literal["allocation"]
    amount: float = Field(ge=0,le=1e15)
    days: Id = Field(le=36500)
    currency: str = Field(pattern="^[A-Z]{3}$")
    fee: float = Field(ge=0,le=1e12)
    appreciation: float = Field(ge=-100,le=10000)
    income: float = Field(ge=0,le=10000)
    cash_rate: float = Field(ge=-100,le=10000)
    replace: Id | None = None
    foregone_total: float | None = Field(None,ge=-100,le=10000)
    shock: Text | None = None
    loss: float | None = Field(None,ge=0,le=100)
    exposure: dict[str, Annotated[float,Field(ge=0,le=100)]] = Field(default_factory=dict,max_length=500)

    @model_validator(mode="after")
    def check_basis(self):
        if ((self.replace is None) != (self.foregone_total is None) or
                bool(self.shock) != (self.loss is not None) or (self.exposure and not self.shock)
                or (self.amount==0 and self.fee)):
            raise ValueError("Match funding and shock inputs. Zero size has no costs.")
        return self


class Watch(CaseInput):
    kind: Literal["watch"]
    claim: Id
    end: date
    direction: Literal["at_least","at_most"]
    threshold: float
    scope: Literal["held","research"]


class Resolve(CaseInput):
    kind: Literal["resolve"]
    watch: Id
    resolution: Literal["retain","revise","retire","revoke"]
    rationale: Text
    threshold: float | None = None

    @model_validator(mode="after")
    def revision_only(self):
        if (self.resolution=="revise")!=(self.threshold is not None):
            raise ValueError("A revision needs a new threshold.")
        return self


Amount = Annotated[float,Field(ge=-1e15,le=1e15)]


class Outcome(CaseInput):
    currency: str = Field(pattern="^[A-Z]{3}$")
    source: Text
    opening: float = Field(gt=0,le=1e15)
    ending: float = Field(ge=0,le=1e15)
    flows: Amount
    distributions: float = Field(ge=0,le=1e15)
    costs: float | None = Field(None,ge=0,le=1e15)
    repricing: Amount | None = None
    operating: Amount | None = None
    benchmark: Text | None = None
    benchmark_return: float | None = Field(None,ge=-100,le=1e6)

    @model_validator(mode="after")
    def benchmark_basis(self):
        if self.benchmark_return is not None and not self.benchmark:
            raise ValueError("Name the benchmark and record its basis.")
        return self


class Checkpoint(CaseInput):
    kind: Literal["checkpoint"]
    decision: Id
    on: date
    assessment: Literal["supported","weakened","mixed","uncertain"]
    reasoning: Text
    lesson: Text
    outcome: Outcome | None = None


class CaseEdit(CaseInput):
    revision: Id
    action: Annotated[Decision | LinkListing | Claim | Forecast | Policy | Allocation | Watch | Resolve | Checkpoint, Field(discriminator="kind")]


class CaseConfirm(CaseEdit):
    request_id: UUID
    fingerprint: Digest
