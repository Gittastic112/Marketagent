from datetime import UTC, datetime, timedelta

import pytest

from app.models import ProcessingRun
from app.services import fred_revision_review, review_queue


class ReviewClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 15, tzinfo=UTC)


@pytest.fixture
def reviewed_runs(db, monkeypatch):
    monkeypatch.setattr(fred_revision_review, "datetime", ReviewClock)
    monkeypatch.setattr(review_queue, "datetime", ReviewClock)
    owner = "admin_user_id_fallback"
    start = datetime(2026, 12, 10, 12, tzinfo=UTC)
    parent = ProcessingRun(run_type="valuation_source_refresh", source_type="public_sources",
        status="partial_success", started_at=start, finished_at=start + timedelta(hours=1),
        metadata_json={"user_id": owner}, error_count=1)
    db.add(parent)
    db.flush()
    old = {"observation_date": "2025-01-10", "stored_observation_id": 187,
           "retained_value": -0.493, "incoming_value": -0.496, "retained_basis": "stored_observation",
           "reported_realtime_start": "2026-12-09", "reported_realtime_end": "2026-12-09"}
    def ingest(minute, rows, status="partial_success"):
        t = start + timedelta(minutes=minute)
        errors = [fred_revision_review.REVISION_ERROR] * len(rows)
        run = ProcessingRun(run_type="fred_ingestion", source_type="macro", status=status,
            started_at=t, finished_at=t + timedelta(seconds=1), fetched_count=len(rows), error_count=len(rows),
            error_details_json={"errors": errors} if errors else None,
            metadata_json={"user_id": owner, "parent_run_id": parent.id, "series_id": "NFCI",
                "source_url": "https://fred.stlouisfed.org/series/NFCI",
                "revision_evidence": {"total_count": len(rows), "observations": rows, "truncated": False}})
        db.add(run)
        db.flush()
        return run
    reviewed = ingest(1, [old])
    changed = ingest(2, [{**old, "incoming_value": -0.501}])
    ingest(3, [], status="success")
    parent.metadata_json = {**parent.metadata_json, "steps": [
        {"name":"FRED NFCI", "run_id":reviewed.id, "status":"partial_success"}]}
    db.commit()
    return parent, reviewed, changed


def test_reviewed_run_history_and_refresh_show_current_disposition(client, db, reviewed_runs):
    parent, reviewed, changed = reviewed_runs
    runs = {r["id"]: r for r in client.get("/processing-runs").json()["data"]}
    assert runs[reviewed.id]["revision_review"]["reviewed_count"] == 1
    assert runs[changed.id]["revision_review"]["pending_count"] == 1
    assert runs[reviewed.id]["status"] == "partial_success" and runs[reviewed.id]["error_count"] == 1
    response = client.get(f"/valuation-source-refresh/{parent.id}").json()["data"]
    assert response["status"] == "partial_success"
    assert response["steps"][0]["revision_review"]["pending_count"] == 0
    db.expire_all()
    assert "revision_review" not in db.get(ProcessingRun, parent.id).metadata_json["steps"][0]


def test_queue_keeps_a_changed_value_after_a_later_success(client, reviewed_runs):
    _, reviewed, changed = reviewed_runs
    response = client.get("/review-queue?state=waiting_for_source").json()["data"]
    ids = [row["record_id"] for row in response["items"]]
    assert ids == [changed.id] and reviewed.id not in ids
    assert response["total"] == response["counts"]["waiting_for_source"] == 1


def test_missing_receipts_are_distinct_from_changed_values_even_after_success(db, reviewed_runs):
    from app.services.release_status import revision_holds
    parent, reviewed, changed = reviewed_runs
    now = ReviewClock.now()
    owner = "admin_user_id_fallback"
    open_row, = revision_holds(db, owner, now)["rows"]
    assert open_row["id"] == changed.id and open_row["evidence_state"] == "different"
    assert not revision_holds(db,"other",now)["rows"]
    assert not revision_holds(db,owner,datetime(2026,12,1,tzinfo=UTC))["rows"]
    changed.metadata_json = {k:v for k,v in changed.metadata_json.items() if k!="revision_evidence"}
    db.commit()
    report = revision_holds(db, owner, now)
    assert report["pending"] == 1 and report["rows"][0]["evidence_state"] == "missing"
    assert report["rows"][0]["unavailable"] == 1 and report["rows"][0]["later_success"]
    assert "incoming_value" not in repr(report)
    assert changed.status == "partial_success" and not db.dirty
