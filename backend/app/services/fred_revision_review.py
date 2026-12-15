"""Apply the dated NFCI review to individual conflicts without rewriting run history."""
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from functools import cache
import json
from pathlib import Path

from app.models import ProcessingRun


REVISION_ERROR = "FRED_OBSERVATION_REVISION_REQUIRES_REVIEW"
REVIEW_PATH = Path(__file__).with_name("reviewed_nfci_revisions.json")


@cache
def _review():
    record = json.loads(REVIEW_PATH.read_text(encoding="utf-8"))
    pairs = {
        row_id: (day, Decimal(retained), Decimal(incoming), interval_start)
        for row_id, day, retained, incoming, interval_start in record["observations"]
    }
    return record, pairs


def reviewed_pair(series_id: str, pair: dict) -> bool:
    record, pairs = _review()
    row_id = pair.get("stored_observation_id")
    if (series_id != record["series_id"] or pair.get("retained_basis") != "stored_observation"
            or type(row_id) is not int or row_id not in pairs):
        return False
    day, retained, incoming, interval_start = pairs[row_id]
    try:
        # FRED's ordinary real-time bounds may advance on a repeat of the same values.
        start = date.fromisoformat(pair["reported_realtime_start"])
        end = date.fromisoformat(pair["reported_realtime_end"])
        return (pair.get("observation_date") == day and date.fromisoformat(interval_start) <= start <= end
                and Decimal(str(pair["retained_value"])) == retained
                and Decimal(str(pair["incoming_value"])) == incoming)
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return False


def review_for_run(run: ProcessingRun, *, as_of: datetime | None = None) -> dict | None:
    """Current adjudication for a completed receipt. Unknown rows and other errors stay actionable."""
    if run.run_type != "fred_ingestion" or run.source_type != "macro" or not run.finished_at:
        return None
    meta = run.metadata_json if isinstance(run.metadata_json, dict) else {}
    record, _ = _review()
    if (meta.get("series_id") != record["series_id"] or meta.get("source_url") != record["source_url"]
            or meta.get("is_mock")):
        return None
    details = run.error_details_json if isinstance(run.error_details_json, dict) else {}
    errors = details.get("errors", [])
    valid_errors = (run.error_details_json is None or isinstance(run.error_details_json, dict)) and isinstance(errors, list)
    errors = errors if isinstance(errors, list) else []
    flagged = errors.count(REVISION_ERROR)
    evidence = meta.get("revision_evidence")
    evidence = evidence if isinstance(evidence, dict) else {}
    count = evidence.get("total_count")
    rows = evidence.get("observations")
    recorded_reviewed = meta.get("reviewed_revision_count", 0)
    if type(recorded_reviewed) is not int or recorded_reviewed < 0:
        recorded_reviewed = 0
    total = max(count if type(count) is int else 0, flagged + recorded_reviewed)
    if total == 0:
        return None
    inspected: set[int] = set()
    reviewed_time = datetime.fromisoformat(record["reviewed_at"])
    cutoff = as_of or datetime.now(UTC)
    if cutoff.tzinfo is None:
        cutoff = cutoff.replace(tzinfo=UTC)
    if cutoff < reviewed_time:
        return None
    consistent = (type(count) is int and count == flagged + recorded_reviewed and isinstance(rows, list)
                  and len(rows) <= count and evidence.get("truncated") is (len(rows) < count))
    if consistent:
        for row in rows:
            if isinstance(row, dict) and reviewed_pair(meta["series_id"], row):
                inspected.add(row["stored_observation_id"])
    reviewed = len(inspected)
    pending = total - reviewed
    available = len(rows) if consistent else 0
    evidence_state = ("missing" if not evidence or not rows else "inconsistent" if not consistent
                      else "incomplete" if available < total else "different" if pending else "matched")
    return {
        "evidence_state": evidence_state, "unavailable": total - available,
        "series_id": record["series_id"],
        "status": "reviewed" if not pending else "partially_reviewed" if reviewed else "pending",
        "total_count": total,
        "reviewed_count": reviewed,
        "pending_count": pending,
        "clears_pending": (not pending and valid_errors and (run.status in {"success", "completed"} or (
                               run.status in {"partial_success", "failed"} and flagged > 0))
                           and run.error_count == flagged == len(errors)
                           and (not details or set(details) == {"errors"})),
        "reviewed_at": record["reviewed_at"],
        "vintage_date": record["vintage_date"],
        "evidence_path": record["receipt"],
    }
