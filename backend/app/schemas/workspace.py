"""Strict commands. Source facts, timestamps and ownership are always server-supplied."""
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StrictBool, model_validator


SourceKey = Annotated[str, Field(pattern=r"^(fact|document|private)\.[1-9][0-9]{0,9}$")]
Text = Annotated[str, Field(min_length=1, max_length=1800)]
Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class ResearchContext(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    on: date
    version: PositiveInt | None = None
    portfolio_id: PositiveInt | None = None


class NoteDraft(ResearchContext):
    source: SourceKey
    contrary: SourceKey | None = None
    choice: Literal["keep", "revise"]
    assumption: Text
    judgment: Text
    implication: Text
    next_test: Text

    @model_validator(mode="after")
    def distinct_sources(self):
        if self.source == self.contrary:
            raise ValueError("Select a different contrary source.")
        return self


class ConfirmNote(NoteDraft):
    request_id: UUID
    fingerprint: Digest


class StudyResult(ResearchContext):
    request_id: UUID
    consent: StrictBool
    inputs: Digest
    mode: Literal["personal", "assisted", "replay"]
    task: Literal["onboarding", "quiet_day", "earnings", "correction", "broken_source", "close", "return"]
    outcome: Literal["completed", "blocked", "abandoned"]
    elapsed_ms: int = Field(strict=True, ge=1, le=86400000)
    first_issue_ms: int | None = Field(default=None, strict=True, ge=1, le=86400000)
    interruptions: int = Field(default=0, strict=True, ge=0, le=10000)
    repeated_decisions: int = Field(default=0, strict=True, ge=0, le=10000)
    misses: int = Field(strict=True, ge=0, le=10000)
    defect: Literal["none", "source_unavailable", "unclear", "lost_work", "silent_decision", "inaccessible", "other"]

    @model_validator(mode="after")
    def explicit_consent(self):
        if self.first_issue_ms is not None and self.first_issue_ms > self.elapsed_ms:
            raise ValueError("The first material issue must occur within this task.")
        if not self.consent or (self.outcome == "blocked" and self.defect == "none"):
            raise ValueError("Confirm consent and record any blocker.")
        return self
