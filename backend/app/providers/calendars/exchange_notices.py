"""Resolve selected cash-equity notices by public availability and local review date."""
from datetime import date
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.data_adapters import CalendarExchangeNotice, CalendarScheduleRequest

ZONES = {"XNYS": "America/New_York", "XNAS": "America/New_York",
         "XNSE": "Asia/Kolkata", "XBOM": "Asia/Kolkata"}


class CalendarNoticeCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: str = Field(min_length=1)
    notices: tuple[CalendarExchangeNotice, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def valid_notices(self):
        revisions = set()
        for notice in self.notices:
            key = notice.exchange, notice.session_date, notice.published_on, notice.observed_on
            if key in revisions:
                raise ValueError("Conflicting calendar notices at the same venue, session and vintage")
            revisions.add(key)
            if notice.exchange not in ZONES or notice.observed_on < notice.published_on:
                raise ValueError("Calendar notice has an unsupported venue or impossible observation date")
            start, end = notice.opens_at, notice.closes_at
            if notice.status != "scheduled":
                if start or end:
                    raise ValueError("A closure or pending announcement cannot include trading hours")
                continue
            zone = ZoneInfo(ZONES[notice.exchange])
            if not start or not end or not start.tzinfo or not end.tzinfo or end <= start:
                raise ValueError("Scheduled cash equity sessions require ordered offset-aware times")
            if any(t.astimezone(zone).date() != notice.session_date for t in (start, end)):
                raise ValueError("Session times must agree with the market-local date")
        return self


@lru_cache(maxsize=1)
def reviewed_notice_catalog() -> CalendarNoticeCatalog:
    return CalendarNoticeCatalog.model_validate_json(Path(__file__).with_name("reviewed_notices.json").read_bytes())


def applicable_notices(
    request: CalendarScheduleRequest, catalog: CalendarNoticeCatalog,
) -> dict[date, CalendarExchangeNotice]:
    selected = {}
    for notice in catalog.notices:
        day = notice.session_date
        if notice.exchange != request.exchange or not request.start_date <= day <= request.end_date:
            continue
        if request.published_as_of and notice.published_on > request.published_as_of:
            continue
        if request.observed_as_of and notice.observed_on > request.observed_as_of:
            continue
        current = selected.get(day)
        if current is None or (notice.published_on, notice.observed_on) > (current.published_on, current.observed_on):
            selected[day] = notice
    return dict(sorted(selected.items()))
