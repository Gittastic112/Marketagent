"""Mock Data illustrating what the dated owner-restricted builder admits and withholds."""
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models import Company, MarketPrice, Portfolio, PortfolioBenchmarkConfig
from app.services.portfolio_analytics import record_daily_snapshot
from app.services.portfolio_research_inputs import build_portfolio_research_inputs
from tests.test_portfolio_replay import record_activity

DAYS = [date(2026, 8, day) for day in (17, 18, 19, 20, 21)]


def at(day):
    return datetime.combine(day, datetime.min.time(), UTC) + timedelta(hours=21)


def price(db, company, day, amount, *, provider="Filed close", **extra):
    timestamp = at(day)
    values = dict(company_id=company.id, ticker=company.ticker, currency=company.currency, price=amount,
        as_of_date=day, provider_name=provider, provider_symbol=company.ticker, source_url="https://example.invalid/filing",
        source_timestamp=timestamp, observed_at=timestamp, created_at=timestamp, updated_at=timestamp,
        price_type="close", adjustment_state="unadjusted", claim_type="Fact", exchange=company.exchange)
    row = MarketPrice(**{**values, **extra})
    db.add(row)
    db.flush()
    return row


def sample(db):
    start = at(DAYS[0]) - timedelta(hours=8)
    c = Company(ticker="HIST", name="Mock Data historical share", currency="USD", exchange="NASDAQ",
                created_at=start, updated_at=start)
    p = Portfolio(name="Example | Sample", description="Mock Data", user_id="local-user", base_currency="USD",
                  created_at=start, updated_at=start)
    db.add_all([c,p])
    db.flush()
    funding = record_activity(db,p,None,DAYS[0],"deposit",200)
    buy = record_activity(db,p,c,DAYS[0],"buy",10,10)
    for tx in (funding,buy):
        tx.created_at = tx.updated_at = start
    for day,amount in zip(DAYS,(10,11,12,13,14)):
        price(db,c,day,amount)
    db.commit()
    return p,c


def build(db,p,end=DAYS[2],start=DAYS[0],known=None):
    return build_portfolio_research_inputs(db,p.id,p.user_id,start,end,known or datetime.now(UTC))


def capture(db,p,days):
    for day in days:
        snapshot = record_daily_snapshot(db,p.id,day)
        snapshot.created_at = at(day) + timedelta(minutes=3)
    db.commit()


def test_dated_asset_and_actual_nav_returns_have_separate_bases_and_source_ids(db):
    p,c = sample(db)
    fee = record_activity(db,p,None,DAYS[1],"fee",2)
    dividend = record_activity(db,p,None,DAYS[2],"dividend",5)
    db.commit()
    capture(db,p,DAYS[:3])
    report = build(db,p)
    assert report.status == "complete" and report.origin == "sample"
    first,second = report.intervals
    assert report.dataset.observations[0].returns == {"CASH":0.0,f"COMPANY{c.id}":0.1}
    assert report.windows[0].opening_weights == {"CASH":0.5,f"COMPANY{c.id}":0.5}
    assert first.fees_base == 2 and first.dividends_base == 0 and first.interval_transaction_ids == [fee.id]
    assert (first.start_nav,first.end_nav,first.portfolio_return) == (200,208,0.04)
    assert second.dividends_base == 5 and second.interval_transaction_ids == [dividend.id]
    assert second.portfolio_return == pytest.approx(223/208-1)
    assert report.report_returns[1].return_decimal == second.portfolio_return and report.benchmark_returns is None
    assert "BENCHMARK_NOT_CONFIGURED_FOR_INTERVAL" in report.exclusions
    assert len(report.price_sources) == 3 and all(r.provider == "Filed close" for r in report.price_sources)
    assert report.input_sha256 == report.compute_input_sha256()
    old_hash = report.input_sha256
    report.intervals[0].end_nav += 1
    assert report.compute_input_sha256() != old_hash


def test_historical_cutoff_filters_later_observations_and_withholds_prior_correction(db):
    p,c = sample(db)
    capture(db,p,DAYS[:3])
    last = db.query(MarketPrice).filter_by(company_id=c.id,as_of_date=DAYS[2]).one()
    last.observed_at = at(DAYS[3])
    db.commit()
    result = build(db,p,known=at(DAYS[2])+timedelta(minutes=8))
    assert result.dataset is None and result.intervals[1].asset_returns is None and result.report_returns is None
    assert last.id not in {r.id for r in result.price_sources}
    tx = p.transactions[-1]
    tx.updated_at = at(DAYS[4])
    db.commit()
    prior = build(db,p,known=at(DAYS[3]))
    assert prior.status == "unavailable" and "PRIOR_ACTIVITY_VERSION_UNAVAILABLE" in prior.exclusions


def test_membership_at_interval_start_and_funding_never_becomes_a_security_return(db):
    p,c = sample(db)
    other = Company(ticker="NEW", name="Mock Data later member", currency="USD", exchange="NASDAQ")
    db.add(other); db.flush()
    for day in DAYS:
        price(db,other,day,20)
    deposit = record_activity(db,p,None,DAYS[2],"deposit",80)
    record_activity(db,p,other,DAYS[2],"buy",2,20)
    db.commit()
    capture(db,p,DAYS)
    report = build(db,p,end=DAYS[-1])
    assert report.dataset is None and [(w.start_date,w.end_date) for w in report.windows] == [(DAYS[0],DAYS[2]),(DAYS[2],DAYS[-1])]
    assert f"COMPANY{other.id}" not in report.windows[0].opening_weights
    assert f"COMPANY{other.id}" in report.windows[1].opening_weights
    assert report.intervals[1].net_external_flow == 80 and deposit.id in report.intervals[1].interval_transaction_ids
    assert report.report_returns[1].return_decimal == pytest.approx(220/210-1)
    assert "MEMBERSHIP_CHANGED_AT_CLOSE" in report.intervals[1].exclusions


def test_conflicting_close_missing_session_and_wrong_owner(db):
    p,c = sample(db)
    capture(db,p,DAYS[:3])
    price(db,c,DAYS[1],12,provider="Conflicting filing")
    db.commit()
    result = build(db,p)
    assert not result.windows and not result.report_returns
    assert all(r.asset_returns is None for r in result.intervals)
    with pytest.raises(HTTPException) as exc:
        build_portfolio_research_inputs(db,p.id,"other",DAYS[0],DAYS[2],at(DAYS[3]))
    assert exc.value.status_code == 404
    with pytest.raises(HTTPException) as exc:
        build(db,p,start=DAYS[2],end=DAYS[1])
    assert exc.value.status_code == 422


def test_benchmark_requires_named_source_and_returns_on_each_exact_session(db):
    p,c = sample(db)
    market = Company(ticker="INDEX",name="Mock Data benchmark",currency="USD",exchange="NASDAQ")
    db.add(market); db.flush()
    db.add(PortfolioBenchmarkConfig(portfolio_id=p.id,benchmark_company_id=market.id,ticker=market.ticker,
        currency="USD",provider_name="Index source",provider_symbol=market.ticker,effective_from=DAYS[0]))
    for day, value in zip(DAYS[:3],(100,99,101)):
        price(db,market,day,value,provider="Index source")
    db.commit()
    capture(db,p,DAYS[:3])
    result = build(db,p)
    assert [r.return_decimal for r in result.benchmark_returns] == pytest.approx([-0.01,101/99-1])
    config = db.query(PortfolioBenchmarkConfig).filter_by(portfolio_id=p.id).one()
    config.provider_symbol = "OTHER"
    db.commit()
    assert build(db,p).benchmark_returns is None
