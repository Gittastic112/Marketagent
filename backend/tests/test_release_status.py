from datetime import UTC, datetime, timedelta

from app.models import Company, ProcessingRun, ValuationModel
from app.services.market_data.source_worker_status import mark_worker_seen
from app.services.release_status import RELEASE, release_status
from app.services.valuation_source_refresh import RUN_TYPE


def test_signed_in_release_requires_saved_item_workers_and_head(db,client):
    from sqlalchemy import text
    from app.services.runtime_readiness import EXPECTED_MIGRATION_HEAD
    now=datetime.now(UTC)
    user="admin_user_id_fallback"
    report=release_status(db,user,now)
    assert not report["ready"] and not report["saved"]
    db.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
    db.execute(text("INSERT INTO alembic_version VALUES (:h)"),{"h":EXPECTED_MIGRATION_HEAD})
    co=Company(ticker="ABC",name="Mock Data")
    db.add(co)
    db.flush()
    db.add(ValuationModel(company_id=co.id,name="Do not show private title",user_id=user))
    db.commit()
    for role in ("valuation-source","daily-brief"):
        mark_worker_seen(db,now=now,role=role)
    result=client.get("/operations/release")
    assert result.status_code==200
    body=result.json()["data"]
    assert body["ready"] and body["release"]==RELEASE
    assert "private title" not in result.text
    assert not release_status(db,"other",now)["saved"]
    assert not release_status(db,user,now+timedelta(minutes=6))["ready"]


def test_deadlines_staleness_and_scoped_retry(db):
    now=datetime.now(UTC)
    user="admin_user_id_fallback"
    co=Company(ticker="ABC",name="Mock Data")
    db.add(co)
    db.flush()
    for state,mins in [("success",3600),("running",12),("partial_success",1)]:
        db.add(ProcessingRun(company_id=co.id,source_type="public_sources",run_type=RUN_TYPE,
            status=state,started_at=now-timedelta(minutes=mins),finished_at=None if state=="running" else now-timedelta(minutes=mins),
            metadata_json=dict(user_id=user,steps=[dict(name="Prices",status="failed",company_id=co.id,retryable=True)])))
    db.commit()
    from app.services.release_status import jobs
    items=jobs(db,user,now,False)
    assert {i["state"] for i in items}=={"stalled","partial","stale"}
    assert items[0]["retry"]==["Prices","Draft"]
    assert not jobs(db,"other",now,False)


def test_old_schema_does_not_query_unavailable_worker_columns(db):
    from sqlalchemy import text
    db.execute(text("ALTER TABLE source_worker_heartbeats DROP COLUMN release_id"))
    report = release_status(db, "admin_user_id_fallback")
    assert not report["ready"] and not report["schema"]
    assert report["jobs"] == [] and not report["saved"] and not report["workers"]


def test_backoff_uses_its_real_deadline_and_disabled_workers_are_visible(db):
    from app.services.release_status import jobs
    now = datetime.now(UTC)
    owner = "admin_user_id_fallback"
    due = now + timedelta(minutes=6)
    db.add(ProcessingRun(run_type=RUN_TYPE, source_type="public_sources", status="queued",
        started_at=now-timedelta(minutes=17), metadata_json={"user_id":owner, "retry_after_epoch":int(due.timestamp()),
        "automatic_retries":1, "private_comment":"never serialized"}))
    db.commit()
    row, = jobs(db, owner, now, True)
    assert row["state"] == "waiting_retry" and row["next_attempt"] == due.replace(microsecond=0)
    assert row["deadline"] == row["next_attempt"] + timedelta(minutes=10)
    assert "never serialized" not in repr(row)
    assert jobs(db, owner, now, False)[0]["state"] == "stalled"
    assert jobs(db, owner, due+timedelta(seconds=30), True)[0]["state"] == "queued"
    assert jobs(db, owner, due+timedelta(minutes=11), True)[0]["state"] == "stalled"


def test_completed_and_cancelled_runs_have_no_retry_budget(db):
    from app.services.release_status import jobs
    now = datetime.now(UTC)
    for state in ("cancelled","success"):
        db.add(ProcessingRun(run_type=RUN_TYPE, source_type="public_sources", status=state, started_at=now,
            finished_at=now,metadata_json={"user_id":"admin_user_id_fallback"}))
    db.commit()
    assert all(r["remaining"]==0 for r in jobs(db, "admin_user_id_fallback", now, True))
