from datetime import date
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from app.models.processing_run import ProcessingRun
from app.providers.calendars.exchange_calendar import get_exchange_schedule
from app.providers.calendars.exchange_notices import CalendarNoticeCatalog, reviewed_notice_catalog
from app.schemas.data_adapters import CalendarScheduleRequest
from app.services.market_data import risk_sessions


def lookup(exchange, start, end=None, **cutoffs):
    return get_exchange_schedule(CalendarScheduleRequest(
        exchange=exchange, start_date=start, end_date=end or start, **cutoffs))


@pytest.mark.parametrize("exchange,day,opens,closes", [
    ("XNSE", "2025-10-21", "13:45", "14:45"),
    ("XNSE", "2026-02-01", "09:15", "15:30"),
    ("XNSE", "2026-11-08", "14:20", "15:30"),
    ("XBOM", "2026-11-08", "14:20", "15:30"),
    ("XNYS", "2025-07-03", "09:30", "13:00"),
    ("XNAS", "2026-11-27", "09:30", "13:00"),
])
def test_source_sessions(exchange, day, opens, closes):
    result = lookup(exchange, day, observed_as_of="2026-12-07")
    session, = result.sessions
    assert result.basis == "dated_notices" and result.library_version is None
    if exchange == "XBOM":
        assert result.coverage == "partial" and result.unverified_dates == [date.fromisoformat(day)]
        assert any("original exchange notice could not be verified" in message for message in result.warnings)
    else:
        assert result.coverage == "complete" and not result.unverified_dates
    assert session.source == "exchange_notice"
    zone = ZoneInfo(result.timezone)
    assert session.opens_at.astimezone(zone).strftime("%H:%M") == opens
    assert session.closes_at.astimezone(zone).strftime("%H:%M") == closes
    assert session.source_url == result.notices[0].source_url
    if day == "2026-11-08":
        assert "15:15" in session.session_scope and "non-CAS" in session.session_scope
    assert bool(result.notices[0].reviewed_via_url) == (exchange == "XBOM")


def test_announced_hours_publication_and_local_review_are_distinct():
    first = lookup("XNSE", "2026-11-08", published_as_of="2026-10-18")
    assert not first.sessions and first.coverage == "partial"
    assert first.notices[0].status == "times_pending"
    assert first.notices[0].notice_id == "NSE/CMTR/71775"
    assert first.unverified_dates == [date(2026, 11, 8)]
    revised = lookup("XNSE", "2026-11-08", published_as_of="2026-10-19")
    assert revised.sessions[0].date == date(2026, 11, 8)
    assert revised.notices[0].notice_id == "NSE/CMTR/76941"
    early = lookup("XNSE", "2026-11-08", published_as_of="2026-10-19", observed_as_of="2026-12-06")
    assert not early.sessions and not early.notices and early.coverage == "partial"


def test_supported_closure_and_unverified_weekend_are_distinct():
    result = lookup("XNAS", "2026-11-26", "2026-11-28", observed_as_of="2026-12-07")
    assert [n.status for n in result.notices] == ["closed", "scheduled"]
    assert result.unverified_dates == [date(2026, 11, 28)]
    assert [s.date.day for s in result.sessions] == [27]
    assert result.coverage == "partial"


def test_cutoff_rejects_undated_override():
    with pytest.raises(ValidationError, match="undated user overrides"):
        lookup("XNYS", "2026-11-27", observed_as_of="2026-12-07", overrides=[{
            "date": "2026-11-27", "closed": True, "source_url": "https://example.invalid/mock",
            "reason": "Mock Data"}])


def test_review_catalog_rejects_duplicate_vintage_and_backdated_observation():
    row = reviewed_notice_catalog().notices[0].model_dump(mode="json")
    with pytest.raises(ValidationError, match="Conflicting calendar"):
        CalendarNoticeCatalog.model_validate({"version": "test", "notices": [row, row]})
    with pytest.raises(ValidationError, match="impossible observation"):
        CalendarNoticeCatalog.model_validate({"version": "test", "notices": [{**row, "observed_on":"2000-01-01"}]})


def test_backend_envelope_and_audited_partial_replay(client, db):
    payload = {"exchange":"XNSE", "start_date":"2026-11-08", "end_date":"2026-11-09",
               "published_as_of":"2026-10-19", "observed_as_of":"2026-12-07"}
    response = client.post("/api/data-adapters/calendars/schedule", json=payload)
    assert response.status_code == 200
    envelope = response.json()
    assert envelope["meta"]["status"] == "partial"
    receipt = envelope["data"]
    run = db.get(ProcessingRun, receipt["processing_run_id"])
    assert run.status == "partial_success"
    assert run.metadata_json["result_snapshot"] == receipt["result"]
    assert run.metadata_json["outbound_request_count"] == 0
    closed = client.post("/api/data-adapters/calendars/schedule", json={
        "exchange":"XNAS", "start_date":"2026-11-26", "end_date":"2026-11-26",
        "published_as_of":"2026-11-20",
    }).json()["data"]
    assert not closed["result"]["sessions"] and closed["result"]["coverage"] == "complete"
    assert db.get(ProcessingRun, closed["processing_run_id"]).fetched_count == 1


def test_supported_venue_without_calendar_does_not_guess_risk_interval(monkeypatch):
    monkeypatch.setattr(risk_sessions, "session_dates", lambda exchange, year: ())
    assert not risk_sessions.is_daily_interval("XNSE", date(2026, 2, 1), date(2026, 2, 2))


def test_risk_interval_includes_nse_budget_sunday():
    pytest.importorskip("pandas_market_calendars")
    friday, sunday, monday = date(2026, 1, 30), date(2026, 2, 1), date(2026, 2, 2)
    assert risk_sessions.is_daily_interval("XNSE", friday, sunday)
    assert risk_sessions.is_daily_interval("XNSE", sunday, monday)
    assert not risk_sessions.is_daily_interval("XNSE", friday, monday)


def test_december_calendar_expansion_distinguishes_originals_from_reproductions():
    for venue, count in (("XNSE", 16), ("XBOM", 15)):
        year = lookup(venue, "2026-01-01", "2026-12-31", observed_as_of="2026-12-13")
        assert sum(n.status == "closed" for n in year.notices) == count
        assert not lookup(venue, "2026-12-25", observed_as_of="2026-12-12").notices
        holiday = lookup(venue, "2026-12-25", observed_as_of="2026-12-13")
        assert holiday.notices[0].status == "closed"
        assert (holiday.coverage == "partial") == (venue == "XBOM")
        assert bool(holiday.notices[0].reviewed_via_url) == (venue == "XBOM")
    assert not lookup("XNSE", "2026-01-15", published_as_of="2026-01-11").notices
    assert lookup("XNSE", "2026-01-15", published_as_of="2026-01-12").notices[0].notice_id == "NSE/CMTR/72260"
