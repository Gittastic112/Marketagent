"""Mock Data responses. No paid provider or key is used."""
import asyncio
from datetime import date, datetime, timezone
from decimal import Decimal
from io import BytesIO
import logging
import urllib.error
import urllib.request

import pytest
from sqlalchemy import select

from app.models import Company, MarketPrice
from app.providers import fixed_json
from app.services.market_data import alpha_vantage as module
from app.services.market_data.base import MarketDataProviderError, MarketDataRequest, MarketHistoryResult
from app.services.market_data.persistence import persist_history_point, persist_quote


@pytest.mark.parametrize("failure,code", [(302, "PROVIDER_UNAVAILABLE"), (429, "PROVIDER_RATE_LIMITED"),
    ("timeout", "PROVIDER_TIMEOUT"), ("oversized", "PROVIDER_UNAVAILABLE"), ("compressed", "PROVIDER_UNAVAILABLE")])
def test_query_key_never_enters_logs_or_public_errors_and_response_is_bounded(monkeypatch, caplog, failure, code):
    captured = {}
    class Response(BytesIO):
        headers = {"content-length": "5000001"} if failure == "oversized" else {"content-encoding": "gzip"}
    class Opener:
        def open(self, request, timeout):
            captured.update(request=request, timeout=timeout)
            if isinstance(failure, int):
                raise urllib.error.HTTPError(request.full_url, failure, "private-key", {}, None)
            if failure == "timeout":
                raise TimeoutError("private-key")
            return Response(b"{}")
    def opener(*handlers):
        captured["handlers"] = handlers
        return Opener()
    monkeypatch.setattr(urllib.request, "build_opener", opener)
    caplog.set_level(logging.INFO)
    with pytest.raises(MarketDataProviderError) as error:
        asyncio.run(module.AlphaVantageProvider("private-key").get_quote(MarketDataRequest(market="US", ticker="MOCK")))
    assert error.value.code == code
    assert error.value.__suppress_context__
    assert "private-key" not in str(error.value) + caplog.text
    assert captured["timeout"] == 10
    assert captured["request"].headers["Accept-encoding"] == "identity"
    assert any(isinstance(h, urllib.request.ProxyHandler) and not h.proxies for h in captured["handlers"])
    redirect = next(h for h in captured["handlers"] if isinstance(h, fixed_json.NoRedirect))
    assert redirect.redirect_request(None, None, 302, "", {}, "http://127.0.0.1/") is None


@pytest.mark.parametrize("url", ["http://www.alphavantage.co/query", "https://localhost/query", "https://www.alphavantage.co.evil/query"])
def test_changed_base_is_rejected_before_any_request(url, monkeypatch):
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_: pytest.fail("Invalid endpoint reached transport"))
    provider = module.AlphaVantageProvider("Mock Data key")
    provider.base_url = url
    with pytest.raises(MarketDataProviderError):
        asyncio.run(provider.get_quote(MarketDataRequest(market="US", ticker="MOCK")))


def test_history_sorts_dates_filters_current_future_and_out_of_window_rows(monkeypatch):
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 7, 1, 2, tzinfo=timezone.utc)
    monkeypatch.setattr(module, "datetime", Clock)
    async def response(*args, **kwargs):
        return {"Meta Data": {"2. Symbol": "MOCK"}, "Time Series (Daily)": {
            "2026-06-29": {"4. close": "101"}, "2026-07-01": {"4. close": "103"},
            "2026-06-01": {"4. close": "90"}, "2026-06-30": {"4. close": "102"},
            "2026-06-26": {"4. close": "100"}, "bad": {"4. close": "private-input"},
        }}
    provider = module.AlphaVantageProvider("Mock Data key")
    monkeypatch.setattr(provider, "_get_json", response)
    rows = asyncio.run(provider.get_historical_prices(MarketDataRequest(market="US", ticker="MOCK", currency="USD"), 7))
    assert [row.date.isoformat() for row in rows] == ["2026-06-26", "2026-06-29"]
    assert all(row.adjustment_state == "unadjusted" for row in rows)
    assert "America/New_York" in rows[0].warnings[-1]


def test_query_transport_checks_elapsed_time_between_network_reads(monkeypatch):
    class Response(BytesIO):
        headers = {}
        def read(self, *_args):
            pytest.fail("Must not wait for an entire buffered response")
    monkeypatch.setattr(fixed_json.time, "monotonic", lambda: 100)
    with pytest.raises(fixed_json.FixedJsonError) as error:
        fixed_json.read_json(Response(b"{}"), max_bytes=500, started=0)
    assert error.value.kind == "timeout"

@pytest.mark.parametrize("method", ["get_quote", "get_historical_prices"])
@pytest.mark.parametrize("symbol", [None, "OTHER"])
def test_provider_must_confirm_symbol(monkeypatch, method, symbol):
    provider = module.AlphaVantageProvider("fixture")
    async def response(*args, **kwargs):
        return {"Global Quote": {"01. symbol": symbol, "05. price": "100"},
                "Meta Data": {"2. Symbol": symbol}, "Time Series (Daily)": {"2024-01-01": {"4. close": "100"}}}
    monkeypatch.setattr(provider, "_get_json", response)
    with pytest.raises(MarketDataProviderError) as error:
        asyncio.run(getattr(provider, method)(MarketDataRequest(market="US", ticker="MOCK")))
    assert error.value.code == "PROVIDER_IDENTITY_MISMATCH"


@pytest.fixture
def fetch_quote(monkeypatch):
    class MondayMorning(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 7, 12, tzinfo=timezone.utc)

    monkeypatch.setattr(module, "datetime", MondayMorning)
    provider = module.AlphaVantageProvider("Mock Data key")
    request = MarketDataRequest(ticker="MOCK", market="US", exchange="NASDAQ", currency="USD")

    def fetch(**fields):
        async def response(*args, **kwargs):
            return {"Global Quote": {"01. symbol": "MOCK", "05. price": "102.25", **fields}}
        monkeypatch.setattr(provider, "_get_json", response)
        return asyncio.run(provider.get_quote(request))

    return fetch


def test_friday_quote_retrieved_monday_keeps_its_source_date_and_separate_close(db, fetch_quote):
    friday = date(2026, 12, 4)
    quote = fetch_quote(**{"07. latest trading day": friday.isoformat()})
    assert quote.source_date == friday
    assert quote.source_timestamp is None
    assert quote.observed_at == datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
    assert quote.volume is None and quote.change_percent is None
    assert quote.price_type == "unknown"

    company = Company(ticker="MOCK", market="US", primary_exchange="NASDAQ", currency="USD", name="Mock Data")
    db.add(company)
    db.flush()
    history = MarketHistoryResult(provider_name=quote.provider_name, provider_symbol="MOCK", market="US",
        ticker="MOCK", currency="USD", date=friday, close_price=Decimal("101.50"), adjustment_state="unadjusted")
    close, _ = persist_history_point(db, company=company, point=history)
    first, summary, created = persist_quote(db, company=company, quote=quote)
    db.flush()
    assert created and first.as_of_date == friday and first.source_timestamp is None
    assert summary.last_updated == quote.observed_at and summary.source_timestamp is None
    assert summary.volume is None and summary.change_percent is None
    assert any(friday.isoformat() in warning for warning in summary.warnings)
    zero = fetch_quote(**{"07. latest trading day": friday.isoformat(), "06. volume": "0", "10. change percent": "0.00%"})
    repeated, summary, created = persist_quote(db, company=company, quote=zero)
    db.commit()
    assert not created and first.id == repeated.id and first.id != close.id
    assert summary.volume == 0 and summary.change_percent == 0
    assert close.price == Decimal("101.50") and repeated.price == Decimal("102.25")
    assert list(db.scalars(select(MarketPrice.as_of_date))) == [friday, friday]


@pytest.mark.parametrize("fields", [
    {}, {"07. latest trading day": None}, {"07. latest trading day": ""},
    {"07. latest trading day": "2026-02-30"}, {"07. latest trading day": "20261204"},
    {"07. latest trading day": "2026-12-04T00:00:00Z"}, {"07. latest trading day": "2026-12-08"},
    {"07. latest trading day": "2026-12-04", "06. volume": "-3"},
    {"07. latest trading day": "2026-12-04", "06. volume": 1.5},
    {"07. latest trading day": "2026-12-04", "10. change percent": "NaN%"},
])
def test_invalid_trading_date_or_quote_fields_fail_without_guessing(fetch_quote, fields):
    with pytest.raises(MarketDataProviderError) as error:
        fetch_quote(**fields)
    assert error.value.code == "PROVIDER_INVALID_RESPONSE"
    assert error.value.retryable is False


@pytest.mark.parametrize("empty", [None, ""])
def test_empty_optional_fields_remain_unknown_and_same_day_is_accepted(fetch_quote, empty):
    quote = fetch_quote(**{"07. latest trading day": "2026-12-07", "06. volume": empty, "10. change percent": empty})
    assert quote.source_date == date(2026, 12, 7)
    assert quote.volume is None and quote.change_percent is None
