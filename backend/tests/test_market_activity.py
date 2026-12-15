"""Mock Data for read-only market context and source cutoffs."""
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.models import Company, MarketPrice
from app.models.market_price import CompanyMarketData
from app.models.market_regime_input import MarketRegimeInput


def test_coverage_matches_two_dates_and_holds_conflicts_future_and_mock_inputs(db, client):
    day = date(2025, 10, 8)
    at = datetime(2025, 10, 8, 20, 0, tzinfo=UTC)
    for ticker, finish in [("QA", 12), ("QB", 8), ("QC", 10), ("QD", 6), ("QE", 30), ("QF", 12)]:
        company = Company(name="Mock Data", ticker=ticker, currency="USD", primary_exchange="NASDAQ",
                          local_symbol=ticker, market="US", active=True)
        db.add(company)
        db.flush()
        def price(d, amount):
            return MarketPrice(company_id=company.id, ticker=ticker, provider_name="fmp", provider_symbol=ticker,
                price=amount, as_of_date=d, market="US", exchange="NASDAQ", currency="USD",
                observed_at=at + timedelta(days=int(ticker == "QE")), price_type="end_of_day",
                claim_type="Mock Data" if ticker == "QF" else "Fact", adjustment_state="unadjusted")
        db.add_all([price(day - timedelta(days=1), 10), price(day, finish)])
        if ticker == "QD":
            db.add(price(day, 5))
        db.add(CompanyMarketData(company_id=company.id, provider_name="fmp", provider_symbol=ticker,
            current_price=finish, volume=1000, source_timestamp=at if ticker != "QB" else None,
            observed_at=at, currency="USD", price_type="end_of_day", adjustment_state="unadjusted"))
    db.commit()
    response = client.get("/market-regime/activity?as_of=2025-10-08")
    assert response.status_code == 200
    assert response.json()["meta"]["status"] == "partial"
    row, = response.json()["data"]["groups"]
    assert (row["eligible"], row["covered"]) == (6, 3)
    assert (row["advances"], row["declines"], row["unchanged"]) == (1, 1, 1)
    assert row["volume_covered"] == 2 and row["share_volume"] == 2000
    assert row["turnover_proxy"] == 22000
    assert {r["ticker"] for r in row["evidence"]} == {"QA", "QB", "QC"}
    assert len(row["evidence"][0]["price_ids"]) == 2
    assert client.get("/market-regime/activity?as_of=2025-10-07").json()["data"]["groups"][0]["covered"] == 0
    assert client.get("/market-regime/activity?as_of=2025-10-13").json()["meta"]["is_stale"] is True
    assert client.get("/market-regime/activity?as_of=2099-01-01").status_code == 422


def test_no_stored_closes_and_user_options_calculation_never_write_a_score(db, client):
    assert client.get("/market-regime/activity").json()["data"]["groups"] == []
    payload = dict(source="Mock Data exchange report", as_of="2025-01-03", puts=12, calls=20, bid=99, ask=101,
                   shares=300, prior_shares=150, advances=60, declines=20, unchanged=20)
    row = client.post("/market-regime/activity/preview", json=payload).json()["data"]
    assert row["put_call_ratio"] == 0.6 and row["spread_bps"] == 200
    assert row["relative_volume"] == 2 and row["net_breadth_pct"] == 40
    assert row["source"] == payload["source"]
    assert db.scalar(select(func.count()).select_from(MarketRegimeInput)) == 0


@pytest.mark.parametrize("bad", [{"calls": 0}, {"calls": 1.1}, {"calls": True}, {"puts": -1},
    {"calls": None}, {"as_of": "2099-12-31"}, {"bid": 3, "ask": 2}, {"bad": 1}, {"shares": 5}, {"source": "  "}])
def test_bad_market_observations_held(client, bad):
    payload = dict(source="Mock Data", as_of="2025-01-03", calls=12, puts=11)
    assert client.post("/market-regime/activity/preview", json={**payload, **bad}).status_code == 422
