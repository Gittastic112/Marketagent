"""Resolve a reviewed observation vintage before filtering by symbol or effective date."""
from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.identity_history import IdentityHistoryRecord, IdentityHistoryResult, IdentityIdentifier, Resolution


class ReviewedIdentityCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    version: str = Field(min_length=1)
    reviewed_on: date
    coverage_note: str = Field(min_length=1)
    records: tuple[IdentityHistoryRecord, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_versions(self):
        observations = set()
        for record in self.records:
            key = record.fact_id, record.observed_on
            if key in observations:
                raise ValueError("Each assertion requires a distinct public observation date per version")
            if record.observed_on > self.reviewed_on:
                raise ValueError("An assertion cannot have been observed after the catalog review")
            observations.add(key)
        return self


@lru_cache(maxsize=1)
def _reviewed_catalog() -> ReviewedIdentityCatalog:
    path = Path(__file__).with_name("reviewed_history.json")
    return ReviewedIdentityCatalog.model_validate_json(path.read_bytes())


def _covers_date(row: IdentityHistoryRecord, effective_on: date, known_on: date, reviewed_on: date) -> bool:
    if effective_on < row.valid_from or (row.valid_until is not None and effective_on >= row.valid_until):
        return False
    if effective_on > known_on:
        return row.announced_effective and effective_on == row.valid_from
    if effective_on > reviewed_on:
        return False
    if row.valid_until is None and row.status != "delisted":
        # A missing end date is not proof that a security kept trading for years.
        # The source supports its reported start and observation, up to the later date.
        return effective_on <= max(row.valid_from, row.observed_on)
    return True


def resolve_identity_history(
    *, identifier: str, effective_on: date, known_on: date,
    identifier_type: IdentityIdentifier = "ticker", mic: str | None = None,
) -> IdentityHistoryResult:
    catalog = _reviewed_catalog()
    identifier = identifier.strip()
    mic = mic.strip().upper() if mic is not None else None
    if identifier_type not in ("ticker", "issuer_id", "security_id", "listing_id"):
        raise ValueError("Unknown security identity field")

    # A correction may change the ticker, listing, status or entire effective interval.
    # Filtering by *any* corrected field first would resurrect a superseded version.
    latest: dict[str, IdentityHistoryRecord] = {}
    for row in catalog.records:
        if row.observed_on <= known_on:
            prior = latest.get(row.fact_id)
            if prior is None or prior.observed_on < row.observed_on:
                latest[row.fact_id] = row

    matches = [
        row for row in latest.values()
        if _covers_date(row, effective_on, known_on, catalog.reviewed_on)
        and (mic is None or row.mic == mic)
        and getattr(row, identifier_type).casefold() == identifier.casefold()
    ]
    matches.sort(key=lambda row: (row.issuer_id, row.security_id, row.listing_id, row.fact_id))
    active = [row for row in matches if row.status != "delisted"]
    inactive = [row for row in matches if row.status == "delisted"]
    candidates = active or inactive
    identities = {(row.issuer_id, row.security_id, row.listing_id, row.mic, row.ticker, row.status) for row in candidates}
    active_listings = {row.listing_id for row in active}
    conflict = any(row.listing_id in active_listings for row in inactive)
    resolution: Resolution
    if not candidates:
        resolution = "unresolved"
    elif len(identities) > 1 or conflict:
        resolution = "ambiguous"
    else:
        resolution = "resolved" if active else "delisted"

    # Keep the original evidence visible from a corrected match without exposing a
    # newer disclosure to a caller who selected an earlier knowledge date.
    match_dates = {row.fact_id: row.observed_on for row in matches}
    previous_versions = sorted(
        (row for row in catalog.records if row.fact_id in match_dates and row.observed_on < match_dates[row.fact_id]),
        key=lambda row: (row.fact_id, row.observed_on),
    )
    coverage = (
        f"{catalog.coverage_note} Active assertions with no end date stop at their last supported observation "
        "or stated start. Single-day observations apply only to that date. A prospective match requires an "
        "explicit public notice for the requested effective day."
    )
    return IdentityHistoryResult(
        version=catalog.version, reviewed_on=catalog.reviewed_on, coverage_note=coverage,
        identifier=identifier, identifier_type=identifier_type, mic=mic, effective_on=effective_on,
        known_on=known_on, date_basis="prospective" if effective_on > known_on else "historical",
        resolution=resolution, candidates=candidates, inactive_candidates=inactive if active else [],
        previous_versions=previous_versions,
    )
