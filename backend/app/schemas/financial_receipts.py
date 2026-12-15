"""Wire contracts for the private evidence ledger, separate from promotion."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ReceiptCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    candidate_id: int = Field(gt=0)
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    decision: Literal["retain", "propose", "unresolved", "reopen"]
    reason: str = Field(min_length=1, max_length=500)
    replacement_id: int | None = Field(default=None, gt=0)


class FactRead(BaseModel):
    id: int
    document_id: int
    metric: str
    year: int | None
    fields: dict
    value: str | None
    reported_unit: str | None
    normalized: str | None
    decimals: int | str | None
    missing: list[str]
    form: str | None
    filed: str | None
    accession: str | None
    key: str | None
    href: str
    review_status: str
    source_hash: str | None
    locator_hash: str
    statement: str


class ReceiptRead(BaseModel):
    id: int
    supersedes_id: int | None
    sequence: int
    policy: str
    decision: str
    reason: str
    created_at: datetime
    reviewer: Literal["You"] = "You"
    fact: FactRead
    replacement_id: int | None


class ComparisonRead(BaseModel):
    candidate_id: int
    status: str
    differences: list[str]


class SourceRevision(BaseModel):
    revision: int
    observed_at: datetime
    superseded_at: datetime | None


class EvidenceItem(FactRead):
    next_review: Literal["history", "batch", "inspect", "recheck", "checked", "open"]
    changes: list[str]
    source_revision: SourceRevision | None
    fingerprint: str
    status: str
    kind: str
    reason: str
    related_versions: list[int]
    comparisons: list[ComparisonRead]
    history: list[ReceiptRead]


class RelationshipRead(BaseModel):
    code: str
    formula: str
    year: int | None
    accession: str | None
    contributors: list[int]
    missing: list[str]
    duplicates: list[str]
    actual: str | None
    expected: str | None
    residual: str | None
    tolerance: str | None
    unit: str | None
    status: str


class EvidenceReport(BaseModel):
    company_id: int
    checked_at: datetime
    policy: str
    counts: dict[str, int]
    items: list[EvidenceItem]
    checks: list[RelationshipRead]
    claim_type: Literal["Calculation"] = "Calculation"
