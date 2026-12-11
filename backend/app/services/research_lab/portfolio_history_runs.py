"""Reserve owner-scoped idempotent history calculations and freeze the verified account evidence."""

from datetime import UTC, datetime, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Portfolio, PortfolioSnapshot, ProcessingRun
from app.schemas.portfolio_history_runs import (
    FrozenPortfolioHistory,
    PortfolioHistoryChoices,
    PortfolioHistoryRunRequest,
    RecordedPortfolioNav,
)
from app.schemas.research_lab import ResearchRunResult
from app.services.research_lab import service
from app.services.research_lab.common import canonical_json, digest
from app.services.research_lab.errors import ResearchAdapterError
from app.services.research_lab.runner import WORKER_TIMEOUT_SECONDS


def _history_inputs(db, *, portfolio_id, user_id, start_date, end_date, known_at):
    from app.services.portfolio_research_inputs import build_portfolio_research_inputs

    return build_portfolio_research_inputs(
        db,
        portfolio_id=portfolio_id,
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
        known_at=known_at,
    )


def _recorded_nav(db, snapshot):
    ids = {
        key
        for interval in snapshot.intervals
        if interval.nav_basis == "reconciled_snapshots"
        for key in interval.source_snapshot_ids
    }
    rows = db.scalars(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.portfolio_id == snapshot.portfolio_id, PortfolioSnapshot.id.in_(ids))
        .order_by(PortfolioSnapshot.snapshot_date)
    )
    records = []
    for row in rows:
        try:
            record = RecordedPortfolioNav(
                snapshot_id=row.id,
                day=row.snapshot_date,
                nav_base=row.total_portfolio_value,
                captured_at=row.payload_json["captured_at"],
            )
        except (KeyError, TypeError, ValueError):
            raise ResearchAdapterError(
                "PORTFOLIO_RESEARCH_INPUT_CHANGED",
                "A dated NAV capture is no longer available at the selected cutoff.",
                409,
            ) from None
        if record.captured_at > snapshot.known_at:
            raise ResearchAdapterError(
                "PORTFOLIO_RESEARCH_INPUT_CHANGED", "A dated NAV capture postdates the pinned cutoff.", 409
            )
        records.append(record)
    by_day = {r.day: r for r in records}
    for i in snapshot.intervals:
        if i.nav_basis != "reconciled_snapshots":
            continue
        a, b = by_day.get(i.start_date), by_day.get(i.end_date)
        if (
            not a
            or not b
            or {a.snapshot_id, b.snapshot_id} != set(i.source_snapshot_ids)
            or a.nav_base <= 0
            or i.net_external_flow is None
            or i.portfolio_return is None
            or abs(float((b.nav_base - i.net_external_flow) / a.nav_base - 1) - i.portfolio_return) > 1e-12
        ):
            raise ResearchAdapterError(
                "PORTFOLIO_RESEARCH_INPUT_CHANGED",
                "The captured NAV no longer reconciles to the previewed returns.",
                409,
            )
    return records


def _finish_reserved(db, user_id, run_id):
    run = db.scalar(
        service._owned_query(user_id)
        .where(ProcessingRun.id == run_id)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    )
    if run is None:
        error = ResearchAdapterError(
            "PORTFOLIO_RESEARCH_IN_PROGRESS", "A local worker owns this saved calculation.", 409
        )
        error.processing_run_id = run_id
        raise error
    if run.status == "success":
        saved = service.saved_run(db, user_id, run_id)
        return ResearchRunResult.model_validate({k: v for k, v in saved.items() if k != "input"})
    data = run.metadata_json.get("input")
    if (
        run.status != "running"
        or not isinstance(data, dict)
        or digest(data) != run.metadata_json.get("input_sha256")
    ):
        raise ResearchAdapterError(
            "PORTFOLIO_RESEARCH_RESERVATION_INVALID",
            "The reserved calculation cannot be resumed from its stored inputs.",
            409,
        )
    frozen = FrozenPortfolioHistory.model_validate(data)
    # The Processing Run lock covers the isolated local worker and the atomic completion receipt.
    # A dead process releases that lock. The next retry can resume these same frozen inputs.
    return service.execute(db, user_id, frozen.selection.operation, frozen, reserved_run=run)


def submit_history_run(db: Session, user_id: str, portfolio_id: int, request: PortfolioHistoryRunRequest):
    # The portfolio row exists even before the first request. Competing submissions serialize here.
    conn = db.connection()
    if conn.dialect.name == "sqlite" and not conn.connection.driver_connection.in_transaction:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
    owned = db.scalar(
        select(Portfolio.id)
        .where(Portfolio.user_id == user_id, Portfolio.id == portfolio_id)
        .with_for_update()
    )
    if owned is None:
        raise ResearchAdapterError("PORTFOLIO_NOT_FOUND", "Portfolio not found.", 404)
    key = str(request.request_key)
    submitted = request.model_dump(mode="json", exclude={"request_key"})
    signature = digest(submitted)
    prior = db.scalar(
        select(ProcessingRun).where(
            ProcessingRun.metadata_json["user_id"].as_string() == user_id,
            ProcessingRun.metadata_json["portfolio_id"].as_integer() == portfolio_id,
            ProcessingRun.metadata_json["portfolio_history_request_key"].as_string() == key,
        )
    )
    if prior is not None:
        if prior.metadata_json.get("portfolio_history_request_sha256") != signature:
            raise ResearchAdapterError(
                "PORTFOLIO_RESEARCH_REQUEST_CONFLICT",
                "This request key identifies a different portfolio calculation.",
                409,
            )
        if prior.status != "success":
            pending = prior.status == "running"
            started = prior.started_at if prior.started_at.tzinfo else prior.started_at.replace(tzinfo=UTC)
            if pending and datetime.now(UTC) - started > timedelta(seconds=3 * WORKER_TIMEOUT_SECONDS):
                run_id = prior.id
                db.commit()
                return _finish_reserved(db, user_id, run_id)
            error = ResearchAdapterError(
                "PORTFOLIO_RESEARCH_IN_PROGRESS" if pending else "PORTFOLIO_RESEARCH_FAILED",
                "The original calculation has no completed receipt. Check the identified run."
                if pending
                else "The original calculation failed. Use a new request key to retry.",
                409,
            )
            error.processing_run_id = prior.id
            raise error
        saved = service.saved_run(db, user_id, prior.id)
        return ResearchRunResult.model_validate({k: v for k, v in saved.items() if k != "input"})
    snapshot = _history_inputs(
        db,
        portfolio_id=portfolio_id,
        user_id=user_id,
        start_date=request.start_date,
        end_date=request.end_date,
        known_at=request.known_at,
    )
    if snapshot.portfolio_id != portfolio_id or snapshot.input_sha256 != request.expected_dataset_sha256:
        raise ResearchAdapterError(
            "PORTFOLIO_RESEARCH_INPUT_CHANGED",
            "Portfolio history differs from the preview. Reopen the dates and review its new hash.",
            409,
        )
    choices = PortfolioHistoryChoices.model_validate(
        request.model_dump(exclude={"request_key", "expected_dataset_sha256"})
    )
    frozen = FrozenPortfolioHistory(
        selection=choices, snapshot=snapshot, recorded_nav=_recorded_nav(db, snapshot)
    )
    inputs = frozen.model_dump(mode="json")
    if len(canonical_json(inputs).encode()) > 4 * 1024 * 1024 - 2048:
        raise ResearchAdapterError(
            "RESEARCH_INPUT_TOO_LARGE",
            "Select a shorter history window for this saved research calculation.",
            413,
        )
    run = service.start_research_run(db, user_id, request.operation, inputs, commit=False)
    run.source_type = "owned_portfolio_history"
    run.metadata_json = {
        **run.metadata_json,
        "portfolio_id": portfolio_id,
        "portfolio_history_request_key": key,
        "portfolio_history_request_sha256": signature,
        "dataset_sha256": snapshot.input_sha256,
    }
    db.commit()
    return _finish_reserved(db, user_id, run.id)
