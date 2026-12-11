from datetime import UTC, datetime

import pytest
from sqlalchemy import event

from app.core.config import get_settings
from app.models import ProcessingRun
from app.services import valuation_source_refresh as refresh


@pytest.mark.parametrize("when,scheduled", [
    (datetime(2026, 12, 6, 14, tzinfo=UTC), False),
    (datetime(2026, 12, 7, 14, tzinfo=UTC), True),
])
def test_idle_cycle_uses_one_read(db, monkeypatch, when, scheduled):
    owner = "admin_user_id_fallback"
    monkeypatch.setenv("VALUATION_REFRESH_ENABLED", "true")
    monkeypatch.setenv("VALUATION_REFRESH_OWNER_ID", owner)
    get_settings.cache_clear()
    if scheduled:
        db.add(ProcessingRun(run_type=refresh.RUN_TYPE, status="success", started_at=when,
            metadata_json={"user_id": owner, "scheduled_for": "2026-12-07"}))
        db.commit()
    queries = []
    def count_read(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)
    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", count_read)
    try:
        assert refresh.run_refresh_cycle(db, now=when)["processed"] == 0
        assert len(queries) == 1
    finally:
        event.remove(engine, "before_cursor_execute", count_read)


@pytest.mark.parametrize("received,duplicates,missing,errors,expected", [
    (0, 0, 0, 0, "no_data"),
    (2, 0, 2, 0, "no_data"),
    (2, 2, 0, 0, "success"),
    (2, 1, 0, 1, "partial_success"),
])
def test_parent_step_matches_actual_macro_child(db, received, duplicates, missing, errors, expected):
    run = ProcessingRun(run_type=refresh.RUN_TYPE, status="running", started_at=datetime.now(UTC),
                        metadata_json={"user_id": "admin_user_id_fallback"})
    db.add(run)
    db.commit()
    def result():
        return {"fetched_count": received, "created_count": 0, "skipped_duplicate_count": duplicates,
                "skipped_missing_count": missing, "error_count": errors, "errors": ["invalid"] if errors else []}
    step = refresh._source_step(db, run, "FRED NFCI", result, run_type="fred_ingestion")
    assert step["status"] == expected
    assert db.get(ProcessingRun, step["run_id"]).status == expected


def test_empty_universe_records_failure_before_any_provider_call(db, monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "fixture")
    get_settings.cache_clear()
    monkeypatch.setattr(refresh, "ingest_fred_series", lambda *a, **k: pytest.fail("Empty universe called FRED"))
    run = ProcessingRun(run_type=refresh.RUN_TYPE, status="queued", started_at=datetime.now(UTC),
                        metadata_json={"user_id": "admin_user_id_fallback", "scheduled_for": "2026-12-07"})
    db.add(run)
    db.commit()
    result = refresh.execute_refresh(db, run)
    assert result.status == "failed"
    assert result.error_details_json["error_type"] == "empty_refresh_universe"
    assert result.metadata_json["target_companies"] == []
