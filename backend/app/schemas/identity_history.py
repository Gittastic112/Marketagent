"""Dated identity assertions from reviewed public records."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


IdentityIdentifier = Literal["ticker", "issuer_id", "security_id", "listing_id"]
Resolution = Literal["resolved", "ambiguous", "delisted", "unresolved"]
Text = Annotated[str, Field(min_length=1)]


class IdentityHistoryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    fact_id: Text
    observed_on: date
    valid_from: date
    valid_until: date | None = Field(default=None, description="Exclusive end of this assertion")
    announced_effective: bool = Field(default=False, description="The source explicitly announced the future start date")
    issuer_id: Text
    issuer_name: Text
    security_id: Text
    share_class: Text
    listing_id: Text
    mic: str | None = Field(pattern=r"^[A-Z0-9]{4}$")
    ticker: Text
    status: Literal["listed", "quoted", "delisted"]
    source_url: str = Field(pattern=r"^https://[^/\s]+/")
    source_title: Text
    basis: Text

    @model_validator(mode="after")
    def check_interval(self):
        if self.valid_until is not None and self.valid_until <= self.valid_from:
            raise ValueError("The end of an assertion must follow its start")
        if self.announced_effective and self.observed_on >= self.valid_from:
            raise ValueError("An advance notice must be public before its effective date")
        return self


class IdentityHistoryResult(BaseModel):
    version: str
    reviewed_on: date
    coverage_note: str
    identifier: str
    identifier_type: IdentityIdentifier
    mic: str | None
    effective_on: date
    known_on: date
    date_basis: Literal["historical", "prospective"]
    resolution: Resolution
    candidates: list[IdentityHistoryRecord]
    inactive_candidates: list[IdentityHistoryRecord]
    previous_versions: list[IdentityHistoryRecord]
