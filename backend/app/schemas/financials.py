"""Financials API contracts, independent of HTTP and persistence."""

from app.schemas.evidence import (
    DocumentAssetRead,
    SourceFactRevisionRead,
)

from datetime import (
    date,
    datetime,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from typing import (
    Any,
    Literal,
)


class FinancialStatementPeriodCreate(BaseModel):
    company_id: int | None = None
    period_type: str
    year: int
    quarter: int | None = None
    report_date: date
    currency: str = "USD"
    currency_source: str = "manual_entry"
    currency_confidence: str = "medium"


class FinancialStatementPeriodUpdate(BaseModel):
    company_id: int | None = None
    period_type: str | None = None
    year: int | None = None
    quarter: int | None = None
    report_date: date | None = None
    currency: str | None = None
    currency_source: str | None = None
    currency_confidence: str | None = None


class FinancialMetricCreate(BaseModel):
    period_id: int | None = None
    metric_name: str
    value: float
    unit: str | None = None


class FinancialMetricUpdate(BaseModel):
    period_id: int | None = None
    metric_name: str | None = None
    value: float | None = None
    unit: str | None = None


class StoredFinancialMetricRead(FinancialMetricCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class FinancialStatementPeriodRead(FinancialStatementPeriodCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime
    metrics: list[StoredFinancialMetricRead] = Field(default_factory=list)


CandidateReviewStatus = Literal["needs_review", "reviewed", "rejected", "overridden"]


class FinancialReviewSourceLink(BaseModel):
    candidate_id: int
    document_id: int
    href: str
    metric: str | None = None
    value: float | None = None
    unit: str | None = None
    review_status: str | None = None


class FinancialReviewFieldRead(BaseModel):
    metric: str
    label: str
    status: Literal["missing", "ambiguous", "unit_review", "source_review", "recorded_with_source", "promotion_review", "candidate_review"]
    action: str
    recorded_metric_ids: list[int]
    candidate_ids: list[int]
    candidate_count: int
    source_document_ids: list[int]
    source_links: list[FinancialReviewSourceLink]
    recorded_source: FinancialReviewSourceLink | None = None
    component_count: int = 0
    component_sources: list[FinancialReviewSourceLink] = Field(default_factory=list)


class FinancialReviewPeriodRead(BaseModel):
    year: int
    period_id: int | None
    currency: str | None
    report_date: date | None
    notes: list[str]
    fields: list[FinancialReviewFieldRead]
    source_linked_count: int
    checklist_count: int


class FinancialReviewActionRead(BaseModel):
    label: str
    href: str
    reason: str


class FinancialReviewPlanRead(BaseModel):
    version: Literal["financial-review-plan-v1"]
    company_id: int
    ticker: str
    track: Literal["operating", "bank_equity", "equity_cash_flow"]
    generated_at: datetime
    claim_type: Literal["Calculation"]
    source_document_count: int
    latest_year: int | None
    periods: list[FinancialReviewPeriodRead]
    actions: list[FinancialReviewActionRead]
    truncated: bool
    basis: str
    limitations: list[str]


class FinancialCandidateReviewUpdate(BaseModel):
    review_status: CandidateReviewStatus
    expected_updated_at: datetime | None = None


class FinancialCandidateOverride(BaseModel):
    value: float = Field(allow_inf_nan=False)
    unit: str | None = None
    expected_updated_at: datetime | None = None


class FinancialCandidatePeriodReview(BaseModel):
    period_end: date
    source_note: str = Field(min_length=10, max_length=1000)
    expected_updated_at: datetime


class FinancialCandidateVersion(BaseModel):
    id: int = Field(gt=0)
    updated_at: datetime


class FinancialCandidatePromotion(BaseModel):
    expected_candidates: list[FinancialCandidateVersion] | None = Field(default=None, max_length=5000)


class FinancialCandidateIndexRead(BaseModel):
    id: int
    company_id: int
    fiscal_year: int | None
    review_status: str
    updated_at: datetime


class FinancialExtractionCandidateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    raw_document_id: int
    metric_code: str
    reported_label: str
    value: float
    unit: str | None = None
    fiscal_year: int | None = None
    period_type: str
    source_text: str
    source_line_number: int | None = None
    source_page: int | None = None
    source_section: str | None = None
    source_table_name: str | None = None
    source_row_label: str | None = None
    source_column_label: str | None = None
    source_cell_reference: str | None = None
    source_locator_json: dict | None = None
    extraction_warnings: str | None = None
    extraction_method: str
    confidence_label: str
    review_status: str
    created_at: datetime
    updated_at: datetime


class SourceFactPage(BaseModel):
    items: list[SourceFactRevisionRead]
    candidates: list[FinancialExtractionCandidateRead]
    as_of: datetime
    total: int
    next_before_id: int | None
    next_before_end: date | None


class FinancialExtractionResultRead(BaseModel):
    raw_document_id: int
    created_count: int
    skipped_existing_count: int
    candidates: list[FinancialExtractionCandidateRead] = Field(default_factory=list)


class PdfPageExtractionCreate(BaseModel):
    page_ranges: str = Field(min_length=1, max_length=500)


class PdfFinancialExtractionResultRead(FinancialExtractionResultRead):
    asset: DocumentAssetRead
    page_count: int
    scanned_page_count: int
    scanned_pages: list[int] = Field(default_factory=list)
    table_count: int
    warnings: list[str] = Field(default_factory=list)


class NormalizedMetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    metric_code: str
    value: float
    unit: str | None = None
    provenance_notes: str | None = None
    warnings: str | None = None


class NormalizedSnapshotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_id: int
    period_id: int
    created_at: datetime
    updated_at: datetime
    metrics: list[NormalizedMetricRead] = Field(default_factory=list)


class NormalizedBackfillRequest(BaseModel):
    dry_run: bool = True


class NormalizedCoveragePeriodRead(BaseModel):
    period_id: int
    year: int
    quarter: int | None = None
    period_type: str
    source_metric_count: int
    normalized_metric_count: int
    needs_backfill: bool
    trust_ready: bool
    reasons: list[str] = Field(default_factory=list)
    currency: str
    currency_source: str
    currency_confidence: str
    currency_conflict: str | None = None


class NormalizedCoverageRead(BaseModel):
    status: Literal["no_data", "partial", "blocked", "complete"]
    period_count: int
    normalized_period_count: int
    coverage_percent: float
    trust_ready_period_count: int
    needs_backfill_count: int
    conflict_count: int
    low_confidence_currency_count: int
    stale_snapshot_count: int
    missing_snapshot_count: int
    periods: list[NormalizedCoveragePeriodRead] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)


class NormalizedBackfillRead(BaseModel):
    dry_run: bool
    examined_count: int
    eligible_count: int
    normalized_count: int
    eligible_periods: list[NormalizedCoveragePeriodRead] = Field(default_factory=list)
    skipped_conflicts: list[dict[str, Any]] = Field(default_factory=list)
    coverage_before: NormalizedCoverageRead
    coverage_after: NormalizedCoverageRead | None = None


class FinancialReconciliationItemRead(BaseModel):
    metric_code: str
    source_metric_code: str | None = None
    status: Literal["exact", "mismatch", "missing_normalized", "normalized_only"]
    source_value: float | None = None
    normalized_value: float | None = None
    delta: float | None = None
    delta_percent: float | None = None
    source_unit: str | None = None
    normalized_unit: str | None = None
    provenance_notes: str | None = None
    warnings: str | None = None


class FinancialReconciliationPeriodRead(BaseModel):
    period_id: int
    snapshot_id: int | None = None
    year: int
    quarter: int | None = None
    period_type: str
    status: Literal["partial", "blocked", "complete"]
    items: list[FinancialReconciliationItemRead] = Field(default_factory=list)


class FinancialReconciliationRead(BaseModel):
    status: Literal["no_data", "partial", "blocked", "complete"]
    period_count: int
    item_count: int
    exact_count: int
    mismatch_count: int
    missing_normalized_count: int
    normalized_only_count: int
    periods: list[FinancialReconciliationPeriodRead] = Field(default_factory=list)
    recommended_actions: list[str] = Field(default_factory=list)


class FinancialStatementIdentityCheckRead(BaseModel):
    identity_code: str
    label: str
    formula: str
    status: Literal["passed", "failed", "not_available"]
    actual_value: float | None = None
    expected_value: float | None = None
    delta: float | None = None
    tolerance: float | None = None
    unit: str
    unit_issue: str | None = None
    inputs: dict[str, float] = Field(default_factory=dict)
    missing_metrics: list[str] = Field(default_factory=list)
    ambiguous_metrics: list[str] = Field(default_factory=list)
    blocking: bool


class FinancialStatementIdentityPeriodRead(BaseModel):
    period_id: int
    year: int
    quarter: int | None = None
    period_type: str
    report_date: date
    currency: str
    status: Literal["passed", "partial", "failed", "not_available"]
    applicable_check_count: int
    passed_check_count: int
    failed_check_count: int
    unavailable_check_count: int
    checks: list[FinancialStatementIdentityCheckRead] = Field(default_factory=list)


class FinancialStatementIdentityReportRead(BaseModel):
    company_id: int
    period_type: str
    status: Literal["passed", "partial", "failed", "not_available"]
    tolerance_contract: dict[str, Any]
    period_count: int
    applicable_period_count: int
    passed_period_count: int
    partial_period_count: int
    failed_period_count: int
    unavailable_period_count: int
    applicable_check_count: int
    passed_check_count: int
    failed_check_count: int
    unavailable_check_count: int
    periods: list[FinancialStatementIdentityPeriodRead] = Field(default_factory=list)


class ReviewBatchRequest(BaseModel):
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    candidate_ids: list[int] = Field(min_length=1, max_length=250)


class BatchSample(FinancialReviewSourceLink):
    fiscal_year: int | None


class ReviewBatchPreview(ReviewBatchRequest):
    company_id: int
    checked_at: datetime
    expires_at: datetime
    samples: list[BatchSample]
    remaining_matches: int
    exception_counts: dict[str, int]
    action: Literal["review_without_promotion"] = "review_without_promotion"


class CandidateCheck(BaseModel):
    id: int
    updated_at: datetime
    kind: Literal["conflict", "duplicate", "amendment", "incomplete", "component", "statement", "related"]
    eligible: bool
    reason: str
    historical: bool
    comparisons: list[FinancialReviewSourceLink]


class AnnualFiling(BaseModel):
    url: str
    accession: str
    filed: date
    form: Literal["10-K", "10-K/A"]
    end: date


class FilingChange(BaseModel):
    basis: Literal["annual", "revision"]
    metric: str
    concept: str
    unit: str
    previous: float
    latest: float
    delta: float
    previous_end: date
    latest_end: date


class FilingComparison(BaseModel):
    previous: AnnualFiling
    latest: AnnualFiling
    changes: list[FilingChange]
    unchanged: int
    held: list[str]


class ReviewBatchRead(BaseModel):
    filings: FilingComparison | None
    company_id: int
    fingerprint: str
    checked_at: datetime
    items: list[CandidateCheck]
    matched_count: int = Field(ge=0)
    exception_count: int = Field(ge=0)
    claim_type: Literal["Calculation"] = "Calculation"
