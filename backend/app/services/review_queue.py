"""Owner-scoped, bounded projection; reads never create a second review store."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import Integer, String, case, func, literal, select, union_all

from app.models import Alert, Company, FinancialExtractionCandidate, Portfolio, PortfolioHolding, ProcessingRun, RawDocument
from app.models.dcf import ValuationSetupDraft
from app.models.thesis_note import ThesisNote, ThesisAssumption, EventThesisImpact
from app.services.source_retry_scope import pending_source_failure


def build_review_queue(db, user_id, *, state=None, company_id=None, portfolio_id=None, limit=50, domain=None, page=1, focus_ids=None,
                       captured=None):
    captured = captured or datetime.now(UTC)
    if portfolio_id is not None and not db.scalar(select(Portfolio.id).where(
        Portfolio.id == portfolio_id, Portfolio.user_id == user_id)):
        raise LookupError("Portfolio not found")
    holdings = select(PortfolioHolding.company_id).where(PortfolioHolding.portfolio_id == portfolio_id,
        PortfolioHolding.quantity != 0, PortfolioHolding.company_id.is_not(None))
    # Every query selects scalar columns only; relationship loaders cannot widen scope.
    def query(model, timestamp, title, company, *conditions):
        q = select(model.id.label("id"), timestamp.label("at"), title.label("title"), company.label("company_id")).select_from(model)
        if focus_ids is not None:
            q = q.where(company.in_(focus_ids))
        if company_id is not None:
            q = q.where(company == company_id)
        if portfolio_id is not None:
            q = q.where(company.in_(holdings))
        return q.where(timestamp <= captured, *conditions)
    specs = [
        ("financial", "needs_review", "shared_source", "Inspect financial candidates", "Extracted value awaits financial review; this is not approval.",
         query(FinancialExtractionCandidate, FinancialExtractionCandidate.updated_at, FinancialExtractionCandidate.reported_label,
            FinancialExtractionCandidate.company_id, FinancialExtractionCandidate.review_status.in_(["needs_review", "reviewed", "overridden"]))),
        ("alert", "needs_review", "owned", "Review alert", "The alert's own review state requires attention.",
         query(Alert, Alert.created_at, Alert.title, Alert.company_id, Alert.user_id == user_id,
               Alert.review_status.in_(["unreviewed", "needs_follow_up"]))),
        ("draft", "in_progress", "owned", "Resume draft", "A saved setup draft exists. Resuming does not refresh or change its values.",
         query(ValuationSetupDraft, ValuationSetupDraft.updated_at, literal("Valuation setup draft"), ValuationSetupDraft.company_id,
               ValuationSetupDraft.user_id == user_id, ValuationSetupDraft.status.in_(["draft", "ready_to_value"]))),
        ("thesis", "needs_review", "owned", "Review thesis evidence", "An interpretation is unreviewed; reviewing it cannot approve financial facts.",
         query(EventThesisImpact, EventThesisImpact.created_at, ThesisNote.title, ThesisNote.company_id,
               ThesisNote.user_id == user_id, EventThesisImpact.review_status.in_(["unreviewed", "needs_review"]))
            .join(ThesisAssumption, ThesisAssumption.id == EventThesisImpact.thesis_assumption_id)
            .join(ThesisNote, ThesisNote.id == ThesisAssumption.thesis_note_id).add_columns(ThesisNote.id.label("note_id"))),
        ("source_failure", "waiting_for_source", "shared_source", "Inspect source processing",
         "This source attempt failed or completed partly. Its history has no later successful retry with a matching recorded scope.",
         query(ProcessingRun, ProcessingRun.started_at, literal("Source processing needs attention"), ProcessingRun.company_id,
               pending_source_failure(db, user_id, captured, include_shared_macro=company_id is None and portfolio_id is None))
            .add_columns(ProcessingRun.metadata_json["user_id"].as_string().label("run_owner"))),
        ("source", "new_source", "shared_source", "Inspect source", "Source stored within 30 days. Availability does not mean reviewed or used in a model.",
         query(RawDocument, RawDocument.ingested_at, RawDocument.title, RawDocument.company_id,
               RawDocument.ingested_at >= captured - timedelta(days=30),
               RawDocument.document_type.in_(["annual_report", "quarterly_report", "sec_filing_metadata", "earnings_release", "sec_companyfacts"]))),
    ]
    counts = {key: 0 for key in ("needs_review", "waiting_for_source", "in_progress", "new_source")}
    # Count and slice the same owner-scoped projection in SQL. Never fetch
    # every preceding page into Python or paginate each workflow separately.
    branches, labels = [], {}
    for key, item_state, scope, action, reason, q in specs:
        cols = q.selected_columns
        stage = case((FinancialExtractionCandidate.review_status == "needs_review", "needs_review"),
                     else_="in_progress") if key == "financial" else literal(item_state)
        branches.append(q.with_only_columns(cols.id, cols.at, cols.title, cols.company_id,
            cols.note_id if key == "thesis" else literal(None, Integer).label("note_id"),
            cols.run_owner if key == "source_failure" else literal(None, String).label("run_owner"),
            literal(key).label("domain"), stage.label("stage")))
        labels[key] = (item_state, scope, action, reason)
    inbox = union_all(*branches).subquery()
    summary = select(inbox.c.domain, inbox.c.stage, func.count()).group_by(inbox.c.domain, inbox.c.stage)
    domain_counts = {key: 0 for key, (phase, *_) in labels.items()
                     if not state or phase == state or (key == "financial" and state == "in_progress")}
    for key, stage, count in db.execute(summary):
        counts[stage] += count
        if not state or state == stage:
            domain_counts[key] += count
    total = domain_counts.get(domain, 0) if domain else sum(domain_counts.values())
    # The decision projection needs the complete scalar population to reconcile
    # counts. The original record endpoint still pages directly in SQL.
    if limit is None:
        limit = max(total, 1)
    offset = (page - 1) * limit
    selected = select(inbox)
    if domain:
        selected = selected.where(inbox.c.domain == domain)
    if state:
        selected = selected.where(inbox.c.stage == state)
    if focus_ids is not None:
        # Present a different company and decision type before repeating a long extraction queue.
        selected = selected.order_by(func.row_number().over(partition_by=(inbox.c.company_id, inbox.c.domain),
            order_by=(inbox.c.at.desc(), inbox.c.id.desc())), case((inbox.c.domain == "financial", 1), else_=0))
    selected = selected.order_by(inbox.c.at.desc(), inbox.c.domain.desc(), inbox.c.id.desc()).offset(offset).limit(limit)
    items = []
    for row in db.execute(selected):
        key = row.domain
        _, scope, action, reason = labels[key]
        if key == "financial" and row.stage == "in_progress":
            action = "Check promotion status"
            reason = "Value already reviewed or corrected. Promotion checks remain separate."
        href = (f"/companies/{row.company_id}/fundamentals#candidate-{row.id}" if key == "financial" else
                f"/companies/{row.company_id}/valuation/draft" if key == "draft" else
                f"/companies/{row.company_id}/thesis?note_id={row.note_id}#thesis-evidence" if key == "thesis" else
                f"/documents/{row.id}/sections" if key == "source" else
                f"/alerts/{row.id}" if key == "alert" else f"/data-health?run={row.id}#run-{row.id}")
        at = row.at.replace(tzinfo=UTC) if row.at.tzinfo is None else row.at.astimezone(UTC)
        items.append(dict(identity=f"{key}:{row.id}:{at.isoformat()}", domain=key, record_id=row.id,
            company_id=row.company_id, ticker=None, title=row.title, reason=reason, state=row.stage,
            relevant_at=at, href=href, action=action, permission_scope="owned" if key == "source_failure" and row.run_owner else scope,
            severity_basis="Workflow state only; ordered newest first. Not an investment ranking."))
    names = dict(db.execute(select(Company.id, Company.ticker).where(Company.id.in_(
        {item["company_id"] for item in items if item["company_id"] is not None}))).all())
    for item in items:
        item["ticker"] = names.get(item["company_id"])
    return dict(captured_at=captured, portfolio_id=portfolio_id, items=items, counts=counts, total=total,
        page=page, has_next=offset + len(items) < total, domain=domain, domain_counts=domain_counts,
        returned=len(items), limit=limit, truncated=total > len(items),
        basis="Current declared holdings" if portfolio_id else "Shared company sources and this user's private research",
        limitations=["Counts refer to source records, not distinct companies or required investment decisions.",
            "This projection covers candidates, alerts, drafts, thesis evidence and selected public-source runs/documents. It is not a complete source-gap or stale-model inventory.",
            "A matching retry can clear a failed request. NFCI observation differences stay pending until their exact values have been reviewed. Processing history retains every attempt.",
            "No provider, AI, model save, approval or portfolio transaction is triggered by this read."])
