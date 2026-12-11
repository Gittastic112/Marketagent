from copy import deepcopy
from datetime import UTC, date, datetime
import hashlib
import json
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.models import MacroObservation, MacroSeries, ProcessingRun
from app.providers.fred_provider import FredProvider
from app.services.fred_revision_review import REVIEW_PATH, REVISION_ERROR, review_for_run
from app.services.macro_ingestion import ingest_fred_series
from app.services.valuation_source_refresh import _source_step


REVIEW = json.loads(REVIEW_PATH.read_text())
AFTER = datetime(2026, 12, 11, tzinfo=UTC)


def evidence(row):
    record_id, day, old, new, _ = row
    return {"stored_observation_id": record_id, "observation_date": day, "retained_value": float(old),
            "incoming_value": float(new), "retained_basis": "stored_observation",
            "reported_realtime_start": "2026-12-09", "reported_realtime_end": "2026-12-09"}


def receipt(rows):
    return ProcessingRun(run_type="fred_ingestion", source_type="macro", finished_at=AFTER,
        status="partial_success", error_count=len(rows), error_details_json={"errors": [REVISION_ERROR] * len(rows)},
        metadata_json={"series_id": "NFCI", "source_url": REVIEW["source_url"],
                       "revision_evidence": {"total_count": len(rows), "truncated": False, "observations": rows}})


def classify(run):
    return review_for_run(run, as_of=AFTER)


def test_versioned_review_matches_original_receipt():
    path = Path(__file__).resolve().parents[2] / REVIEW["receipt"]
    if not path.is_file():
        pytest.skip("Original review receipt is outside the backend build context")
    source = json.loads(path.read_bytes())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == REVIEW["receipt_sha256"]
    assert [[r[1], r[0], r[4], r[7], r[6]] for r in source["observations"]] == REVIEW["observations"]


def test_all_reviewed_exactly_once_and_historical_run_is_immutable():
    run = receipt(list(map(evidence, REVIEW["observations"])))
    original = deepcopy(run.metadata_json)
    review = classify(run)
    assert (review["reviewed_count"], review["pending_count"], review["clears_pending"]) == (92, 0, True)
    assert run.status == "partial_success" and run.error_count == 92 and run.metadata_json == original
    assert review_for_run(run, as_of=datetime(2026, 12, 9, tzinfo=UTC)) is None


@pytest.mark.parametrize("change", [
    {"incoming_value": -0.987}, {"retained_value": None}, {"stored_observation_id": 99999},
    {"observation_date": "2027-01-01"}, {"retained_basis": "earlier_in_response"},
    {"reported_realtime_start": None}, {"reported_realtime_start": "2024-01-01"},
])
def test_changed_or_unverifiable_rows_remain_pending(change):
    first, second = map(evidence, REVIEW["observations"][:2])
    run = receipt([first, {**second, **change}])
    review = classify(run)
    assert review["status"] == "partially_reviewed"
    assert (review["reviewed_count"], review["pending_count"], review["clears_pending"]) == (1, 1, False)


def test_incomplete_legacy_other_source_and_other_failure():
    pair = evidence(REVIEW["observations"][0])
    run = receipt([pair, pair])
    assert classify(run)["pending_count"] == 1
    run.metadata_json["revision_evidence"].update(observations=[pair], truncated=True)
    assert classify(run)["pending_count"] == 1
    run.metadata_json["revision_evidence"]["truncated"] = False
    assert classify(run)["reviewed_count"] == 0
    del run.metadata_json["revision_evidence"]
    assert classify(run)["pending_count"] == 2
    run = receipt([pair])
    run.error_count += 1
    run.error_details_json["errors"].append("FRED_OBSERVATION_INVALID")
    assert classify(run)["reviewed_count"] == 1 and not classify(run)["clears_pending"]
    run.metadata_json["source_url"] = "https://example.com"
    assert classify(run) is None
    run.metadata_json.update(source_url=REVIEW["source_url"], series_id="DGS10")
    assert classify(run) is None


@pytest.mark.parametrize("entry", ["manual", "worker"])
def test_repeated_review_then_new_revision_via_ingestion(entry, db, client, monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "mock-intercepted")
    get_settings.cache_clear()
    issuance = "2026-12-11"
    row_id, day, original, reviewed, _ = REVIEW["observations"][0]
    series = MacroSeries(name="NFCI", provider_name="FRED", source_url=REVIEW["source_url"])
    db.add(series)
    db.flush()
    db.add(MacroObservation(id=row_id, series_id=series.id, date_recorded=date.fromisoformat(day), value=float(original)))
    db.commit()
    response = [{"date": day, "value": reviewed, "realtime_start": issuance, "realtime_end": issuance}]
    monkeypatch.setattr(FredProvider, "fetch_series_info", lambda *args: {"id": "NFCI", "units_short": "Index"})
    monkeypatch.setattr(FredProvider, "fetch_observations", lambda *args: response)

    def collect():
        if entry == "manual":
            req = client.post("/ingest/fred-series", json={"series_id": "NFCI"})
            assert req.status_code == 201
            return db.get(ProcessingRun, req.json()["data"]["processing_run_id"])
        parent = ProcessingRun(run_type="valuation_source_refresh", status="running", started_at=AFTER, metadata_json={})
        db.add(parent)
        db.commit()
        step = _source_step(db, parent, "FRED NFCI", lambda: ingest_fred_series(db, "NFCI"),
                            run_type="fred_ingestion", metadata={"series_id": "NFCI"})
        return db.get(ProcessingRun, step["run_id"])

    repeat = collect()
    assert repeat.status == "success" and repeat.error_count == 0
    assert repeat.metadata_json["reviewed_revision_count"] == 1 and classify(repeat)["clears_pending"]
    assert repeat.skipped_duplicate_count == repeat.created_count == 0
    response.append({**response[0], "value": reviewed + "00000000000000000001"})
    mixed = collect()
    assert mixed.status == "partial_success" and mixed.error_count == 1
    assert mixed.error_details_json == {"errors": [REVISION_ERROR]}
    assert classify(mixed)["pending_count"] == 1 and not classify(mixed)["clears_pending"]
    assert db.get(MacroObservation, row_id).value == float(original)
