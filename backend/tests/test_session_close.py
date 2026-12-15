"""Mock Data only. The Dec 11 example is separately replayed against a frozen copy."""
from datetime import UTC,date,datetime,timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import Company, MarketPrice, Portfolio, PortfolioBenchmarkConfig, PortfolioSnapshot, PortfolioTransaction
from app.services.portfolio_holdings import apply_transaction_to_cash, apply_transaction_to_holding
from app.services.portfolio_analytics import record_daily_snapshot
from app.services.portfolio_close import preview_close, propose_close

OPEN=date(2026,12,10)
DAY=date(2026,12,11)
CUTOFF=datetime(2026,12,14,22,tzinfo=UTC)


def trade(db,p,c,kind,qty,price=0,fees=0,day=DAY):
    row=PortfolioTransaction(portfolio_id=p.id,company_id=c.id if c else None,ticker=c.ticker if c else "CASH",
        currency="USD",transaction_type=kind,quantity=qty,price=price,fees=fees,transaction_date=day,
        created_at=datetime.combine(day,datetime.min.time(),UTC),updated_at=datetime.combine(day,datetime.min.time(),UTC))
    db.add(row)
    db.flush()
    apply_transaction_to_holding(db,row)
    apply_transaction_to_cash(db,row)
    db.flush()
    return row


def mark(db,c,day,price,hour=21):
    at=datetime(day.year,day.month,day.day,hour,tzinfo=UTC)
    row=MarketPrice(company_id=c.id,ticker=c.ticker,as_of_date=day,currency="USD",price=price,
        price_type="close",provider_name="Fixture",source_url="https://example.org/fixture",
        observed_at=at,created_at=at,updated_at=at,source_timestamp=at)
    db.add(row)
    db.flush()
    return row


@pytest.fixture
def book(db, monkeypatch):
    monkeypatch.setattr("app.services.portfolio_close.clock",lambda:CUTOFF)
    p=Portfolio(name="Mock Data fractional",base_currency="USD")
    c=Company(ticker="XYZ",currency="USD",market="US",primary_exchange="NASDAQ",name="Mock Data")
    db.add_all([p,c])
    db.flush()
    trade(db,p,None,"deposit",1000,day=OPEN)
    trade(db,p,c,"buy",10,50,day=OPEN)
    mark(db,c,OPEN,50)
    db.commit()
    original=record_daily_snapshot(db,p.id,OPEN)
    original.created_at=datetime(2026,12,10,22,tzinfo=UTC)
    db.commit()
    return p,c,original


def test_close_cutoff_and_proposals(db,book):
    p,c,original=book
    price=mark(db,c,DAY,55)
    db.commit()
    assert preview_close(db,p,DAY,CUTOFF-timedelta(days=3,hours=2))["total"] is None
    before=preview_close(db,p,DAY,CUTOFF)
    assert before["total"]==1050 and before["status"]=="reconciled"
    assert before["mock"] and before["lines"][0]["status"]=="verified_close"
    assert before["waterfall"]["residual"]==0 and before["benchmark"]["return_pct"] is None
    a=propose_close(db,p,DAY,CUTOFF,"price",before["fingerprint"],"First check")
    assert propose_close(db,p,DAY,CUTOFF,"price",before["fingerprint"],"Again")==a
    price.price=56
    price.updated_at=CUTOFF
    db.commit()
    later=preview_close(db,p,DAY,CUTOFF)
    assert later["total"]==1060 and later["history"][0]["total"]==1050
    with pytest.raises(ValueError):
        propose_close(db,p,DAY,CUTOFF,"price",before["fingerprint"],"Wrong preview")
    b=propose_close(db,p,DAY,CUTOFF,"price",later["fingerprint"],"Corrected close")
    latest=preview_close(db,p,DAY,CUTOFF)
    assert b!=a and latest["history"][0]["supersedes"]==a
    assert db.scalars(select(PortfolioSnapshot)).all()==[original] and original.total_portfolio_value==1000


def test_conflicting_prices_explain_precision_and_replay_without_a_write(client,db,book):
    p,c,opening=book
    first=mark(db,c,DAY,Decimal("55.430000"))
    later=mark(db,c,DAY,Decimal("55.429993"))
    later.provider_name="Second feed"
    later.source_timestamp=None
    later.source_url="https://example.org/test?mock=private"
    later.updated_at=later.observed_at=CUTOFF-timedelta(minutes=2)
    later.claim_type="Mock Data"
    future=mark(db,c,DAY,999)
    future.updated_at=CUTOFF+timedelta(seconds=1)
    db.commit()
    path=f"/portfolios/{p.id}/close"
    query={"session":str(DAY),"cutoff":CUTOFF.isoformat(),"basis":"total_return"}
    response=client.get(path,params=query).json()
    assert response["meta"]["status"]=="partial"
    report=response["data"]
    assert report["total"] is None and report["status"]=="unavailable"
    line=report["lines"][0]
    assert line["status"]=="conflicting" and line["price_id"] is None
    info=line["conflict"]
    assert info["count"]==2 and info["same_display_price"] is True
    assert info["spread"]=="0.000007"
    assert Decimal(info["position_spread"])==Decimal("0.000070")
    a,b=info["quotes"]
    assert (a["price_id"],a["price"],a["status"])==(first.id,"55.430000","verified_close")
    assert (b["price_id"],b["price"],b["status"])==(later.id,"55.429993","date_only")
    assert b["provider"]=="Second feed" and b["source_time"] is None and b["mock"]
    assert a["source"]=="https://example.org/fixture" and b["source"] is None
    assert b["available"]=="2026-12-14T21:58:00+00:00"
    assert report["replay_cutoff"]=="2026-12-14T21:57:00+00:00"
    assert client.post(path,json=dict(query,fingerprint=report["fingerprint"],reason="Blocked")).status_code==409
    replay=client.get(path,params=dict(query,cutoff=report["replay_cutoff"])).json()["data"]
    assert replay["status"]=="reconciled" and replay["total"]==1054.30
    assert replay["replay_cutoff"] is None and "conflict" not in replay["lines"][0]
    assert replay["lines"][0]["price_id"]==first.id and replay["history"]==[]
    assert list(db.scalars(select(PortfolioSnapshot)))==[opening]
    assert client.get(path,params=query).json()["data"]["fingerprint"]==report["fingerprint"]


def test_display_boundary_does_not_round_away_a_disagreement(db,book):
    p,c,_=book
    mark(db,c,DAY,Decimal("50.004999"))
    later=mark(db,c,DAY,Decimal("50.005000"))
    later.updated_at=CUTOFF-timedelta(seconds=10)
    db.commit()
    report=preview_close(db,p,DAY,CUTOFF)
    diff=report["lines"][0]["conflict"]
    assert diff["same_display_price"] is False
    assert diff["spread"]=="0.000001" and report["total"] is None
    assert report["replay_cutoff"]=="2026-12-14T21:59:00+00:00"


def test_conflict_summary_bounds_rows_and_never_guesses_a_cutoff(db,book):
    p,c,_=book
    # Different prices first became available at exactly the same instant.
    quotes=[mark(db,c,DAY,price) for price in [51,52,51,53,54,55,56,57,58,59,49,81]]
    db.commit()
    report=preview_close(db,p,DAY,CUTOFF)
    assert report["replay_cutoff"] is None and report["total"] is None
    info=report["lines"][0]["conflict"]
    assert info["count"]==12 and len(info["quotes"])==8
    assert {quotes[0].id,quotes[1].id,quotes[-2].id,quotes[-1].id} <= {r["price_id"] for r in info["quotes"]}
    assert not info["same_display_price"] and info["spread"]=="32.000000"
    from app.services.portfolio_close import select_mark
    assert select_mark(c,DAY,CUTOFF,reversed(quotes))["conflict"]["quotes"]==info["quotes"]


def test_conflict_replay_requires_prices_for_the_whole_book(db,book):
    p,c,_=book
    mark(db,c,DAY,50)
    alt=mark(db,c,DAY,51)
    alt.updated_at=CUTOFF-timedelta(hours=2)
    second=Company(ticker="LATE",currency="USD",market="US",primary_exchange="NASDAQ",name="Mock Data")
    db.add(second)
    db.flush()
    trade(db,p,second,"buy",1,20)
    late=mark(db,second,DAY,22)
    late.updated_at=CUTOFF-timedelta(hours=1)
    db.commit()
    assert preview_close(db,p,DAY,CUTOFF)["replay_cutoff"] is None
    late.updated_at=CUTOFF-timedelta(hours=3)
    conflict=mark(db,second,DAY,23)
    conflict.updated_at=CUTOFF-timedelta(hours=1)
    db.commit()
    report=preview_close(db,p,DAY,CUTOFF)
    assert report["replay_cutoff"]=="2026-12-14T19:59:00+00:00"
    assert all(line["status"]=="conflicting" for line in report["lines"])


def test_split_fees_withdrawal_dividend_and_cash_flow(db,book):
    p,c,_=book
    trade(db,p,c,"split",2)
    trade(db,p,None,"deposit",110)
    trade(db,p,None,"withdrawal",50)
    trade(db,p,None,"dividend",20)
    trade(db,p,None,"fee",5)
    mark(db,c,DAY,28)
    db.commit()
    row=preview_close(db,p,DAY,CUTOFF)
    assert row["total"]==1135 and row["waterfall"]["external"]==60
    assert row["waterfall"]["fees_tax"]==-5 and row["waterfall"]["income"]==20
    assert row["waterfall"]["market"]==60 and row["waterfall"]["residual"]==0
    assert row["benchmark"]["portfolio_pct"] is None
    assert len(row["flows"])==5


def test_date_only_delayed_unknown_missing_and_holiday(db,book):
    p,c,_=book
    row=mark(db,c,DAY,55)
    row.source_timestamp=None
    row.observed_at=CUTOFF
    # Keep the fixture edit on the simulated clock as well as the observation.
    row.updated_at=CUTOFF-timedelta(seconds=1)
    db.commit()
    assert preview_close(db,p,DAY,CUTOFF-timedelta(hours=1))["total"] is None
    assert preview_close(db,p,DAY,CUTOFF)["lines"][0]["status"]=="date_only"
    row.updated_at=CUTOFF+timedelta(seconds=1)
    db.commit()
    assert preview_close(db,p,DAY,CUTOFF)["lines"][0]["status"]=="missing"
    row.price_type="unknown"
    row.updated_at=CUTOFF
    db.commit()
    assert preview_close(db,p,DAY,CUTOFF)["total"] is None
    assert preview_close(db,p,date(2026,12,12),CUTOFF)["status"]=="unavailable"
    early=mark(db,c,date(2026,11,27),50,hour=18)
    from app.services.portfolio_close import select_mark
    assert select_mark(c,early.as_of_date,CUTOFF,[early])["status"]=="verified_close"
    early.delay_minutes=30
    assert select_mark(c,early.as_of_date,CUTOFF,[early])["status"]=="delayed"


def test_benchmark_basis(db,book):
    p,c,_=book
    mark(db,c,DAY,55)
    db.add(PortfolioBenchmarkConfig(portfolio_id=p.id,benchmark_company_id=c.id,ticker=c.ticker,
        currency="USD",provider_name="Fixture",effective_from=OPEN))
    db.commit()
    result=preview_close(db,p,DAY,CUTOFF)["benchmark"]
    assert result["return_pct"]==10 and result["portfolio_pct"]==5 and result["difference_pp"]==-5
    assert preview_close(db,p,DAY,CUTOFF,"total_return")["benchmark"]["return_pct"] is None


def test_owner_api_cannot_overwrite_existing_close(client,db,book):
    p,c,opening=book
    price=mark(db,c,DAY,55)
    db.commit()
    path=f"/portfolios/{p.id}/close"
    assert client.get("/portfolios/88888/close",params={"session":str(DAY)}).status_code==404
    assert client.get(path,params={"session":str(DAY),"cutoff":"2031-01-01T00:00:00Z"}).status_code==422
    query={"session":str(DAY),"cutoff":CUTOFF.isoformat(),"basis":"price"}
    preview=client.get(path,params=query).json()["data"]
    save=dict(query,fingerprint=preview["fingerprint"],reason="Reconciled")
    assert client.post(path,json=save).status_code==200
    assert client.post(path,json=dict(save,fingerprint="0"*64)).status_code==409
    before=opening.payload_json
    assert record_daily_snapshot(db,p.id,OPEN).payload_json==before


def test_missing_fx_and_duplicate_activity(db,book):
    p,c,_=book
    mark(db,c,DAY,55)
    for _ in range(2):
        trade(db,p,None,"deposit",100)
    db.commit()
    assert "POSSIBLE_DUPLICATE_ACTIVITY" in preview_close(db,p,DAY,CUTOFF)["blockers"]
    p.base_currency="EUR"
    db.commit()
    assert "MISSING_CASH_FX" in preview_close(db,p,DAY,CUTOFF)["blockers"]


def test_sold_positions_and_duplicate_scenarios(db,book):
    from app.models import DcfAssumptionSet, DcfOutput, ValuationModel
    p,c,_=book
    mark(db,c,DAY,55)
    values=[]
    for index in range(2):
        m=ValuationModel(user_id=p.user_id,company_id=c.id,name="Mock Data")
        db.add(m)
        db.flush()
        assumptions=DcfAssumptionSet(valuation_model_id=m.id,cash_flow_currency="USD",discount_rate_currency="USD")
        db.add(assumptions)
        db.flush()
        db.add(DcfOutput(assumption_set_id=assumptions.id,intrinsic_value_per_share=60,created_at=datetime(2026,12,1)))
        db.commit()
        result=preview_close(db,p,DAY,CUTOFF)
        assert result["total"]==1050
        values.append(result["scenario"]["effect"])
    assert values==[50,None]
    trade(db,p,c,"sell",10,55)
    db.commit()
    assert preview_close(db,p,DAY,CUTOFF)["lines"]==[]


def test_failed_commit_does_not_leave_correction(db,book,monkeypatch):
    p,c,_=book
    mark(db,c,DAY,55)
    db.commit()
    row=preview_close(db,p,DAY,CUTOFF)
    def stop():
        db.flush()
        raise RuntimeError("Mock Data interrupted")
    with monkeypatch.context() as temp:
        temp.setattr(db,"commit",stop)
        with pytest.raises(RuntimeError):
            propose_close(db,p,DAY,CUTOFF,"price",row["fingerprint"],"Test interruption")
    db.rollback()
    assert not preview_close(db,p,DAY,CUTOFF)["history"]


def test_benchmark_search_identifies_the_exact_listing_and_requires_a_matched_basis(db, book, client):
    p, c, _ = book
    mark(db, c, DAY, 55)
    db.commit()
    endpoint = f"/portfolios/{p.id}/benchmark-series"
    assert client.get(endpoint, params={"ticker": "other"}).json()["data"]["series"] == []
    options = client.get(endpoint, params={"ticker":"xyz"}).json()["data"]
    item, = options["series"]
    assert item["company_id"] == c.id and item["observations"] == 2
    assert item["provider_name"] == "Fixture" and item["first"] == OPEN.isoformat()
    assert client.get("/portfolios/99999/benchmark-series?ticker=XYZ").status_code == 404
    payload = dict(portfolio_id=p.id, benchmark_company_id=c.id, ticker=c.ticker, currency="USD",
                   provider_name="Fixture", effective_from=OPEN.isoformat())
    path = "/portfolio-benchmarks"
    assert client.post(path,json={**payload,"ticker":"OTHER"}).status_code == 422
    config = client.post(path,json=payload).json()["data"]
    assert client.patch(path+"/"+str(config["id"]),json={"currency":"INR"}).status_code == 422
    result = preview_close(db, p, DAY, CUTOFF)["benchmark"]
    assert result["listing"]["company_id"] == c.id
    assert [m["price_id"] for m in result["marks"]] == result["sources"]
    assert [m["date"] for m in result["marks"]] == [OPEN.isoformat(), DAY.isoformat()]
    assert result["return_pct"] == 10
    closing = db.scalar(select(MarketPrice).where(MarketPrice.as_of_date==DAY))
    closing.adjustment_state = "unadjusted"
    closing.updated_at = closing.created_at + timedelta(seconds=1)
    db.commit()
    result = preview_close(db, p, DAY, CUTOFF)["benchmark"]
    assert result["return_pct"] is None and "basis" in result["reason"]


def test_benchmark_splits_and_missing_closes_withhold_misleading_spread(db, book):
    p, c, prior = book
    from app.services.portfolio_close import benchmark
    db.add(PortfolioBenchmarkConfig(portfolio_id=p.id, benchmark_company_id=c.id, ticker=c.ticker,
        currency="USD", provider_name="Fixture", effective_from=OPEN))
    db.commit()
    def read():
        return benchmark(db,p,prior,DAY,CUTOFF,"price",Decimal("1050"),[],True)
    assert read()["marks"][1]["status"] == "missing"
    mark(db,c,DAY,25)
    trade(db,p,c,"split",2)
    db.commit()
    assert read()["difference_pp"] is None and "share action" in read()["reason"]
