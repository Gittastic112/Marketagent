"""Signed-in route, schema, worker and job checks. Never expose provider payloads."""
from datetime import UTC, datetime, timedelta
from time import perf_counter

from sqlalchemy import select

from app.core.request_context import get_request_id
from app.models import ProcessingRun, ValuationModel
from app.models.daily_brief_schedule import DailyBriefSchedule
from app.models.source_job import SourceJob, SourceWorkerHeartbeat
from app.services.market_data.source_jobs import MAX_ATTEMPTS, MAX_FINALIZATION_ATTEMPTS
from app.services.market_data.source_worker_status import RELEASE, ROLE, STALE_AFTER_SECONDS
from app.services.fred_revision_review import review_for_run
from app.services.processing_run_visibility import visible_processing_run_filter
from app.services.runtime_readiness import EXPECTED_MIGRATION_HEAD, check_runtime_readiness
from app.services.valuation_source_refresh import RUN_TYPE, RETRY_DELAYS, retry_steps


def utc(value):
    return value.astimezone(UTC) if value and value.tzinfo else value.replace(tzinfo=UTC) if value else None


def job_state(status,started,finished,deadline,now,worker,lease=None):
    if status in ("failed","cancelled"):
        return status
    if status in ("partial_success","partial"):
        return "partial"
    if status in ("success","succeeded","no_data"):
        if status=="no_data":
            return "no_data"
        return "stale" if not finished or now-finished>=timedelta(hours=36) else "completed"
    if lease and lease<=now or now>=deadline or (not worker and now-started>timedelta(seconds=90)):
        return "stalled"
    if now-started>timedelta(minutes=2):
        return "slow"
    return status


def revision_holds(db, user, now):
    """Keep unresolved revisions separate from transport health and from completed later requests."""
    query = select(ProcessingRun).where(
        visible_processing_run_filter(user), ProcessingRun.run_type=="fred_ingestion",
        ProcessingRun.source_type=="macro", ProcessingRun.metadata_json["series_id"].as_string()=="NFCI",
        ProcessingRun.finished_at<=now, ProcessingRun.started_at<=ProcessingRun.finished_at
    ).order_by(ProcessingRun.finished_at.desc(),ProcessingRun.id.desc())
    successes = {}
    items = []
    for run in db.scalars(query):
        meta = run.metadata_json or {}
        if (meta.get("is_mock") or not isinstance(meta.get("source_url"), str)
                or not isinstance(meta.get("user_id"), (str, type(None)))):
            continue
        # A success only describes connectivity to the same series. It cannot clear an earlier revision.
        scope = (run.source_id, meta.get("user_id"), meta.get("source_url"), bool(meta.get("parent_run_id")))
        if run.status in ("success","completed") and not run.error_count:
            successes.setdefault(scope,utc(run.started_at))
        review = review_for_run(run,as_of=now)
        if review and review["pending_count"]:
            newer = successes.get(scope)
            items.append(dict(id=run.id,series="NFCI",finished=utc(run.finished_at),
                pending=review["pending_count"],unavailable=review["unavailable"],
                evidence_state=review["evidence_state"],later_success=newer if newer and newer>utc(run.finished_at) else None))
    return dict(total=len(items),pending=sum(row["pending"] for row in items),rows=items[:10])


def jobs(db,user,now,worker):
    rows=[]
    known=set()
    types=(RUN_TYPE,"quarterly_earnings")
    runs=db.scalars(select(ProcessingRun).where(ProcessingRun.run_type.in_(types),
        ProcessingRun.metadata_json["user_id"].as_string()==user)
        .order_by(ProcessingRun.id.desc()).limit(80)).all()
    for run in runs:
        meta=run.metadata_json or {}
        key=(run.run_type,run.company_id)
        start,end=utc(run.started_at),utc(run.finished_at)
        timestamp=meta.get("retry_after_epoch")
        scheduled=(datetime.fromtimestamp(timestamp,UTC) if run.status=="queued" and run.run_type==RUN_TYPE
                   and type(timestamp) is int and 0 < timestamp < 253402214400 else None)
        effective=max(start,scheduled) if scheduled else start
        deadline=effective+timedelta(minutes=10)
        state=job_state(run.status,effective,end,deadline,now,worker)
        if scheduled and scheduled>now:
            state="waiting_retry" if worker else "stalled"
        retry=retry_steps(run,run.company_id) if run.run_type==RUN_TYPE and key not in known else []
        retry=[s for s in retry if s in ("FRED DGS10","FRED NFCI","SEC annual filings","SEC annual facts","Prices","Draft")]
        known.add(key)
        success=next((utc(r.finished_at) for r in runs if r.run_type==run.run_type and r.company_id==run.company_id
                      and r.finished_at and r.status=="success"),None)
        rows.append(dict(id=run.id,company_id=run.company_id,source="Valuation" if run.run_type==RUN_TYPE else "SEC earnings",
            state=state,deadline=deadline,last_success=success,next_attempt=scheduled,
            remaining=max(0,len(RETRY_DELAYS)-meta.get("automatic_retries",0)) if run.run_type==RUN_TYPE and run.status in ("running","queued") else 0,
            lease=None,retry=retry,failed=run.error_count))
    lookups=list(db.scalars(select(SourceJob).where(SourceJob.user_id==user).order_by(SourceJob.id.desc()).limit(20)))
    for job in lookups:
        start,end,lease=utc(job.submitted_at),utc(job.finished_at),utc(job.lease_expires_at)
        checkpoint=job.checkpoint_document_id is not None
        attempts=job.finalization_attempts if checkpoint else job.attempt_count
        maximum=MAX_FINALIZATION_ATTEMPTS if checkpoint else MAX_ATTEMPTS
        deadline=start+timedelta(minutes=10)
        last=next((utc(j.finished_at) for j in lookups if j.status=="succeeded" and j.request_hash==job.request_hash),None)
        rows.append(dict(id=job.processing_run_id,company_id=None,source="OpenFIGI",
            state=job_state(job.status,start,end,deadline,now,worker,lease),deadline=deadline,last_success=last,
            remaining=max(0,maximum-attempts) if not end else 0,lease=lease,retry=[],failed=int(bool(job.last_error_code))))
    return sorted(rows,key=lambda r:r["id"],reverse=True)[:20]


def release_status(db,user,now=None):
    now=now or datetime.now(UTC)
    start=perf_counter()
    readiness=check_runtime_readiness(db)
    schema=readiness["status"]=="ready"
    if not schema:
        # An older revision can lack entire tables or columns. Do not query through its ORM.
        return dict(checked_at=now, release=RELEASE, head=EXPECTED_MIGRATION_HEAD, schema=False,
                    ready=False, saved=None, workers=[], brief_schedule="unknown", jobs=[],
                    support_id=get_request_id(), elapsed_ms=round(1000*(perf_counter()-start), 1))
    item=db.execute(select(ValuationModel.id,ValuationModel.company_id).where(ValuationModel.user_id==user)
                    .order_by(ValuationModel.id).limit(1)).first()
    marks={r.worker_role:r for r in db.scalars(select(SourceWorkerHeartbeat))}
    workers=[]
    for role,threshold in ((ROLE,STALE_AFTER_SECONDS),("daily-brief",180)):
        mark=marks.get(role)
        seen=utc(mark.last_seen_at) if mark else None
        state=("never_seen" if not mark else "mismatch" if mark.release_id!=RELEASE else "stale" if
               not 0<=(now-seen).total_seconds()<threshold else "current")
        workers.append(dict(role=role,status=state,last_seen=seen,release=mark.release_id if mark else None))
    enabled=db.scalar(select(DailyBriefSchedule.enabled).where(DailyBriefSchedule.user_id==user))
    return dict(checked_at=now,release=RELEASE,head=EXPECTED_MIGRATION_HEAD,schema=schema,
                ready=bool(schema and item and all(r["status"]=="current" for r in workers)),
                saved=dict(model=item.id,company=item.company_id) if item else None,workers=workers,
                brief_schedule="enabled" if enabled else "disabled" if enabled is False else "not_configured",
                jobs=jobs(db,user,now,workers[0]["status"]=="current"),recovery=revision_holds(db,user,now),
                support_id=get_request_id(),elapsed_ms=round(1000*(perf_counter()-start),1))
