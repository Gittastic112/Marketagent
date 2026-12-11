"""Source-worker liveness. The API only reads the timestamp written by a worker."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.source_job import SourceWorkerHeartbeat
from app.schemas.source_jobs import SourceWorkerStatus

ROLE = "valuation-source"
HEARTBEAT_SECONDS = 30
STALE_AFTER_SECONDS = 90


def mark_worker_seen(db: Session, *, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    stmt = insert(SourceWorkerHeartbeat).values(worker_role=ROLE, last_seen_at=now)
    db.execute(stmt.on_conflict_do_update(index_elements=["worker_role"],
               set_={"last_seen_at": now},
               where=SourceWorkerHeartbeat.last_seen_at <= now - timedelta(seconds=HEARTBEAT_SECONDS)))
    db.commit()


def get_worker_status(db: Session, *, now: datetime | None = None) -> SourceWorkerStatus:
    now = now or datetime.now(UTC)
    seen = db.scalar(select(SourceWorkerHeartbeat.last_seen_at).where(SourceWorkerHeartbeat.worker_role == ROLE))
    if seen is None:
        status = "never_seen"
    else:
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=UTC)
        status = "stale" if now - seen >= timedelta(seconds=STALE_AFTER_SECONDS) else "recent"
    return SourceWorkerStatus(status=status, last_seen_at=seen, checked_at=now, stale_after_seconds=STALE_AFTER_SECONDS)
