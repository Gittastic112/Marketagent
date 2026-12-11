from datetime import datetime
from typing import Annotated
from unicodedata import category, normalize

from pydantic import BaseModel, ConfigDict, Field, field_validator


PositiveId = Annotated[int, Field(strict=True, gt=0)]


class ResearchListInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    company_ids: list[PositiveId] = Field(max_length=500)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value):
        if not isinstance(value, str):
            return value
        value = normalize("NFC", value.strip())
        if any(category(char) in {"Cc", "Cs"} for char in value):
            raise ValueError("Enter a name without control characters.")
        return value

    @field_validator("company_ids")
    @classmethod
    def distinct_companies(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("A company can appear only once in a list.")
        return value


class ResearchListReplace(ResearchListInput):
    expected_version: PositiveId


class ResearchListArchive(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: PositiveId
    archived: bool = Field(strict=True)


class ResearchListMemberRead(BaseModel):
    company_id: int
    name: str
    ticker: str
    market: str
    position: int


class ResearchListRead(BaseModel):
    id: int
    name: str
    version: int
    archived: bool
    members: list[ResearchListMemberRead]
    created_at: datetime
    updated_at: datetime


class ResearchListPage(BaseModel):
    items: list[ResearchListRead]
    total: int
    offset: int
    limit: int
