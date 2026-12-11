from datetime import datetime
from typing import Annotated
from unicodedata import normalize
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class ResearchPresetSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    run_id: int = Field(ge=1)
    input_sha256: Sha256
    expected_version: int = Field(default=0, ge=0, le=2_147_483_646)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        if isinstance(value, str):
            return " ".join(normalize("NFKC", value).split())
        return value


class ResearchPresetReplayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input_sha256: Sha256
    request_key: UUID | None = None


class ResearchPresetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    version: int
    source_run_id: int
    kind: str
    input_sha256: str
    output_sha256: str
    created_at: datetime


class ResearchVersionChange(BaseModel):
    component: str
    before: str | None
    after: str | None


class ResearchReplayEvidence(BaseModel):
    preset_id: int
    preset_name: str
    preset_version: int
    source_run_id: int
    source_output_sha256: str
    output_matches: bool
    changes: list[ResearchVersionChange]
