from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


ReviewQueueState = Literal["needs_review", "waiting_for_source", "in_progress", "new_source"]


ReviewDomain = Literal["financial", "alert", "draft", "thesis", "source_failure", "source"]


class ReviewQueueItem(BaseModel):
    identity: str
    domain: str
    record_id: int
    company_id: int | None
    ticker: str | None
    title: str
    reason: str
    state: ReviewQueueState
    relevant_at: datetime
    href: str
    action: str
    permission_scope: Literal["owned", "shared_source"]
    severity_basis: str


ReviewView = Literal["decisions", "records"]


class ReviewGroup(BaseModel):
    group_id: str
    kind: str
    count: int
    members: list[ReviewQueueItem]
    severity: Literal["critical", "review", "routine"]
    reasons: list[str]
    related_versions: list[int]
    deferred_until: datetime | None
    deferred_reason: str | None
    source_status: str


class ReviewPosition(BaseModel):
    group_id: str
    page: int
    state: ReviewQueueState | None
    portfolio_id: int | None
    domain: ReviewDomain | None
    view: ReviewView


class ActivityRequest(BaseModel):
    group_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    expected_version: int = Field(ge=0)
    action: Literal["position", "defer", "resume"]
    hours: int | None = Field(default=None, ge=1, le=168)
    reason: str | None = Field(default=None, max_length=240)
    cursor: str = Field(pattern=r"^\d{16}-[a-f0-9]{32}$")
    view: ReviewView
    state: ReviewQueueState | None = None
    domain: ReviewDomain | None = None
    portfolio_id: int | None = Field(default=None, gt=0)
    company_id: int | None = Field(default=None, gt=0)
    page: int = Field(default=1, ge=1, le=1000000)
    limit: int = Field(default=50, ge=1, le=100)

    @model_validator(mode="after")
    def check_deferral(self):
        if self.action == "defer":
            if self.hours is None or not (self.reason or "").strip():
                raise ValueError("Deferral needs a reason and expiry.")
        elif self.hours is not None or self.reason is not None:
            raise ValueError("Only deferrals have a reason and expiry.")
        return self


class MatchBatch(BaseModel):
    company_id: int
    ticker: str | None
    count: int
    components: int
    candidate_ids: list[int] = Field(min_length=1, max_length=250)
    preview_token: str
    page: int
    group_id: str


class ReviewQueueRead(BaseModel):
    captured_at: datetime
    portfolio_id: int | None
    items: list[ReviewQueueItem]
    counts: dict[str, int]
    total: int
    returned: int
    limit: int
    truncated: bool
    page: int
    has_next: bool
    domain: ReviewDomain | None
    domain_counts: dict[str, int]
    basis: str
    limitations: list[str]
    view: ReviewView | None = None
    group_total: int | None = None
    match_batches: list[MatchBatch] = Field(default_factory=list)
    groups: list[ReviewGroup] = Field(default_factory=list)
    policy_version: str | None = None
    critical_count: int = 0
    critical_pages: list[int] = Field(default_factory=list)
    conflict_count: int = 0
    cursor: str | None = None
    source_status: str | None = None
    skipped_run_ids: list[int] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    activity_version: int = 0
    position: ReviewPosition | None = None
