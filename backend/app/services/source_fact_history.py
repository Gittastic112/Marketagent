from datetime import UTC, date, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models import FinancialExtractionCandidate, SourceFactRevision


def record_financial_fact_revision(
    db: Session,
    candidate: FinancialExtractionCandidate,
    *,
    effective_at: date,
) -> SourceFactRevision:
    existing = db.scalar(
        select(SourceFactRevision).where(
            SourceFactRevision.financial_candidate_id == candidate.id
        )
    )
    if existing is not None:
        return existing

    observed_at = datetime.now(UTC)
    active = db.scalars(
        select(SourceFactRevision)
        .where(
            SourceFactRevision.company_id == candidate.company_id,
            SourceFactRevision.fact_key == candidate.metric_code,
            SourceFactRevision.period_type == candidate.period_type,
            SourceFactRevision.effective_at == effective_at,
            SourceFactRevision.superseded_at.is_(None),
        )
        .order_by(SourceFactRevision.revision_number.desc())
    ).all()
    # Legacy repeated occurrences may have more than one active revision. A
    # newly promoted fact supersedes every prior occurrence in this exact scope.
    for revision in active:
        revision.superseded_at = observed_at
    latest_revision = db.scalar(
        select(func.max(SourceFactRevision.revision_number)).where(
            SourceFactRevision.company_id == candidate.company_id,
            SourceFactRevision.fact_key == candidate.metric_code,
            SourceFactRevision.period_type == candidate.period_type,
            SourceFactRevision.effective_at == effective_at,
        )
    ) or 0
    locator = candidate.source_locator_json or {}
    claim_type = locator.get("claim_type", "Fact")
    if candidate.review_status == "overridden" or isinstance(locator.get("value_override"), dict):
        claim_type = "User Assumption"
    if claim_type not in {"Fact", "Calculation", "User Assumption", "Mock Data"}:
        claim_type = "Fact"
    revision = SourceFactRevision(
        company_id=candidate.company_id,
        raw_document_id=candidate.raw_document_id,
        financial_candidate_id=candidate.id,
        fact_key=candidate.metric_code,
        value=candidate.value,
        unit=candidate.unit,
        period_type=candidate.period_type,
        effective_at=effective_at,
        observed_at=observed_at,
        revision_number=latest_revision + 1,
        claim_type=claim_type,
    )
    db.add(revision)
    return revision


def list_source_facts_as_of(
    db: Session,
    company_id: int,
    *,
    as_of: datetime | None = None,
) -> list[SourceFactRevision]:
    cutoff = as_of or datetime.now(UTC)
    revisions = list(
        db.scalars(
            select(SourceFactRevision)
            .where(
                SourceFactRevision.company_id == company_id,
                SourceFactRevision.observed_at <= cutoff,
            )
            .order_by(
                SourceFactRevision.effective_at.desc(),
                SourceFactRevision.fact_key,
                SourceFactRevision.observed_at.desc(),
                SourceFactRevision.id.desc(),
            )
        )
    )
    latest: dict[tuple[str, str, date], SourceFactRevision] = {}
    for revision in revisions:
        key = (revision.fact_key, revision.period_type, revision.effective_at)
        latest.setdefault(key, revision)
    return list(latest.values())


def source_fact_page(db: Session, company_id: int, *, as_of: datetime | None, before_end: date | None,
                     before_id: int | None, limit: int):
    """Pick winners before paging. A cursor must never bring an older revision back into view."""
    cutoff = as_of or datetime.now(UTC)
    fact = SourceFactRevision
    candidate = FinancialExtractionCandidate
    ranked = (select(fact.id, fact.effective_at, func.row_number().over(
        partition_by=(fact.fact_key, fact.period_type, fact.effective_at),
        order_by=(fact.observed_at.desc(), fact.id.desc())).label("rank"))
        .where(fact.company_id == company_id, fact.observed_at <= cutoff).subquery())
    latest = select(ranked.c.id, ranked.c.effective_at).where(ranked.c.rank == 1).subquery()
    total = db.scalar(select(func.count()).select_from(latest))
    query = select(latest)
    if before_end is not None and before_id is not None:
        query = query.where(or_(latest.c.effective_at < before_end,
            and_(latest.c.effective_at == before_end, latest.c.id < before_id)))
    page = query.order_by(latest.c.effective_at.desc(), latest.c.id.desc()).limit(limit + 1).subquery()
    rows = db.execute(select(fact, candidate)
        .join(page, page.c.id == fact.id)
        .outerjoin(candidate, and_(candidate.id == fact.financial_candidate_id,
            candidate.company_id == company_id, candidate.raw_document_id == fact.raw_document_id))
        .order_by(page.c.effective_at.desc(), page.c.id.desc())).all()
    last = rows[limit - 1][0] if len(rows) > limit else None
    return dict(items=[row for row, _ in rows[:limit]], candidates=[c for _, c in rows[:limit] if c],
                as_of=cutoff, total=total, next_before_id=last.id if last else None,
                next_before_end=last.effective_at if last else None)
