"""Daily return interval eligibility using the reviewed, local exchange calendar."""
from bisect import bisect_right
from datetime import date
from functools import lru_cache

from app.providers.calendars.exchange_calendar import SUPPORTED, get_exchange_schedule
from app.schemas.data_adapters import CalendarScheduleRequest
from app.services.market_data.base import MarketDataProviderError


@lru_cache(maxsize=96)
def session_dates(exchange: str, year: int) -> tuple[date, ...]:
    """The year and pinned adapter are immutable for the lifetime of this process."""
    if exchange not in SUPPORTED:
        return ()
    _, earliest, latest = SUPPORTED[exchange]
    start = max(date(year, 1, 1), earliest)
    end = min(date(year, 12, 31), latest)
    if start > end:
        return ()
    try:
        result = get_exchange_schedule(CalendarScheduleRequest(exchange=exchange, start_date=start, end_date=end))
    except MarketDataProviderError:
        return ()
    return tuple(session.date for session in result.sessions)


def is_daily_interval(exchange: str | None, start: date, end: date, *, declared_daily: bool = False) -> bool:
    span = (end - start).days
    if span == 1 and (declared_daily or exchange not in SUPPORTED):
        # Explicitly declared series can include consecutive weekend observations.
        return True
    if span <= 0 or exchange not in SUPPORTED:
        return False
    dates = session_dates(exchange, start.year)
    if not dates:
        return False
    position = bisect_right(dates, start)
    if position == 0 or dates[position - 1] != start:
        return False
    if position < len(dates):
        return dates[position] == end
    if end.year != start.year + 1:
        return False
    next_year = session_dates(exchange, end.year)
    return bool(next_year and next_year[0] == end)
