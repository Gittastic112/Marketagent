"""Mock Data. These paths never change holdings, journal entries or model versions."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.api.dependencies import get_current_user
from app.main import app
from app.models import Portfolio, PortfolioHolding
from test_workspace import research  # noqa: F401

BASE = "/cases"
TODAY = datetime.now(UTC).date()


def idea(client, **values):
    body = dict(request_id=str(uuid4()), observation="Mock Data changed mix", origin="Reading",
                question="Can margins last?", observed_on=str(TODAY))
    body.update(values)
    response = client.post(BASE, json=body)
    assert response.status_code == 201, response.text
    return response.json()["data"]


def preview(client, case, **values):
    path = f"/cases/{case['id']}"
    command = dict(revision=case["revision"], action=values)
    response = client.post(path + "/preview", json=command)
    assert response.status_code == 200, response.text
    return dict(**command, request_id=str(uuid4()), fingerprint=response.json()["data"]["fingerprint"])


def confirm(client, case, **values):
    command = preview(client, case, **values)
    response = client.post(f"/cases/{case['id']}/confirm", json=command)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_pass_watch_retry_reopen_and_owner(client, db):
    key = str(uuid4())
    case = idea(client, request_id=key)
    assert idea(client, request_id=key)["id"] == case["id"]
    path = BASE + "/" + case["id"]
    watch = dict(kind="decision", choice="watch", reason="Uncertain", next_test="Check margin", due=str(TODAY))
    cmd = preview(client, case, **watch)
    saved = client.post(path+"/confirm", json=cmd).json()["data"]
    assert client.post(path+"/confirm", json=cmd).json()["data"] == saved
    for _ in range(2):
        items = client.get(BASE).json()["data"]["items"]
        assert len(items) == 1 and items[0]["due_now"]
    assert client.post(path+"/confirm", json={**cmd,"request_id":str(uuid4())}).status_code == 409
    after = confirm(client, saved, kind="decision", choice="pass", reason="Too uncertain")
    db.expire_all()
    restored = client.get(path).json()["data"]
    assert restored["history"][1] == saved["history"][1]
    assert after["revision"] == 3 and not restored["due_now"]
    assert db.query(PortfolioHolding).count() == 0
    original = app.dependency_overrides[get_current_user]
    try:
        app.dependency_overrides[get_current_user] = lambda: {"id":"someone-else"}
        assert client.get(path).status_code == 404
        assert client.post(path+"/confirm", json=cmd).status_code == 404
        assert client.get(BASE).json()["data"]["items"] == []
    finally:
        app.dependency_overrides[get_current_user] = original


def test_held_stale_input_and_deliberate_choice(client, db, research):
    _, rows = research
    company = rows[0].company_id
    book = Portfolio(name="Mock Data book")
    db.add(book)
    db.flush()
    db.add(PortfolioHolding(portfolio_id=book.id, company_id=company, ticker="LAB", quantity=4, as_of_date=TODAY))
    db.commit()
    c = idea(client, company_id=company, portfolio_id=book.id)
    path = BASE+"/"+c["id"]
    assert c["ownership"] == "Held"
    cmd = preview(client,c,kind="decision",choice="investigate",reason="Cash mismatch",
                  next_test="Check cash",due=str(TODAY),contrary=f"fact.{rows[0].id}")
    rows[0].source_text = "Mock Data amendment"
    db.commit()
    assert client.post(path+"/confirm",json=cmd).status_code == 409
    assert db.query(PortfolioHolding).one().quantity == 4
    for bad in ({"kind":"decision","reason":"no"}, {"kind":"decision","choice":"watch","reason":"no"}):
        assert client.post(path+"/preview",json=dict(revision=1,action=bad)).status_code == 422
    assert client.post("/decisions", json=dict(company_id=company,decision_type=" ",rationale="no")).status_code == 422
    confirm(client,c,**cmd["action"])
    workspace = client.get(f"/workspace/{company}?portfolio_id={book.id}").json()["data"]
    assert workspace["preferred_source"] == f"fact.{rows[0].id}"
    book.user_id = "someone-else"
    db.commit()
    assert client.get(path).status_code == 404


def claim(rows, **change):
    fields = dict(kind="claim", thesis="Mock Data mix", business="Recurring contracts",
        driver="revenue", metric="revenue", baseline=f"fact.{rows[0].id}", unit="USD",
        period="annual", target=12, low=10, high=13, expires=str(TODAY+timedelta(days=360)),
        counter="Lost renewal", alternative="Price alone", peers="No suitable peer",
        support=f"fact.{rows[1].id}", contrary=f"fact.{rows[2].id}")
    return {**fields, **change}


def test_case_claim_editions_periods_and_changes(client,db,research):
    _, rows=research
    c=idea(client,company_id=rows[0].company_id)
    path=BASE+"/"+c["id"]
    for change in (dict(period="quarterly"),dict(unit="EUR"),dict(support="private.1"),dict(low=15)):
        assert client.post(path+"/preview",json=dict(revision=1,action=claim(rows,**change))).status_code in (404,422)
    c=confirm(client,c,**claim(rows))
    assert c["history"][-1]["independent_groups"]==1
    c=confirm(client,c,**claim(rows,thesis="Higher renewal"))
    rows[-1].source_text="Mock Data same amount, amended footnote"
    db.commit()
    changes=client.get(path).json()["data"]["claim_changes"]
    assert [r["revision"] for r in changes]==[2,3]
    c=confirm(client,c,**claim(rows,supersedes=2))
    assert len(c["history"])==4
    assert [r["revision"] for r in c["claim_changes"]]==[3]


def test_cited_financial_changes_dont_hide_prior_receipts(client,db,research):
    _,rows=research
    c=confirm(client,idea(client,company_id=rows[0].company_id),**claim(rows))
    path=BASE+"/"+c["id"]+"/financials"
    def report():
        res=client.get(path)
        assert res.status_code==200,res.text
        return res.json()["data"]
    first=report()
    assert first==report()
    assert len(first["rows"])==3
    assert all(x["claims"]==[2] for x in first["rows"])
    rows[1].source_text="Mock Data disclosed change"
    db.commit()
    changed=report()
    assert changed["rows"][0]["id"]==rows[1].id and changed["rows"][0]["status"]=="recheck"
    assert changed==report()


def test_forecast_reference_changed_driver_and_holds():
    from app.services.case_forecasts import path
    from test_dcf_sensitivity_basis import assumptions,reference
    import pytest
    row=assumptions()
    base=path(row,{})
    assert base["per_share"]==pytest.approx(reference())
    assert base["years"][0]["fcff"]==pytest.approx(53.125)
    stress=path(row,dict(growth_shift=-0.02))
    assert stress["years"][0]["revenue"]==pytest.approx(1080)
    assert stress["years"][1]["revenue"]==pytest.approx(1112.4)
    assert row.revenue_growth_years_json["1"]==0.1
    assert path(row,dict(terminal_growth_rate=0.10))["hold"]
    assert path(assumptions(debt=None),{})["hold"]
    assert path(row,{},"distressed")["hold"]


def test_close_requires_currency_listing_no_conflict_or_split(db,monkeypatch):
    from app.services import case_forecasts as forecasts
    from app.models import Company, MarketPrice
    from decimal import Decimal
    company=Company(name="Mock Data",ticker="TEST",currency="USD")
    db.add(company)
    db.flush()
    assert "seven" in forecasts.quote(db,"owner",company,TODAY)["status"]
    row=MarketPrice(company_id=company.id,ticker=company.ticker,currency="USD",price=Decimal(10),
                    price_type="close",as_of_date=TODAY)
    db.add(row)
    db.flush()
    for reason in ("conflicting","missing","provisional","no_session"):
        monkeypatch.setattr(forecasts,"select_mark",lambda *a:dict(status=reason))
        assert "price_id" not in forecasts.quote(db,"owner",company,TODAY)


def test_capital_comparison(client,db,research):
    from app.models import Company, MarketPrice, PortfolioSnapshot, PortfolioTransaction as Tx
    from app.services.portfolio_replay import METHOD, activity_input_hash
    company=research[1][0].company_id
    db.get(Company,company).currency="USD"
    older=Company(name="Mock Data legacy",ticker="OLD",currency="USD")
    book=Portfolio(name="Mock Data book")
    other=Portfolio(name="Second",base_currency="EUR")
    db.add_all([book,other,older])
    db.flush()
    start=TODAY-timedelta(days=1)
    trade=Tx(company_id=older.id,portfolio_id=book.id,ticker="OLD",transaction_type="buy",
             quantity=80,price=10,transaction_date=start)
    price=MarketPrice(company_id=older.id,ticker="OLD",price=10,currency="USD",price_type="close",as_of_date=start)
    db.add_all([trade,price])
    db.commit()
    db.refresh(trade)
    db.add(PortfolioSnapshot(portfolio_id=book.id,snapshot_date=start,total_portfolio_value=1000,total_cash=200,
        base_currency="USD",calculation_status="complete",holdings_count=1,priced_holdings_count=1,payload_json={
        "holdings":[dict(company_id=older.id,ticker="OLD",currency="USD",market_value_base=800,
            market_price_id=price.id,market_price=10,market_price_as_of=start.isoformat())],
        "replay_basis":dict(method=METHOD,status="complete",input_sha256=activity_input_hash([trade]),source_transaction_ids=[trade.id])}))
    db.commit()
    c=idea(client,company_id=company,portfolio_id=book.id)
    policy=dict(kind="policy",effective=str(TODAY),name="Mock Data policy",minimum_cash=100,max_weight=75,horizon=90)
    c=confirm(client,c,**policy)
    c=confirm(client,c,**dict(policy,max_weight=70))
    assert c["capital"]["policy"]["previous"] and c["capital"]["policy"]["benchmark"] is None
    other_case=idea(client,company_id=company,portfolio_id=other.id)
    assert not other_case["capital"]["policy"]
    test=dict(kind="allocation",amount=100,days=90,fee=2,currency="USD",appreciation=10,income=2,cash_rate=1,
              replace=older.id,foregone_total=3,shock="shared customer",loss=20,exposure={str(company):50,str(older.id):10})
    cmd=preview(client,c,**test)
    path=BASE+"/"+c["id"]
    for _ in range(2):
        saved=client.post(path+"/confirm",json=cmd).json()["data"]
    original,cash,replaced=saved["history"][-1]["rows"]
    assert original["total"]==1000 and original["known_loss"]==16
    assert (cash["total"],cash["cash"],cash["change"],cash["known_loss"])==(998,98,8.98,26)
    assert len(cash["conflicts"])==2
    assert replaced["change"]==6.94 and replaced["known_loss"]==23.96 and not replaced["conflicts"]
    assert db.query(Tx).count()==1 and db.query(PortfolioHolding).count()==0
    for item,days in [(saved,91),(other_case,90)]:
        assert client.post(BASE+"/"+item["id"]+"/preview",json=dict(revision=item["revision"],action=dict(test,days=days))).status_code==422
    loose=idea(client,company_id=company)
    standalone=confirm(client,loose,**dict(test,replace=None,foregone_total=None,amount=0,fee=0,exposure={}))
    assert standalone["history"][-1]["rows"][1]["change"]==0
    stale=preview(client,saved,**dict(test,exposure={}))
    price.price=11
    db.commit()
    assert "conflicting" in client.get(path).json()["data"]["capital"]["hold"]
    assert client.post(path+"/confirm",json=stale).status_code in (409,422)
    db.add(Tx(company_id=older.id,portfolio_id=book.id,ticker="OLD",transaction_type="split",quantity=2,transaction_date=TODAY))
    db.commit()
    assert "Share action" in client.get(path).json()["data"]["capital"]["hold"]


def test_memo_reopen_permission_and_conflict(client,db,research):
    from app.models import BriefSource
    _,rows=research
    company=rows[0].company_id
    book=Portfolio(name="Mock Data memo")
    db.add(book)
    db.flush()
    p=PortfolioHolding(portfolio_id=book.id,company_id=company,ticker="LAB",quantity=5,as_of_date=TODAY)
    db.add(p)
    db.commit()
    c=confirm(client,idea(client,company_id=company,portfolio_id=book.id),**claim(rows))
    path=BASE+"/"+c["id"]
    action=dict(kind="decision",choice="pass",reason="Mock Data original",support="private.2",version=1)
    stale=preview(client,c,**action)
    rows[0].source_text="Changed text"
    db.commit()
    assert client.post(path+"/confirm",json=stale).status_code==409
    cmd=preview(client,c,**action)
    other=preview(client,c,**dict(action,reason="different"))
    for _ in range(2):
        c=client.post(path+"/confirm",json=cmd).json()["data"]
    assert client.post(path+"/confirm",json=other).status_code==409
    export=path+"/decisions/3/export"
    original=client.get(export).json()["data"]
    assert "Restricted" not in str(original)
    assert original["attached"][0]["revision"]==2
    assert "Changed" in str(original["current_checks"])
    db.get(BriefSource,2).archived_at=datetime.now(UTC)
    p.quantity=8
    db.commit()
    c=confirm(client,c,kind="decision",choice="pass",reason="New rationale")
    assert "Restricted" not in client.get(path).text
    reopened=client.get(export).json()["data"]
    assert reopened["decision"]==original["decision"]
    assert "Unavailable" in str(reopened["current_checks"])
    assert "positions" in reopened["changed_since"] and "positions" in c["history"][-1]["changed"]
    assert client.get(path+"/decisions/2/export").status_code==404
    override=app.dependency_overrides[get_current_user]
    try:
        app.dependency_overrides[get_current_user]=lambda:{"id":"other"}
        assert client.get(export).status_code==404
    finally:
        app.dependency_overrides[get_current_user]=override


def test_memo_price_model_and_claim_drift(client,db,research,monkeypatch):
    from app.models import DcfAssumptionSet,MarketPrice
    from app.services import case_forecasts
    _,rows=research
    company=rows[0].company_id
    mark=MarketPrice(ticker="LAB",company_id=company,price=25,currency="USD",as_of_date=TODAY)
    db.add(mark)
    db.commit()
    quote=dict(ticker=mark.ticker,price_id=mark.id,price="25",as_of=str(TODAY),currency="USD",adjustment=mark.adjustment_state)
    monkeypatch.setattr(case_forecasts,"forecast",lambda *args:dict(paths={},quote=quote))
    c=confirm(client,idea(client,company_id=company),**claim(rows))
    c=confirm(client,c,kind="forecast",version=1,central={},stress=dict(cash=1),favorable=dict(cash=2),
              reason="Mock Data",failure="Mock Data")
    c=confirm(client,c,kind="decision",choice="pass",version=1,reason="Mock Data")
    path=BASE+"/"+c["id"]+"/decisions/4/export"
    before=client.get(path).json()["data"]
    mark.price=27
    db.get(DcfAssumptionSet,1).cash=11
    db.commit()
    confirm(client,c,**claim(rows,supersedes=2,thesis="Mock Data corrected"))
    after=client.get(path).json()["data"]
    assert {"model","quote","references"}<=set(after["changed_since"])
    assert before["decision"]==after["decision"] and before["attached"]==after["attached"]


def monitored(client,db,rows,book=None,**overrides):
    from app.models import CaseRevision
    row=rows[0]
    baseline=TODAY-timedelta(days=365)
    row.source_locator_json={**row.source_locator_json,"namespace":"gaap","basis":"GAAP","consolidation":"group",
        "dimensions":{},"start":str(baseline-timedelta(days=364)),"end":str(baseline),"accession":"mock1","decimals":"INF"}
    db.commit()
    c=idea(client,company_id=row.company_id,portfolio_id=book)
    c=confirm(client,c,**claim(rows,**overrides))
    # Advance the fixture relative to a frozen decision day without changing the machine clock.
    for item in db.query(CaseRevision).filter_by(case_id=c["id"]):
        item.created_at=datetime.now(UTC)-timedelta(days=2)
    db.commit()
    return confirm(client,c,kind="watch",claim=2,end=str(TODAY),direction="at_least",threshold=12,
                   scope="held" if book else "research")


def disclose(db,rows,value=9,days=364,**fields):
    from app.models import RawDocument,FinancialExtractionCandidate
    old=rows[0]
    from app.services.fact_comparison import digest
    content=digest(value,days,fields)
    doc=db.query(RawDocument).filter_by(content_hash=content).first()
    if not doc:
        doc=RawDocument(company_id=old.company_id,source_id=db.get(RawDocument,old.raw_document_id).source_id,
            title="Mock Data filing",url="https://data.sec.gov/mock",document_type="xbrl_facts",
            content_hash=content,published_at=datetime.now(UTC),ingested_at=datetime.now(UTC))
        db.add(doc)
        db.flush()
    loc={**old.source_locator_json,"filed":str(TODAY),"accession":"mock2","start":str(TODAY-timedelta(days=days)),
         "end":str(TODAY),**fields}
    row=FinancialExtractionCandidate(company_id=old.company_id,raw_document_id=doc.id,metric_code="revenue",
        value=value,reported_label="Revenue",unit="USD",period_type="annual",fiscal_year=TODAY.year,
        source_text="Mock Data disclosed",source_locator_json=loc)
    db.add(row)
    db.commit()
    return row


def test_local_receipts_changed_only_once(client,db,research):
    _,rows=research
    case=monitored(client,db,rows)
    def status():
        return client.get(BASE+"/"+case["id"]).json()["data"]["checks"][0]
    assert status()["status"]=="Pending" and status()["coverage"]["mode"]=="off"
    disclose(db,rows,days=181)
    assert status()["status"]=="Unanswerable"
    disclose(db,rows,preliminary=True)
    assert status()["status"]=="Review preliminary"
    disclose(db,rows)
    assert status()["status"]=="Breached"
    for _ in range(2):
        tasks=[r for r in client.get(BASE).json()["data"]["items"] if r.get("reopen")]
        assert len(tasks)==1 and "Breached" in tasks[0]["reopen"]
    case=confirm(client,case,kind="resolve",watch=3,resolution="retain",rationale="Check costs")
    disclose(db,rows)
    assert not status()["attention"]
    disclose(db,rows,value=13,form="10-K/A")
    assert status()["attention"] and status()["status"]=="Met"
    case=confirm(client,case,kind="resolve",watch=3,resolution="revise",threshold=14,rationale="New test")
    assert status()["status"]=="Breached"
    rows[1].source_text="A changed narrative"
    db.commit()
    assert status()["status"]=="Cited evidence changed"
    case=confirm(client,case,kind="resolve",watch=3,resolution="revoke",rationale="Stop")
    assert case["checks"]==[] and not client.get(BASE).json()["data"]["items"][0].get("reopen")
    assert case["history"][2]["threshold"]==12


def test_held_watch_pauses_on_sale_or_listing_change(client,db,research):
    from app.models import Company
    _,rows=research
    book=Portfolio(name="Mock Data")
    db.add(book)
    db.flush()
    pos=PortfolioHolding(portfolio_id=book.id,company_id=rows[0].company_id,ticker="LAB",quantity=1,as_of_date=TODAY)
    db.add(pos)
    db.commit()
    c=monitored(client,db,rows,book.id)
    pos.quantity=0
    db.commit()
    path=BASE+"/"+c["id"]
    assert "no recorded holding" in client.get(path).json()["data"]["checks"][0]["status"]
    db.get(Company,pos.company_id).ticker="OTHER"
    db.commit()
    assert "listing changed" in client.get(path).json()["data"]["checks"][0]["status"]
    assert not confirm(client,c,kind="resolve",watch=3,resolution="retire",rationale="Moved")["checks"]


def test_missed_period_expiry_and_non_reliance(client,db,research):
    from app.services import case_watch
    _,rows=research
    c=monitored(client,db,rows)
    m=case_watch.current(c["history"])[0]
    test=c["history"][1]
    assert c["checks"][0]["coverage"]["stale"]
    def check(m,test):
        return case_watch.inspect(db,"admin_user_id_fallback",c,m,test,TODAY,{},[])["status"]
    assert check(dict(m,end=str(TODAY-timedelta(days=1))),test).startswith("Overdue")
    assert check(m,dict(test,expires="2020-01-01"))=="Expired"
    disclose(db,rows,non_reliance=True)
    assert check(m,test)=="Review non_reliance"


def test_score_freezes_first_actual_and_keeps_corrections(client,db,research):
    from app.models import RawDocument
    from app.services import case_learning
    _,rows=research
    c=monitored(client,db,rows)
    path=BASE+"/"+c["id"]
    def read():
        return client.get(path).json()["data"]
    assert not read()["scores"]["count"]
    bad=disclose(db,rows,consolidation="different")
    assert not read()["scores"]["count"]
    pending=disclose(db,rows,value=11)
    doc=db.get(RawDocument,pending.raw_document_id)
    doc.published_at=datetime.now(UTC)+timedelta(days=1)
    db.commit()
    assert not read()["scores"]["count"]
    doc.published_at=datetime.now(UTC)
    db.commit()
    c=read()
    first=c["scores"]["rows"][0]
    assert first["error"]==1 and first["covered"] and c["scores"]["better"]==1
    assert not case_learning.scores(c,TODAY-timedelta(days=1))["count"]
    c=confirm(client,c,kind="resolve",watch=3,resolution="retain",rationale="Keep this")
    disclose(db,rows,value=11)
    disclose(db,rows,value=15,form="10-K/A")
    c=read()
    r=c["scores"]["rows"][0]
    assert r["first"]==first["first"] and r["latest_error"]==-3 and len(r["corrections"])==1
    c["history"].append(dict(c["history"][2],revision=5))
    c["checks"].append(dict(c["checks"][0],watch=5))
    pooled=case_learning.scores(c,TODAY)
    assert pooled["count"]==1 and pooled["rows"][1]["hold"]=="Event family already counted"
    assert bad.id!=pending.id


def test_price_and_process_are_independent(client,db):
    c=confirm(client,idea(client),kind="decision",choice="pass",reason="Mock Data")
    args=dict(kind="checkpoint",decision=2,on=str(TODAY),assessment="supported",reasoning="Contracts renewed",
              lesson="Test the starting price",outcome=dict(currency="USD",source="Mock Data",opening=100,
              ending=80,flows=0,distributions=1,costs=2,operating=5,repricing=-24,benchmark="Mock Data",benchmark_return=4))
    c=confirm(client,c,**args)
    strong=c["history"][-1]
    assert strong["basis"]=="Hypothetical" and strong["performance"]["net"]==-21
    assert strong["performance"]["relative_points"]==-25 and strong["performance"]["residual"]==-1
    c=confirm(client,c,**dict(args,assessment="weakened",reasoning="Customers lost",
        outcome=dict(args["outcome"],ending=130,benchmark=None,benchmark_return=None)))
    assert c["history"][-1]["performance"]["net"]==29 and c["history"][-2]==strong
    c=confirm(client,c,**dict(args,outcome=dict(args["outcome"],costs=None,flows=10)))
    result=c["history"][-1]["performance"]
    assert result["net"] is None and result["return_pct"] is None and len(result["gaps"])==2
    assert client.post(BASE+"/"+c["id"]+"/preview",json=dict(revision=5,action=dict(args,
        on=str(TODAY+timedelta(days=1))))).status_code==422


def test_add_portfolio_to_research_only_case_preserves_decision(client,db,research):
    _,rows=research
    book=Portfolio(name="Mock Data late context")
    db.add(book)
    db.commit()
    c=confirm(client,idea(client,company_id=rows[0].company_id),kind="decision",choice="pass",reason="Initial")
    linked=confirm(client,c,kind="listing",company_id=c["company_id"],portfolio_id=book.id)
    assert linked["portfolio_id"]==book.id and linked["history"][1]["context"]["portfolio"] is None
    assert linked["history"][1]==c["history"][1]
    assert client.post(BASE+"/"+linked["id"]+"/preview",json=dict(revision=3,action=dict(kind="listing",
        company_id=c["company_id"],portfolio_id=book.id))).status_code==409
