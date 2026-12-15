"""Audited public-source refresh, shared by queued manual and weekday work.

Each external step commits its own audit. Partial failure never approves facts,
changes saved models, or prevents the remaining providers from being checked.
"""
import asyncio
import httpx
from dataclasses import asdict
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Company, ProcessingRun
from app.models.user import User
from app.services import earnings_monitor
from app.services.daily_brief_schedule import compute_next_scheduled_run
from app.services.fred_revision_review import review_for_run
from app.services.macro_ingestion import ingest_fred_series
from app.services.market_data.base import MarketDataProviderError
from app.services.market_data.ingestion import ingest_company_prices
from app.services.processing_runs import start_processing_run, complete_processing_run, fail_processing_run
from app.services.sec_ingestion import fetch_recent_sec_filing_metadata, ingest_sec_filing_metadata, resolve_sec_source
from app.services.sec_xbrl_extractor import company_sec_cik, extract_xbrl_candidates
from app.services.valuation_setup_draft import ValuationSetupDraftService

RUN_TYPE = "valuation_source_refresh"
ZONE = "America/New_York"
LOCAL_TIME = time(7, 0)
WEEKDAYS = [0, 1, 2, 3, 4]
LOCK_ID = 736218042
ANNUAL_FORMS = ("10-K", "10-K/A")
ANNUAL_FILING_LIMIT = 6
RETRY_DELAYS = (60, 300)


def _temporary(step):
    return (step.get("status") == "failed" and step.get("retryable") is True
            and step.get("error_code") in {"PROVIDER_TIMEOUT", "PROVIDER_UNAVAILABLE"})


def _due_refresh(now):
    due = ProcessingRun.metadata_json["retry_after_epoch"].as_integer()
    return (ProcessingRun.status == "queued") & (due.is_(None) | (due <= int(now.timestamp())))


def _owned_runs(user_id: str):
    return select(ProcessingRun).where(ProcessingRun.run_type == RUN_TYPE,
        ProcessingRun.metadata_json["user_id"].as_string() == user_id)


REFRESH_STEPS = ("FRED DGS10", "FRED NFCI", "SEC annual filings", "SEC annual facts", "Prices", "Draft")


def retry_steps(run: ProcessingRun, company_id: int | None) -> list[str]:
    """Recover failed or interrupted work from server checkpoints only."""
    if not company_id or run.status not in {"failed", "partial_success"}:
        return []
    meta = run.metadata_json or {}
    if run.company_id != company_id and (run.company_id is not None or
            not any(row.get("company_id") == company_id for row in meta.get("target_companies", []))):
        return []
    completed = {step["name"]: step for step in meta.get("steps", [])
                 if step.get("company_id") in (None, company_id)}
    interrupted = (run.error_details_json or {}).get("error_type") in {"worker_interrupted", "refresh_failed"}
    retry = []
    for name in REFRESH_STEPS:
        if name not in meta.get("requested_steps", REFRESH_STEPS):
            continue
        step = completed.get(name)
        if (step is None and interrupted) or (step and step["status"] == "failed" and step.get("retryable") is not False):
            retry.append(name)
    if retry and "Draft" not in retry:
        retry.append("Draft")
    return retry


def _schedule_gaps(db: Session, user_id: str, now: datetime) -> list[str]:
    # Only report missing records after the first observed scheduled day. An
    # absent receipt cannot prove the worker was configured on that date.
    local = now.astimezone(ZoneInfo(ZONE))
    day = ProcessingRun.metadata_json["scheduled_for"].as_string()
    receipts = _owned_runs(user_id).with_only_columns(day).where(day.is_not(None))
    first = db.scalar(receipts.order_by(day).limit(1))
    if first is None:
        return []
    days = [local.date() - timedelta(days=i) for i in range(7, -1, -1)]
    due = [d.isoformat() for d in days if d.weekday() in WEEKDAYS and d.isoformat() > first
           and (d < local.date() or local.time() >= LOCAL_TIME)][-5:]
    present = set(db.scalars(receipts.where(day.in_(due))))
    return [d for d in due if d not in present]


def run_response(run: ProcessingRun, db: Session, company_id: int | None = None) -> dict:
    metadata = run.metadata_json or {}
    steps = metadata.get("steps", [])
    # A stored parent can refer to an old child. Match both the parent and owner
    # before exposing that child's current review disposition.
    ids = [s["run_id"] for s in steps if isinstance(s, dict) and s.get("name") == "FRED NFCI"
           and type(s.get("run_id")) is int]
    if ids:
        children = db.scalars(select(ProcessingRun).where(ProcessingRun.id.in_(ids),
            ProcessingRun.metadata_json["parent_run_id"].as_integer() == run.id,
            ProcessingRun.metadata_json["user_id"].as_string() == metadata.get("user_id")))
        reviews = {child.id: review_for_run(child) for child in children}
        steps = [{**s, "revision_review": reviews[s["run_id"]]}
                 if isinstance(s, dict) and s.get("name") == "FRED NFCI" and type(s.get("run_id")) is int
                 and reviews.get(s["run_id"]) else s for s in steps]
    return {"id": run.id, "company_id": run.company_id, "status": run.status,
        "started_at": run.started_at, "finished_at": run.finished_at,
        "scheduled_for": metadata.get("scheduled_for"), "steps": steps,
        "automatic_retries": metadata.get("automatic_retries", 0),
        "automatic_retry_at": metadata.get("automatic_retry_at") if run.status == "queued" else None,
        "automatic_retry_steps": sorted({s["name"] for s in steps if _temporary(s)
            and (company_id is None or s.get("company_id") in (None, company_id))}) if run.status == "queued" else [],
        "recovered_attempts": metadata.get("recovered_attempts", []),
        "retry_of": metadata.get("retry_of"), "retry_steps": retry_steps(run, company_id or run.company_id),
        "warnings": metadata.get("warnings", []), "draft_ids": metadata.get("draft_ids", [])}


def refresh_status(db: Session, user_id: str, company_id: int | None = None, now=None) -> dict:
    now = now or datetime.now(UTC)
    settings = get_settings()
    enabled = settings.valuation_refresh_enabled and user_id == settings.valuation_refresh_owner_id
    query = _owned_runs(user_id)
    if company_id is not None:
        query = query.where((ProcessingRun.company_id == company_id) | ProcessingRun.company_id.is_(None))
    latest = db.scalar(query.order_by(ProcessingRun.id.desc()).limit(1))
    next_run = compute_next_scheduled_run(timezone_name=ZONE, local_time=LOCAL_TIME,
        days_of_week=WEEKDAYS, after_utc=now) if enabled else None
    return {"enabled": enabled, "timezone": ZONE, "local_time": "07:00", "weekdays": WEEKDAYS,
        "next_scheduled_at": next_run, "latest_run": run_response(latest, db, company_id) if latest else None,
        "schedule_gaps": _schedule_gaps(db, user_id, now) if enabled else [],
        "policy": "Latest completed annual financials; draft suggestions only; saved models and review decisions unchanged.",
        "runtime_requirement": "Computer, Docker and the source-refresh worker must be running. Missed weekdays are not backfilled."}


def enqueue_company_refresh(db: Session, company_id: int, user_id: str, *, retry_run_id: int | None = None) -> ProcessingRun:
    company = db.scalar(select(Company).where(Company.id == company_id).with_for_update())
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    existing = db.scalar(_owned_runs(user_id).where(ProcessingRun.company_id == company_id,
        ProcessingRun.status.in_(["queued", "running"])).order_by(ProcessingRun.id.desc()).limit(1))
    metadata = {"user_id": user_id, "steps": []}
    if retry_run_id is not None:
        previous = db.scalar(_owned_runs(user_id).where(ProcessingRun.id == retry_run_id))
        if previous is None or previous.company_id not in (None, company_id):
            raise HTTPException(status_code=404, detail="Source refresh not found")
        if existing and existing.metadata_json.get("retry_of") == retry_run_id:
            db.commit()
            return existing
        latest = db.scalar(_owned_runs(user_id).where((ProcessingRun.company_id == company_id)
            | ProcessingRun.company_id.is_(None)).order_by(ProcessingRun.id.desc()).limit(1))
        requested = retry_steps(previous, company_id)
        if not requested or existing or latest.id != retry_run_id:
            raise HTTPException(status_code=409, detail="No current retry available. Reload to check the latest refresh.")
        metadata.update(retry_of=retry_run_id, requested_steps=requested)
    if existing:
        db.commit()
        return existing
    run = ProcessingRun(run_type=RUN_TYPE, source_type="public_sources", company_id=company_id,
        started_at=datetime.now(UTC), status="queued", metadata_json=metadata)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def cancel_queued_refresh(db: Session, run_id: int, user_id: str) -> ProcessingRun:
    """Cancel an owned queue entry while excluding the source worker's claim path."""
    run = db.scalar(_owned_runs(user_id).where(ProcessingRun.id == run_id))
    if run is None:
        raise HTTPException(status_code=404, detail="Source refresh not found")
    connection, acquired = None, False
    try:
        engine = db.get_bind()
        if engine.dialect.name == "postgresql":
            connection = engine.connect()
            acquired = bool(connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_ID}))
            if not acquired:
                raise HTTPException(status_code=409, detail="The source-refresh worker is busy. Wait for it to finish before cancelling.")
        db.refresh(run, with_for_update=True)
        if run.status == "cancelled":
            return run
        if run.status != "queued":
            raise HTTPException(status_code=409, detail="Only a queued source refresh can be cancelled. Reload to check its current status.")
        run.status = "cancelled"
        run.finished_at = datetime.now(UTC)
        run.metadata_json = {**(run.metadata_json or {}), "cancelled_by": user_id,
            "warnings": [*((run.metadata_json or {}).get("warnings") or []),
                "Cancelled while queued. Existing source data and saved models were preserved."]}
        db.commit()
        db.refresh(run)
        return run
    finally:
        if connection is not None:
            if acquired:
                connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK_ID})
            connection.close()


def _source_step(db, parent, name, callback, *, run_type, company_id=None, metadata=None):
    child = start_processing_run(db, run_type=run_type, source_type="macro" if name.startswith("FRED") else "sec",
        company_id=company_id, metadata={**(metadata or {}), "parent_run_id": parent.id,
            "user_id": (parent.metadata_json or {}).get("user_id")})
    try:
        result = callback()
        if not isinstance(result, dict):
            result = asdict(result)
        errors = list(result.get("errors", []))
        created = result.get("created_count", 0)
        duplicates = result.get("skipped_duplicate_count", result.get("skipped_existing_count", 0))
        completed_text = result.get("completed_text_count", 0)
        reviewed = result.get("reviewed_revision_count", 0)
        complete_processing_run(db, child, fetched_count=result.get("fetched_count", 0),
            created_count=created, skipped_duplicate_count=duplicates, usable_count=created + duplicates + completed_text + reviewed,
            error_count=result.get("error_count", 0), errors=errors,
            metadata_patch={key: value for key, value in result.items() if key not in {"errors"}})
        return {"name": name, "company_id": company_id, "status": child.status, "run_id": child.id,
            "fetched_count": child.fetched_count, "created_count": child.created_count,
            "skipped_duplicate_count": child.skipped_duplicate_count,
            **({"reviewed_revision_count": reviewed} if reviewed else {}),
            **({"guidance_passages": result["guidance_passages"]} if result.get("guidance_passages") else {}),
            "completed_text_count": completed_text, "warnings": list(result.get("warnings", [])) + errors}
    except Exception as error:
        db.rollback()
        transient = {}
        if isinstance(error, (TimeoutError, httpx.TimeoutException)):
            transient = dict(retryable=True, error_code="PROVIDER_TIMEOUT")
        elif isinstance(error, httpx.HTTPStatusError) and error.response.status_code in {502, 503, 504} and "retry-after" not in error.response.headers:
            transient = dict(retryable=True, error_code="PROVIDER_UNAVAILABLE")
        fail_processing_run(db, child, error_type="source_refresh_failed",
            message="Source refresh failed. Check provider configuration and Processing Runs.")
        return {"name": name, "company_id": company_id, "status": "failed", "run_id": child.id, **transient,
            "warnings": [f"{name} refresh failed; stored evidence was not replaced by a successful live response."]}


def _refresh_annual_filings(db, company_id, cik):
    from app.services.filing_guidance_passages import discover_filing_guidance

    filings = fetch_recent_sec_filing_metadata(cik, form_types=ANNUAL_FORMS, limit=ANNUAL_FILING_LIMIT)
    if not filings:
        return {"fetched_count": 0, "warnings": ["No 10-K or 10-K/A appeared in the recent SEC submissions window."],
                "guidance_passages": discover_filing_guidance(db, company_id, [])}
    source = resolve_sec_source(db)
    ingested = ingest_sec_filing_metadata(db, source.id, company_id, filings, download_text=True)
    return {**asdict(ingested), "guidance_passages": discover_filing_guidance(db, company_id, filings)}


def execute_refresh(db: Session, run: ProcessingRun) -> ProcessingRun:
    settings = get_settings()
    owner = (run.metadata_json or {})["user_id"]
    query = select(Company.id, Company.ticker)
    if run.company_id is not None:
        query = query.where(Company.id == run.company_id)
    else:
        query = query.where(Company.active.is_(True), Company.primary_exchange.is_not(None), Company.local_symbol.is_not(None))
    targets = [{"company_id": row.id, "ticker": row.ticker} for row in db.execute(query.order_by(Company.id))]
    meta = run.metadata_json
    attempt = meta.get("automatic_retries", 0)
    previous_due = meta.get("retry_after_epoch", 0)
    if attempt:
        # Never expand a queued batch when the watchlist changes during a delay.
        original = {item["company_id"] for item in meta["target_companies"]}
        targets = [item for item in targets if item["company_id"] in original]
    run.metadata_json = {**meta, "target_companies": targets, "automatic_retry_at": None, "retry_after_epoch": None}
    run.status = "running"
    if not attempt:
        run.started_at = datetime.now(UTC)
    db.commit()
    if not targets:
        return fail_processing_run(db, run, error_type="empty_refresh_universe",
            message="No eligible companies were available for this refresh.")
    steps = list(meta.get("steps", [])) if attempt else []
    draft_ids = list(meta.get("draft_ids", [])) if attempt else []
    retry_scope = {(s.get("company_id"), s["name"]) for s in steps if _temporary(s)}

    def progress(step):
        steps[:] = [s for s in steps if (s.get("company_id"), s["name"]) != (step.get("company_id"), step["name"])]
        steps.append(step)
        run.metadata_json = {**run.metadata_json, "steps": list(steps), "draft_ids": list(draft_ids)}
        db.commit()

    requested = run.metadata_json.get("requested_steps", REFRESH_STEPS)
    original_steps = requested
    if attempt:
        requested = {name for target, name in retry_scope if target is None}
    for series in ("DGS10", "NFCI"):
        if f"FRED {series}" not in requested:
            continue
        if not settings.fred_api_key:
            progress({"name": f"FRED {series}", "status": "not_configured", "warnings": ["FRED key is not configured."]})
            continue
        progress(_source_step(db, run, f"FRED {series}",
            lambda: ingest_fred_series(db, series, api_key=settings.fred_api_key),
            run_type="fred_ingestion", metadata={"series_id": series}))
    for target in targets:
        company_id = target["company_id"]
        requested = original_steps
        if attempt:
            requested = {name for target_id, name in retry_scope if target_id == company_id}
            if not requested and (None, "FRED DGS10") not in retry_scope and (None, "FRED NFCI") not in retry_scope:
                continue
        company = db.get(Company, company_id)
        if company is None:
            progress({"name": "Company", "company_id": company_id, "status": "not_available",
                "warnings": ["Company no longer exists. Review the original target list."]})
            continue
        cik = company_sec_cik(company)
        if cik and "SEC annual filings" in requested:
            progress(_source_step(db, run, "SEC annual filings", lambda: _refresh_annual_filings(db, company_id, cik),
                run_type="sec_filing_ingestion", company_id=company_id,
                metadata={"provider": "SEC submissions", "forms": list(ANNUAL_FORMS), "limit": ANNUAL_FILING_LIMIT}))
        if cik and "SEC annual facts" in requested:
            progress(_source_step(db, run, "SEC annual facts", lambda: extract_xbrl_candidates(db, company_id),
                run_type="sec_xbrl_extraction", company_id=company_id, metadata={"provider": "SEC companyfacts"}))
        elif not cik and ("SEC annual facts" in requested or "SEC annual filings" in requested):
            progress({"name": "SEC annual facts", "company_id": company_id, "status": "not_available",
                "warnings": ["No supported SEC issuer identity. Upload and review annual statements for this company."]})
        if "Prices" in requested:
            price_step = {"name": "Prices", "company_id": company_id, "coverage": "unavailable",
                          "history_count": 0, "fetched_count": 0, "created_count": 0, "skipped_duplicate_count": 0,
                          "quote_source_date": None, "quote_source_timestamp": None, "quote_observed_at": None}
            try:
                result = asyncio.run(ingest_company_prices(db, company=company, user_id=owner, days=7, parent_run_id=run.id))
                history_count = result.fetched_count - 1  # A successful ingestion always commits one quote.
                quote = result.market_price
                source_time, observed = quote.source_timestamp, quote.observed_at
                if source_time is not None and source_time.tzinfo is None:
                    source_time = source_time.replace(tzinfo=UTC)
                if observed.tzinfo is None:
                    observed = observed.replace(tzinfo=UTC)
                warnings = []
                if not history_count:
                    warnings.append("A quote was retrieved. No daily history bars were returned for the requested seven-day window.")
                if source_time is None and result.quote_source_date is not None:
                    warnings.append("The provider supplies a trading date with no exact quote timestamp.")
                elif source_time is None:
                    warnings.append("The quote has no provider timestamp. Its retrieval time is recorded separately.")
                elif observed - source_time > timedelta(days=1):
                    warnings.append("The quote's source timestamp was more than 24 hours before retrieval.")
                if quote.warnings_json:
                    warnings.append("The stored quote includes provider qualifications. Inspect its source details.")
                price_step.update(status="success" if history_count else "partial_success",
                    coverage="quote_and_history" if history_count else "quote_only", run_id=result.processing_run_id,
                    provider=result.provider, history_count=history_count, fetched_count=result.fetched_count,
                    created_count=result.created_count, skipped_duplicate_count=result.skipped_duplicate_count,
                    quote_source_date=result.quote_source_date.isoformat() if result.quote_source_date else None,
                    quote_source_timestamp=source_time.isoformat() if source_time else None,
                    quote_observed_at=observed.isoformat(), warnings=warnings)
            except MarketDataProviderError as exc:
                db.rollback()
                unavailable = {"PROVIDER_ENTITLEMENT_REQUIRED", "PROVIDER_NOT_FOUND", "PROVIDER_UNSUPPORTED_IDENTITY", "PROVIDER_UNSUPPORTED_SERIES",
                    "PROVIDER_CAPABILITY_UNSUPPORTED", "PROVIDER_INVALID_SYMBOL", "MARKET_SYMBOL_MISSING",
                    "PROVIDER_QUOTE_UNAVAILABLE", "PROVIDER_EMPTY_RESPONSE"}
                unconfigured = {"PROVIDER_NOT_CONFIGURED", "PROVIDER_NOT_SUPPORTED"}
                failed = {"PROVIDER_RATE_LIMITED", "PROVIDER_AUTHENTICATION_FAILED", "PROVIDER_TIMEOUT",
                    "PROVIDER_UNAVAILABLE", "PROVIDER_PARTIAL_HISTORY", "PROVIDER_INVALID_RESPONSE",
                    "PROVIDER_CURRENCY_MISMATCH", "PROVIDER_IDENTITY_MISMATCH", "PROVIDER_REJECTED_REQUEST",
                    "MARKET_DATA_INGESTION_FAILED"}
                # Diagnostics from adapter exceptions may include remote content. Emit only known identifiers.
                code = exc.code if exc.code in unavailable | unconfigured | failed else "MARKET_DATA_INGESTION_FAILED"
                status = "not_configured" if code in unconfigured else "not_available" if code in unavailable else "failed"
                known_providers = {"alpha_vantage", "alphavantage", "fmp", "massive", "nse_mcp", "yfinance_personal"}
                price_step.update(status=status, run_id=exc.processing_run_id, error_code=code, retryable=exc.retryable,
                    provider=exc.provider if exc.provider in known_providers else None,
                    warnings=[f"Price refresh did not complete ({code}). Check the price Processing Run."])
            except Exception:
                db.rollback()
                price_step.update(status="failed", error_code="MARKET_DATA_INGESTION_FAILED",
                    retryable=None, run_id=None, provider=None, warnings=["Price refresh failed. Check Processing Runs."])
            progress(price_step)
        # Refresh suggestions once after all recoverable sources for this issuer settle.
        if attempt < len(RETRY_DELAYS) and any(_temporary(s) and s.get("company_id") in (None, company_id) for s in steps):
            continue
        try:
            draft = ValuationSetupDraftService.create_or_reopen(db, company_id, owner)
            draft = ValuationSetupDraftService.refresh(db, draft)
            draft_ids.append(draft.id)
            progress({"name": "Draft", "company_id": company_id, "status": "success", "draft_id": draft.id,
                "warnings": ["Review required. Saved models and financial review decisions were not changed."]})
        except Exception:
            db.rollback()
            progress({"name": "Draft", "company_id": company_id, "status": "failed",
                "warnings": ["Draft could not be refreshed. Existing saved models remain unchanged."]})
    failed = [s for s in steps if _temporary(s)]
    if failed and attempt < len(RETRY_DELAYS):
        after = max(int(datetime.now(UTC).timestamp()) + 1, previous_due or 0) + RETRY_DELAYS[attempt]
        history = list(meta.get("recovered_attempts", []))
        history.extend({key: s.get(key) for key in ("company_id", "run_id", "name", "error_code")} for s in failed)
        run.status = "queued"
        run.metadata_json = {**run.metadata_json, "automatic_retries": attempt + 1,
            "recovered_attempts": history, "retry_after_epoch": after,
            "automatic_retry_at": datetime.fromtimestamp(after, UTC).isoformat()}
        db.commit()
        return run
    warnings = [message for step in steps for message in step.get("warnings", [])]
    failures = sum(step["status"] in {"failed", "not_configured", "not_available", "no_data", "partial_success"} for step in steps)
    return complete_processing_run(db, run, fetched_count=len(targets), created_count=len(draft_ids),
        error_count=failures, errors=["Some source steps remain incomplete."] if failures else [],
        metadata_patch={"steps": steps, "draft_ids": draft_ids, "warnings": list(dict.fromkeys(warnings))})


def run_refresh_cycle(db: Session, *, now: datetime | None = None) -> dict:
    """Single local worker. PostgreSQL lock survives step commits and prevents replicas racing."""
    now = now or datetime.now(UTC)
    settings = get_settings()
    local = now.astimezone(ZoneInfo(ZONE))
    due = settings.valuation_refresh_enabled and local.weekday() in WEEKDAYS and local.time() >= LOCAL_TIME
    pending = select(ProcessingRun.id).where(ProcessingRun.run_type.in_((RUN_TYPE, earnings_monitor.RUN)),
        (_due_refresh(now) | (ProcessingRun.status == "running"))).exists()
    monitor = earnings_monitor.in_window(now)
    if monitor:
        pending = pending | earnings_monitor.active_schedules(now).exists()
    if due:
        owner = settings.valuation_refresh_owner_id
        day_key = local.date().isoformat()
        scheduled = _owned_runs(owner).where(ProcessingRun.metadata_json["scheduled_for"].as_string() == day_key)
        owner_exists = select(User.id).where(User.id == owner).exists()
        pending = pending | (owner_exists & ~scheduled.exists())
    # The common idle path needs one read and no worker lock. Under the lock,
    # repeat the authoritative checks so racing workers cannot claim a day twice.
    if not db.scalar(select(pending)):
        return {"processed": 0, "locked": False}
    engine = db.get_bind()
    lock_connection = None
    if engine.dialect.name == "postgresql":
        lock_connection = engine.connect()
        if not lock_connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_ID}):
            lock_connection.close()
            return {"processed": 0, "locked": True}
    try:
        # Under the exclusive worker lock, a previously running job means its
        # worker exited. Mark it failed explicitly; do not retry providers blindly.
        interrupted = db.scalars(select(ProcessingRun).where(ProcessingRun.run_type.in_((RUN_TYPE, earnings_monitor.RUN)),
            ProcessingRun.status == "running")).all()
        for run in interrupted:
            children = db.scalars(select(ProcessingRun).where(ProcessingRun.status == "running",
                ProcessingRun.metadata_json["parent_run_id"].as_integer() == run.id)).all()
            for child in children:
                fail_processing_run(db, child, error_type="worker_interrupted",
                    message="Source worker stopped before this attempt completed; retry explicitly.")
            fail_processing_run(db, run, error_type="worker_interrupted", message="Refresh worker stopped before completion; retry explicitly.")
        if due:
            existing = db.scalar(scheduled.limit(1))
            if existing is None and db.get(User, owner) is not None:
                db.add(ProcessingRun(run_type=RUN_TYPE, source_type="public_sources", started_at=now,
                    status="queued", metadata_json={"user_id": owner, "scheduled_for": day_key, "steps": []}))
                db.commit()
        if monitor:
            earnings_monitor.enqueue_automatic(db, now)
        queued = db.scalars(select(ProcessingRun).where(ProcessingRun.run_type.in_((RUN_TYPE, earnings_monitor.RUN)),
            _due_refresh(now)).order_by(ProcessingRun.id).limit(5)).all()
        for run in queued:
            try:
                if run.run_type == earnings_monitor.RUN:
                    earnings_monitor.execute(db, run, now)
                else:
                    execute_refresh(db, run)
            except Exception:
                db.rollback()
                fail_processing_run(db, run, error_type="refresh_failed", message="Refresh did not complete. Review Processing Runs before retrying.")
        return {"processed": len(queued), "locked": False}
    finally:
        if lock_connection is not None:
            lock_connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK_ID})
            lock_connection.close()
