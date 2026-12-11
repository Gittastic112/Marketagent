from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import math
import re
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.macro import MacroObservation, MacroSeries
from app.providers.fred_provider import FredProvider
from app.services.fred_revision_review import REVISION_ERROR, reviewed_pair


FRED_SERIES_ID_PATTERN = re.compile(r"^[A-Z0-9_.-]{1,50}$")
MAX_REVISION_EVIDENCE_ROWS = 100


class FredRevisionEvidence(TypedDict):
    total_count: int
    truncated: bool
    observations: list[dict[str, str | int | float | None]]


@dataclass(frozen=True)
class FredIngestionResult:
    series_id: str
    macro_series_id: int
    source_url: str
    fetched_count: int
    created_count: int
    skipped_duplicate_count: int
    skipped_missing_count: int
    error_count: int
    errors: tuple[str, ...]
    revision_evidence: FredRevisionEvidence
    reviewed_revision_count: int = 0


def normalize_fred_series_id(series_id: str) -> str:
    normalized = series_id.strip().upper()
    if not FRED_SERIES_ID_PATTERN.fullmatch(normalized):
        raise ValueError(
            "FRED series ID must contain only letters, numbers, dot, dash, or underscore."
        )
    return normalized


def fred_series_url(series_id: str) -> str:
    return f"https://fred.stlouisfed.org/series/{series_id}"


def _reported_realtime_date(value: object) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return None


def ingest_fred_series(
    db: Session,
    series_id: str,
    api_key: str | None = None,
) -> FredIngestionResult:
    """Fetch one FRED series and persist valid, previously unseen observations."""
    normalized_id = normalize_fred_series_id(series_id)
    provider = FredProvider(api_key=api_key)
    series_info = provider.fetch_series_info(normalized_id)
    provider_series_id = normalize_fred_series_id(str(series_info.get("id") or ""))
    if provider_series_id != normalized_id:
        raise ValueError("FRED returned metadata for a different series.")

    observations = provider.fetch_observations(normalized_id)
    if not isinstance(observations, list):
        raise RuntimeError("FRED observations response was not a list.")
    series = db.scalar(select(MacroSeries).where(MacroSeries.name == normalized_id))
    source_url = fred_series_url(normalized_id)
    if series is not None and (series.provider_name != "FRED" or series.source_url != source_url):
        raise ValueError("An existing non-FRED series cannot be relabelled as FRED evidence.")
    if series is None:
        series = MacroSeries(name=normalized_id)
        db.add(series)
    series.description = series_info.get("title")
    series.units = series_info.get("units_short")
    series.frequency = series_info.get("frequency_short")
    series.provider_name = provider.provider_name
    series.source_url = source_url
    db.flush()

    stored = select(MacroObservation.date_recorded, MacroObservation.id, MacroObservation.value).where(
        MacroObservation.series_id == series.id
    )
    # A missing ID marks a date first encountered during this response.
    retained: dict[date, tuple[int | None, float]] = {
        day: (row_id, value) for day, row_id, value in db.execute(stored)
    }
    created_count = 0
    duplicate_count = 0
    missing_count = 0
    errors: list[str] = []
    revision_count = 0
    revisions: list[dict[str, str | int | float | None]] = []
    reviewed_ids: set[int] = set()

    for observation in observations:
        if not isinstance(observation, dict):
            errors.append("FRED_OBSERVATION_INVALID")
            continue
        raw_value = observation.get("value")
        if raw_value is None or raw_value == "" or raw_value == ".":
            missing_count += 1
            continue
        try:
            recorded_date = datetime.strptime(
                str(observation.get("date")), "%Y-%m-%d"
            ).date()
            numeric_value = float(raw_value)
            if not math.isfinite(numeric_value) or recorded_date > date.today() or isinstance(raw_value, bool):
                raise ValueError("non-finite observation")
        except (TypeError, ValueError):
            errors.append("FRED_OBSERVATION_INVALID")
            continue
        if recorded_date in retained:
            row_id, retained_value = retained[recorded_date]
            exact = Decimal(str(raw_value))
            if Decimal(str(retained_value)) != exact:
                revision_count += 1
                # Keep a precision change visible even when float parsing would reproduce a reviewed value.
                pair = {
                    "observation_date": recorded_date.isoformat(),
                    "retained_basis": "stored_observation" if row_id is not None else "earlier_in_response",
                    "stored_observation_id": row_id,
                    "retained_value": retained_value if math.isfinite(retained_value) else str(retained_value),
                    "incoming_value": numeric_value if exact == Decimal(str(numeric_value)) else str(raw_value),
                    "reported_realtime_start": _reported_realtime_date(observation.get("realtime_start")),
                    "reported_realtime_end": _reported_realtime_date(observation.get("realtime_end")),
                }
                if (len(revisions) < MAX_REVISION_EVIDENCE_ROWS and row_id is not None and row_id not in reviewed_ids
                        and reviewed_pair(normalized_id, pair)):
                    reviewed_ids.add(row_id)
                else:
                    errors.append(REVISION_ERROR)
                if len(revisions) < MAX_REVISION_EVIDENCE_ROWS:
                    revisions.append(pair)
                continue
            duplicate_count += 1
            continue
        db.add(
            MacroObservation(
                series_id=series.id,
                date_recorded=recorded_date,
                value=numeric_value,
            )
        )
        retained[recorded_date] = (None, numeric_value)
        created_count += 1

    db.commit()
    return FredIngestionResult(
        series_id=normalized_id,
        macro_series_id=series.id,
        source_url=source_url,
        fetched_count=len(observations),
        created_count=created_count,
        skipped_duplicate_count=duplicate_count,
        skipped_missing_count=missing_count,
        error_count=len(errors),
        errors=tuple(errors),
        revision_evidence={"total_count": revision_count, "truncated": revision_count > len(revisions),
                           "observations": revisions},
        reviewed_revision_count=len(reviewed_ids),
    )
