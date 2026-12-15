from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, model_validator


PassageKind = Literal["document", "brief_source"]


class PassageFilters(BaseModel):
    company_id: int | None = Field(default=None, gt=0)
    source_kind: PassageKind | None = None
    record_id: int | None = Field(default=None, gt=0)
    source_version: str | None = Field(default=None, min_length=1, max_length=128)
    date_from: date | None = None
    date_to: date | None = None
    known_at: AwareDatetime | None = None
    published_before: AwareDatetime | None = None
    page: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def ordered_range(self):
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("The first source date must precede or equal the last.")
        return self


class PassageHit(BaseModel):
    passage_id: str
    source_kind: PassageKind
    record_id: int
    company_id: int | None
    title: str
    source_version: str
    source_date: date | None
    published_at: datetime | None
    source_url: str | None
    observed_at: datetime
    scope: Literal["shared", "private"]
    rank: float | None = None
    quote: str
    start_char: int
    end_char: int
    page: int | None
    text_sha256: str
    text_basis: Literal["stored_text", "html_visible_text_v1"]
    source_text_sha256: str
    original_start_char: int
    original_end_char: int
    original_span_sha256: str
    href: str
    source_href: str


class PassageSearchRead(BaseModel):
    ranking_method: str
    results: list[PassageHit]


class PassageSearchQuery(PassageFilters):
    related: bool = False
    q: str = Field(min_length=2, max_length=200)
    limit: int = Field(default=20, ge=1, le=100)
