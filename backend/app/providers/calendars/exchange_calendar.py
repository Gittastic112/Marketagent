"""Versioned calendar schedules with finite application coverage and explicit overrides."""
from datetime import date, timedelta, timezone
from importlib.metadata import version
from zoneinfo import ZoneInfo

from app.providers.calendars.exchange_notices import ZONES, applicable_notices, reviewed_notice_catalog
from app.providers.market_data.transport import provider_error, response_hash
from app.schemas.data_adapters import CalendarScheduleRequest, CalendarScheduleResult, CalendarSession

SUPPORTED = {
    "XNYS": ("NYSE", date(2000, 1, 1), date(2026, 12, 31)),
    "XNAS": ("NASDAQ", date(2000, 1, 1), date(2026, 12, 31)),
    "XNSE": ("NSE", date(1996, 1, 1), date(2026, 12, 31)),
    "XBOM": ("BSE", date(1997, 1, 1), date(2026, 12, 31)),
}
SUPPORTED_VERSION = "5.6.1"


def _library_sessions(name: str, start: date, end: date) -> dict[date, CalendarSession]:
    try:
        import pandas_market_calendars as calendars
        import pandas as pd
    except ImportError:
        raise provider_error("exchange_calendar", "ADAPTER_DEPENDENCY_UNAVAILABLE",
            "Install the optional calendar adapter profile before requesting a schedule.", status=503) from None
    installed = version("pandas_market_calendars")
    if installed != SUPPORTED_VERSION:
        raise provider_error("exchange_calendar", "CALENDAR_VERSION_UNREVIEWED",
            "Calendar coverage must be reviewed for the installed version.", status=503)
    calendar = calendars.get_calendar(name)
    frame = calendar.schedule(start_date=start, end_date=end, tz="UTC", interruptions=True)
    sessions = {}
    for day, row in frame.iterrows():
        interruptions = []
        for column in frame.columns:
            if column.startswith("interruption_start_"):
                finish = column.replace("interruption_start_", "interruption_end_")
                if finish in row and not pd.isna(row[column]) and not pd.isna(row[finish]):
                    interruptions.append((row[column].to_pydatetime(), row[finish].to_pydatetime()))
        session = CalendarSession(date=day.date(), opens_at=row["market_open"].to_pydatetime(),
            closes_at=row["market_close"].to_pydatetime(), interruptions=interruptions)
        sessions[session.date] = session
    return sessions


def get_exchange_schedule(request: CalendarScheduleRequest) -> CalendarScheduleResult:
    name, start, end = SUPPORTED[request.exchange]
    if request.start_date < start or request.end_date > end:
        raise provider_error("exchange_calendar", "CALENDAR_OUTSIDE_COVERAGE",
            "Requested dates are outside this calendar adapter's reviewed coverage range.", status=422)
    zone = ZoneInfo(ZONES[request.exchange])
    dated = bool(request.published_as_of or request.observed_as_of)
    sessions = {} if dated else _library_sessions(name, request.start_date, request.end_date)
    catalog = reviewed_notice_catalog()
    notices = applicable_notices(request, catalog)
    for day, notice in notices.items():
        if notice.status == "scheduled":
            sessions[day] = CalendarSession(date=day, opens_at=notice.opens_at.astimezone(timezone.utc),
                closes_at=notice.closes_at.astimezone(timezone.utc),
                source="exchange_notice", source_url=notice.source_url, session_scope=notice.session_scope)
        else:
            sessions.pop(day, None)
    for override in request.overrides:
        if override.closed:
            sessions.pop(override.date, None)
        else:
            if (override.opens_at.astimezone(zone).date() != override.date
                    or override.closes_at.astimezone(zone).date() != override.date):
                raise provider_error("exchange_calendar", "CALENDAR_OVERRIDE_DATE_MISMATCH",
                    "Override times must fall on the declared market-local session date.", status=422)
            sessions[override.date] = CalendarSession(date=override.date, opens_at=override.opens_at,
                closes_at=override.closes_at, source="user_source_override", source_url=override.source_url)
    unverified = {day for day, notice in notices.items() if notice.reviewed_via_url}
    warnings = []
    if dated:
        for offset in range((request.end_date - request.start_date).days + 1):
            day = request.start_date + timedelta(days=offset)
            if day not in notices or notices[day].status == "times_pending":
                unverified.add(day)
        if unverified:
            warnings.append("An original exchange notice with confirmed hours or closure is unavailable for the listed dates at the selected cutoffs.")
    else:
        warnings.append("Dates outside the selected exchange notices follow the pinned calendar library.")
        if request.exchange in {"XNSE", "XBOM"}:
            warnings.append("Additional Indian holiday changes and special sessions may be missing from the library.")
        if request.exchange == "XNAS":
            warnings.append("The library's NASDAQ alias uses its NYSE calendar outside the selected Nasdaq notices.")
    if any(n.reviewed_via_url for n in notices.values()):
        warnings.append("BSE hours or closures are reported by the linked reproduction. The original exchange notice could not be verified.")
    if request.overrides:
        warnings.append("User overrides take precedence. Their linked announcements have not been independently checked.")
    return CalendarScheduleResult(exchange=request.exchange, timezone=str(zone),
        library_version=None if dated else SUPPORTED_VERSION, basis="dated_notices" if dated else "library_with_notices",
        notice_catalog_version=catalog.version, notices=list(notices.values()),
        coverage="partial" if unverified else "complete", unverified_dates=sorted(unverified),
        coverage_start=start, coverage_end=end,
        override_hash=response_hash([o.model_dump(mode="json") for o in request.overrides]),
        sessions=[sessions[d] for d in sorted(sessions)], warnings=warnings)
