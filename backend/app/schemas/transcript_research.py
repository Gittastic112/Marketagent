from datetime import UTC, date, datetime
from typing import Literal
from pydantic import AwareDatetime, Field, model_validator
from app.schemas.source_adapters import SourceAdapterModel

Classification = Literal[
    "historical",
    "management_guidance",
    "aspiration",
    "explicit_non_guidance",
    "analyst_question",
    "unclassified",
]


class TranscriptPoll(SourceAdapterModel):
    as_of: date
    overlap_days: int = Field(default=30, ge=1, le=3660)
    published_before: AwareDatetime | None = None
    replay: bool = False

    @model_validator(mode="after")
    def dates_match(self):
        if self.as_of > datetime.now(UTC).date() or (
            self.published_before
            and (self.published_before.astimezone(UTC).date() != self.as_of or self.published_before > datetime.now(UTC))
        ):
            raise ValueError("The cutoff must be on the selected UTC date and cannot be in the future")
        return self


class TranscriptReviewInput(SourceAdapterModel):
    document_id: int = Field(gt=0)
    anchor: str = Field(pattern=r"^[a-f0-9]{32}$")
    classification: Classification
    note: str = Field(default="", max_length=1000)
    expected_version: int = Field(default=0, ge=0)


class TranscriptReviewRead(TranscriptReviewInput):
    id: int
    version: int
    reviewed_at: datetime
    numeric_assumption_allowed: Literal[False] = False


class TranscriptScheduleInput(SourceAdapterModel):
    enabled: bool
    overlap_days: int = Field(default=7, ge=1, le=30)


class TranscriptScheduleRead(TranscriptScheduleInput):
    next_run_at: datetime | None = None
    last_run_id: int | None = None


class TranscriptSegmentRead(SourceAdapterModel):
    anchor: str
    speaker: str
    speaker_role: str
    section: str
    text: str
    start: int
    end: int
    change: Literal["original", "unchanged", "corrected", "added"]
    classification: Classification
    topic: str
    numeric_assumption_allowed: Literal[False] = False


class TranscriptEditionRead(SourceAdapterModel):
    document_id: int
    accession: str
    source_url: str
    source_sha256: str
    published_at: datetime
    observed_at: datetime
    version: int
    previous_document_id: int | None = None
    offset_basis: str = (
        "Character offsets in whitespace-normalized exhibit prose blocks, joined by one newline."
    )
    removed_anchors: list[str] = Field(default_factory=list)
    segments: list[TranscriptSegmentRead]


class TranscriptCallRead(SourceAdapterModel):
    call_id: str
    call_date: date
    title: str
    editions: list[TranscriptEditionRead]


class TranscriptComparisonRead(SourceAdapterModel):
    topic: str
    earlier_call_id: str
    later_call_id: str
    earlier_document_id: int
    later_document_id: int
    earlier_anchor: str
    later_anchor: str
    basis: str


class TranscriptResearchRead(SourceAdapterModel):
    available: bool
    coverage: str
    calls: list[TranscriptCallRead]
    reviews: list[TranscriptReviewRead]
    comparison: list[TranscriptComparisonRead]
    schedule: TranscriptScheduleRead
