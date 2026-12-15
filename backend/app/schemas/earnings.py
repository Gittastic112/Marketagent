"""Commands are local except for the explicitly requested SEC check."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EarningsRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: Literal["revenue", "cost", "gross_profit", "net_income"]
    threshold: int = Field(ge=-10**15, le=10**15)
    direction: Literal["at_least", "at_most"]
    window: Literal[1, 2] = 2
    requirement: Literal["formal", "release_or_formal"] = "formal"
    expires: date


class EarningsAction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["automation", "retained", "check", "calendar", "revise", "retain", "retire", "draft", "read"]
    mode: Literal["off", "draft", "check", "check_and_draft"] | None = None
    version: int = Field(default=0, ge=0)
    reason: str | None = Field(default=None, min_length=1, max_length=300)
    expected: date | None = None
    rule: EarningsRule | None = None
    fingerprint: str | None = Field(default=None, pattern="^[0-9a-f]{64}$")
