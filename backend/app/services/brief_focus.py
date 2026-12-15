"""Current, private attention list. Never mix it into a saved brief snapshot."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.models import Company, Event, Portfolio, PortfolioHolding, ThesisNote
from app.models.research_list import CompanyResearchList, CompanyResearchListMember
from app.services.morning_briefing_engine import reviewed_coverage_end
from app.services.brief_relevance import MODEL, alert_decision, decisions as current_decisions, is_mock, logs, rank_developments, record_exposure, review_progress
from app.models import Alert, RawDocument, Source, RelevanceRecord
from app.models.user import User
from app.services.review_decisions import review_decisions


def brief_focus(db, user_id, portfolio_id=None, *, expose=None):
    now = datetime.now(UTC)
    last = reviewed_coverage_end(db, user_id, now)
    start = last or now - timedelta(days=7)
    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    portfolios = select(Portfolio.id).where(Portfolio.user_id == user_id)
    if portfolio_id is not None:
        portfolios = portfolios.where(Portfolio.id == portfolio_id)
        if db.scalar(portfolios) is None:
            raise LookupError("Portfolio not found")
    held = set(db.scalars(select(PortfolioHolding.company_id).where(
        PortfolioHolding.portfolio_id.in_(portfolios), PortfolioHolding.company_id.is_not(None),
        PortfolioHolding.quantity != 0)))
    watched = set(db.scalars(select(CompanyResearchListMember.company_id).join(CompanyResearchList).where(
        CompanyResearchList.user_id == user_id, CompanyResearchList.archived.is_(False))))
    theses = set(db.scalars(select(ThesisNote.company_id).where(
        ThesisNote.user_id == user_id, ThesisNote.status == "active")))
    scope = held if portfolio_id is not None else held | watched | theses
    result = dict(as_of=now, window_start=start, since_review=bool(last), company_count=len(scope),
                  training_count=0, personalized=False, method=MODEL, event_count=0, events=[], decision_count=0, decisions=[])
    if not scope:
        if expose is not None:
            raise ValueError
        return result
    queue = review_decisions(db, user_id, view="decisions", state="needs_review", limit=5, focus_ids=scope,
                             portfolio_id=portfolio_id)
    decisions = []
    for group in queue["groups"]:
        item = group["members"][0].copy()
        if group["count"] > 1:
            item["title"] = f'{group["count"]} matching financial records · inspect before review'
        decisions.append(item)
    result.update(decision_count=queue["group_total"], decisions=decisions)
    query = (select(Event.id, Event.raw_document_id, Event.title, Event.company_id, Event.event_type, Event.information_speed, Event.created_at, Event.priority_score,
                    Company.ticker, Company.name, func.count().over().label("total"), Source.source_type,
                    RawDocument.title.label("document_title"), RawDocument.raw_payload_json["is_mock"].as_boolean().label("mock_flag"))
             .join(Company, Company.id == Event.company_id)
             .outerjoin(RawDocument,Event.raw_document_id==RawDocument.id).outerjoin(Source,RawDocument.source_id==Source.id)
             .where(Event.company_id.in_(scope), Event.created_at > start, Event.created_at <= now,
                    Event.priority_score >= 50)
             .order_by(Event.priority_score.desc(), Event.created_at.desc(), Event.id.desc()).limit(100))
    groups = [("Holding", held), ("Active thesis", theses), ("Research list", watched)]
    candidates = {row.id: row for row in db.execute(query)}
    for event in candidates.values():
        result["event_count"] = event.total
        reasons = [label for label, ids in groups if event.company_id in ids]
        mock = is_mock(event)
        result["events"].append(dict(id=event.id, title=event.title, ticker=event.ticker,
            recorded_at=event.created_at, priority=event.priority_score, reasons=reasons,
            href=f"/events/{event.id}/evidence-resolution", claim_type="Mock Data" if mock else "Source Summary"))
    result["events"].sort(key=lambda e: (e["priority"] >= 80, "Holding" in e["reasons"],
        "Active thesis" in e["reasons"], e["priority"]), reverse=True)
    records=rank_developments(db, user_id, scope, now, candidates, result, portfolio_id)
    if expose is not None:
        item=record_exposure(db,user_id,result,candidates,expose,portfolio_id,now,records)
        db.flush()
        reviews=result["evaluation"]["comparisons"]
        if item.details["sample"] and not any(r.id == item.id for r in records):
            reviews=review_progress(db, [*records, item], scope, now, portfolio_id)["comparisons"]
        first=next((r for r in reviews if r["remaining"]), None)
        return dict(id=item.id, review_id=first["id"] if first else None,
                    sample=[i["id"] for i in first["items"]] if first else [], comparisons=reviews)
    return result


def alert_ratings(db,owner):
    now=datetime.now(UTC)
    ids=set(db.scalars(select(Alert.event_id).where(Alert.user_id==owner,Alert.event_id.is_not(None))))
    return {str(i):dict(rating=action,rated_at=at.isoformat()) for i,(at,_,action) in
            current_decisions(db,owner,now,logs(db,owner,now),event_ids=ids).items()}


def change_relevance(db,owner,command):
    now=datetime.now(UTC)
    db.scalar(select(User.id).where(User.id==owner).with_for_update())
    action,ident=command.action,command.event_id
    if action=="expose":
        item=brief_focus(db,owner,command.portfolio_id,expose=command.shown)
        db.commit()
        return item
    if action=="assisted":
        original=next((r for r in logs(db,owner,now) if r.id==command.exposure_id and r.kind=="exposure"
                       and r.details.get("portfolio_id")==command.portfolio_id),None)
        if not original:
            raise LookupError
        existing=db.scalar(select(RelevanceRecord.id).where(RelevanceRecord.user_id==owner,
            RelevanceRecord.dedupe=="assisted/"+str(original.id)))
        if not existing:
            db.add(RelevanceRecord(user_id=owner,kind="trial",action="assisted",created_at=now,
                details={"exposure":original.id},dedupe="assisted/"+str(original.id)))
    elif action in ("standard","reset","enable"):
        if action=="enable" and not brief_focus(db,owner).get("evaluation",{}).get("can_enable"):
            raise ValueError
        db.add(RelevanceRecord(user_id=owner,kind="preference",action=action,created_at=now,details={}))
    else:
        if not ident:
            raise LookupError
        if command.exposure_id:
            report=brief_focus(db,owner,command.portfolio_id)
            comparisons=report.get("evaluation",{}).get("comparisons",[])
            if command.alert_id or not any(row["id"] == command.exposure_id and
                    ident in {entry["id"] for entry in row["items"]} for row in comparisons):
                raise LookupError
        if command.alert_id:
            match=db.scalar(select(Alert.id).join(Event,Alert.event_id==Event.id).where(
                Alert.user_id==owner,Alert.id==command.alert_id,Alert.event_id==ident,
                Alert.company_id.is_(None)|(Alert.company_id==Event.company_id)))
            if not match:
                raise LookupError
        elif not command.exposure_id and ident not in [e["id"] for e in brief_focus(db,owner,command.portfolio_id)["events"]]:
            raise LookupError
        alert_decision(db,owner,ident,action,command.alert_id,command.exposure_id,now)
    db.commit()
    return dict(action=action)
