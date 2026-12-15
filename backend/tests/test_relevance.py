"""Owner-scoped, local ranking. Labels below are Mock Data and never performance evidence."""
from datetime import UTC,datetime,timedelta

from sqlalchemy import select

from app.models import Alert,Company,Event,Portfolio,PortfolioHolding,User
from app.models.relevance import RelevanceRecord
from app.services.relevance_evaluation import evaluate_days

PATH="/daily-brief/relevance"


def seed(db):
    now=datetime.now(UTC)-timedelta(minutes=1)
    company=Company(ticker="RLT",name="Mock Data relevance")
    p=Portfolio(name="Mock Data relevance")
    db.add_all([company,p,User(id="second",email="second@example.invalid")])
    db.flush()
    db.add(PortfolioHolding(portfolio_id=p.id,company_id=company.id,ticker=company.ticker,
                            quantity=1,as_of_date=now.date()))
    events=[]
    for i in range(6):
        row=Event(company_id=company.id,title=f"Mock Data notice {i}",priority_score=77-i,
                  event_type="news",information_speed="slow",created_at=now-timedelta(days=1))
        db.add(row)
        db.flush()
        events.append(row)
        db.add(Alert(company_id=company.id,event_id=row.id,title="Mock Data reviewed",alert_type="manual",
                     review_status="useful" if i%2 else "not_useful",reviewed_at=now,created_at=now))
    db.commit()
    return p,events


def focus(client):
    return client.get("/daily-brief/focus").json()["data"]


def test_ratings_survive_one_and_five_hundred_unread_rows(client,db):
    p,events=seed(db)
    assert focus(client)["training_count"]==6
    now=datetime.now(UTC)-timedelta(seconds=5)
    for n in [1,500]:
        for _ in range(n):
            latest=Alert(company_id=events[0].company_id,event_id=events[0].id,title="Mock Data unread",
                         alert_type="manual",created_at=now)
            db.add(latest)
        db.commit()
        result=focus(client)
        assert result["training_count"]==6
        assert result["events"][0]["alert_id"]==latest.id
        assert result["events"][0]["rating"]=="not_useful"
        assert result["events"][0]["rated_at"] and not result["personalized"]
    db.add(Alert(company_id=events[0].company_id,event_id=events[0].id,user_id="second",title="Mock Data other",
                 alert_type="manual",review_status="useful",reviewed_at=now))
    db.commit()
    assert focus(client)["events"][0]["rating"]=="not_useful"


def test_withdraw_correction_same_time_expiry_and_scope(client,db):
    _,events=seed(db)
    event=events[0]
    for decision,count in [("useful",6),("withdraw",5),("not_useful",6),("duplicate",5),("wrong_source",5)]:
        response=client.post(PATH,json=dict(action=decision,event_id=event.id))
        assert response.status_code==200
        assert focus(client)["training_count"]==count
    assert client.post(PATH,json=dict(action="useful",event_id=999999)).status_code==404
    assert client.post(PATH,json=dict(action="enable")).status_code==409
    assert db.get(Event,event.id).priority_score==77
    assert len(db.scalars(select(RelevanceRecord).where(RelevanceRecord.kind=="decision")).all())==5
    for row in db.scalars(select(Alert)):
        row.reviewed_at=datetime.now(UTC)-timedelta(days=181)
    db.commit()
    assert focus(client)["training_count"]==0


def test_frozen_candidate_order_repeat_and_reset(client,db):
    _,events=seed(db)
    report=focus(client)
    assert not db.scalar(select(RelevanceRecord.id))
    ids=[r["id"] for r in report["events"]][:5]
    payload=dict(action="expose",shown=ids)
    a=client.post(PATH,json=payload)
    b=client.post(PATH,json=payload)
    assert a.status_code==200 and a.json()["data"]["id"]==b.json()["data"]["id"]
    assert client.post(PATH,json=dict(payload,shown=ids[::-1])).status_code==409
    assert client.post(PATH,json={"action":"reset"}).status_code==200
    assert focus(client)["training_count"]==0


def test_evaluation_needs_complete_fresh_judgments_and_stops_on_reversal():
    def day(i,reverse=False):
        return dict(day=str(i),standard=2,simple=3,learned=1 if reverse else 4,misses=[],labels={10*i+j:j%2 for j in range(7)})
    assert not evaluate_days([])["eligible"]
    assert not evaluate_days([day(1)])["eligible"]
    assert evaluate_days([day(i) for i in range(31)])["eligible"]
    bad=[day(i,i>=35) for i in range(45)]
    assert not evaluate_days(bad)["eligible"]
    bad[0]["misses"]=[1]
    assert evaluate_days(bad)["protected_misses"]==1


def test_linked_alert_and_brief_share_history_without_review_changes(client,db):
    _,events=seed(db)
    event=events[0]
    alert=db.scalar(select(Alert).where(Alert.event_id==event.id))
    original=alert.review_status
    assert client.post(PATH,json=dict(event_id=event.id,alert_id=alert.id,action="useful")).status_code==200
    assert focus(client)["events"][0]["rating"]=="useful"
    db.refresh(alert)
    assert alert.review_status==original
    assert client.post(PATH,json=dict(event_id=event.id,action="withdraw")).status_code==200
    assert client.get(PATH).json()["data"][str(event.id)]["rating"]=="withdraw"
    assert client.post(PATH,json=dict(event_id=events[1].id,alert_id=alert.id,action="useful")).status_code==404
    assert client.patch("/alerts/"+str(alert.id),json=dict(review_status="useful")).status_code==200
    assert focus(client)["training_count"]==6


def test_random_comparison_persists_before_ratings_and_holds_out_families(client,db):
    _,events=seed(db)
    db.get(Company,events[0].company_id).name="Issuer"
    for index,e in enumerate(events):
        e.title="Unseen "+chr(65+index)
    for a in db.scalars(select(Alert)):
        a.review_status="unreviewed"
    db.commit()
    state=focus(client)
    # Mock Data account. This isolated harness exercises the genuine-cohort branch only.
    payload=dict(action="expose",shown=[e["id"] for e in state["events"]][:5])
    receipt=client.post(PATH,json=payload).json()["data"]
    assert len(receipt["sample"])==6
    assert focus(client)["evaluation"]["missing"]==6
    for ident in receipt["sample"]:
        response=client.post(PATH,json=dict(event_id=ident,action="useful",exposure_id=receipt["id"]))
        assert response.status_code==200
    after=focus(client)
    assert after["evaluation"]["days"]==1 and after["evaluation"]["judged"]==6
    assert after["evaluation"]["fitting_count"]==0 and not after["personalized"]


def test_tied_decisions_and_same_family_holdout(db,client):
    p,events=seed(db)
    first=events[0]
    common=datetime.now(UTC)-timedelta(seconds=2)
    for status in ("not_useful","useful"):
        db.add(Alert(company_id=first.company_id,event_id=first.id,title="Mock Data tied",
                     review_status=status,reviewed_at=common,created_at=common,alert_type="manual"))
    db.commit()
    state=focus(client)
    assert state["events"][0]["rating"]=="useful"
    assert state["evaluation"]["fitting_count"]==0
    assert client.post(PATH,json=dict(action="duplicate",event_id=first.id)).status_code==200
    assert focus(client)["training_count"]==5


def test_flagged_source_is_not_mixed_with_ordinary_candidates(db,client):
    from app.models import RawDocument,Source
    p,events=seed(db)
    company=db.get(Company,events[0].company_id)
    company.name="Example issuer"
    source=Source(name="Controlled",source_type="fixture")
    db.add(source)
    db.flush()
    doc=RawDocument(company_id=company.id,source_id=source.id,document_type="filing",title="Statement",content_hash="controlled")
    db.add(doc)
    db.flush()
    for row in events:
        row.title="Reported earnings"
        row.raw_document_id=doc.id
    db.commit()
    state=focus(client)
    assert state["mock_training_count"]==6
    assert all(e["claim_type"]=="Mock Data" for e in state["events"])
    assert not state["personalized"]


def independent_sample(client, db):
    """Mock Data harness for the comparison code path only."""
    portfolio, events = seed(db)
    db.get(Company,events[0].company_id).name = "Issuer"
    for index, event in enumerate(events):
        event.title = "Independent " + chr(65 + index)
    for alert in db.scalars(select(Alert)):
        alert.review_status = "unreviewed"
    db.commit()
    shown = [item["id"] for item in focus(client)["events"]][:5]
    receipt = client.post(PATH,json={"action":"expose","shown":shown}).json()["data"]
    return portfolio, events, receipt


def test_resume_frozen_order_past_midnight_outside_current_list_and_after_reset(client, db, monkeypatch):
    portfolio, events, receipt = independent_sample(client, db)
    item = db.get(RelevanceRecord, receipt["review_id"])
    item.created_at = datetime.now(UTC) - timedelta(days=1)
    for event in events:
        event.created_at = item.created_at - timedelta(minutes=5)
    db.commit()
    monkeypatch.setattr("app.services.brief_focus.reviewed_coverage_end", lambda *args: datetime.now(UTC)-timedelta(minutes=3))
    state = focus(client)
    assert not state["events"]
    review, = state["evaluation"]["comparisons"]
    assert [r["id"] for r in review["items"]] == receipt["sample"] and review["remaining"] == 6
    vote = dict(exposure_id=item.id, action="useful", event_id=receipt["sample"][0])
    assert client.post(PATH,json=dict(vote,portfolio_id=portfolio.id)).status_code == 404
    assert client.post(PATH,json=vote).status_code == 200
    current = focus(client)["evaluation"]["comparisons"][0]
    assert current["remaining"] == 5 and current["items"][0]["rating"] == "useful"
    assert client.post(PATH,json=dict(vote,action="withdraw")).status_code == 200
    assert focus(client)["evaluation"]["comparisons"][0]["remaining"] == 6
    assert client.post(PATH,json={"action":"reset"}).status_code == 200
    assert focus(client)["evaluation"]["comparisons"] == []
    assert client.post(PATH,json=vote).status_code == 404


def test_expired_or_edited_review_cannot_supply_a_label(client, db):
    _, events, receipt = independent_sample(client, db)
    record = db.get(RelevanceRecord, receipt["review_id"])
    vote = dict(exposure_id=record.id, action="useful", event_id=events[0].id)
    events[0].title += " revised"
    db.commit()
    assert not focus(client)["evaluation"]["comparisons"]
    assert client.post(PATH,json=vote).status_code == 404
    events[0].title = events[0].title.removesuffix(" revised")
    record.created_at = datetime.now(UTC)-timedelta(days=8)
    db.commit()
    assert not focus(client)["evaluation"]["comparisons"]
    assert client.post(PATH,json=vote).status_code == 404
    assert not db.scalar(select(RelevanceRecord.id).where(RelevanceRecord.kind=="decision"))


def test_post_reset_display_cannot_reuse_a_pre_reset_receipt(client, db):
    _, _, receipt = independent_sample(client, db)
    assert client.post(PATH, json={"action":"reset"}).status_code == 200
    shown = [row["id"] for row in focus(client)["events"]][:5]
    new = client.post(PATH, json=dict(action="expose", shown=shown)).json()["data"]
    assert new["review_id"] != receipt["review_id"] and new["review_id"] == new["id"]
    assert len(new["comparisons"]) == 1
    assert client.post(PATH,json=dict(action="useful",event_id=shown[0],
                                      exposure_id=receipt["review_id"])).status_code == 404
