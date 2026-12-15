"""Small, owner-local classifier. Uses recorded relevance labels, never financial outcomes."""
from collections import Counter
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
from random import Random
from math import exp, tanh
import re

from sqlalchemy import func, select

from app.models import Alert, Company, Event, RawDocument, Source, RelevanceRecord as Log
from app.services.relevance_evaluation import evaluate_exposures, utc

MODEL = "local-logistic-v2"
FEATURES = "issuer-type-speed-headline-v1"
RATINGS = {"useful": 1, "not_useful": 0}
FLAGS = {"false_positive","duplicate","wrong_source"}


def is_mock(event):
    return ("mock data" in (event.title+" "+(event.name or "")+" "+(getattr(event,"document_title","") or "")).lower()
            or (getattr(event,"source_type","") or "").lower() in ("mock","mock_data","fixture","demo")
            or getattr(event,"mock_flag",False) is True)


def _features(event):
    # Bounded binary features prevent repetition in a headline from dominating the fit.
    tokens = dict.fromkeys(re.findall(r"[a-z]{4,32}", event.title.lower()))
    return [("company", event.company_id), ("event type", event.event_type), ("speed", event.information_speed),
            *(("headline", word) for word in list(tokens)[:12])]


def _fit(examples):
    counts = Counter(label for _, label in examples.values())
    if len(examples) < 6 or min(counts[0], counts[1]) < 2:
        return None
    weights = Counter()
    for _ in range(30):
        gradient = Counter()
        for features, label in examples.values():
            logit = sum(weights[x] for x in features)
            residual = (label - 1 / (1 + exp(-max(-30, min(30, logit))))) / (2 * counts[label])
            for feature in features:
                gradient[feature] += residual
        for feature, delta in gradient.items():
            weights[feature] += 0.25 * (delta - 0.15 * weights[feature])
    return weights


def family(event):
    if getattr(event,"raw_document_id",None):
        return f"document/{event.raw_document_id}"
    key=(event.company_id,event.event_type,re.sub(r"\d+","#",event.title.lower()).strip())
    return sha256(repr(key).encode()).hexdigest()


def tier(item):
    return item["priority"]>=80,"Holding" in item["reasons"],"Active thesis" in item["reasons"]


def compare_orders(items,candidates,training,fit):
    """Both challengers preserve the priority, holding and thesis tiers and source scores."""
    freq=Counter()
    likes=Counter()
    for features,value in training.values():
        kind=next(v for k,v in features if k=="event type")
        freq[kind]+=1
        likes[kind]+=value
    shifts={}
    simple={}
    for item in items:
        event=candidates[item["id"]]
        features=_features(event)
        kind=event.event_type
        simple[event.id]=10*(2*(likes[kind]+1)/(freq[kind]+2)-1)
        shift=round(10*tanh(sum(fit[x] for x in features)),2) if fit and event.id not in training else 0
        shifts[event.id]=shift if abs(shift)>=1 else 0
        if shifts[event.id]:
            top=max(features,key=lambda x:fit[x]*(1 if shift>0 else -1))
            item["effect"]=("Higher" if shift>0 else "Lower")+f" weighting from {top[0]} feedback"
    def ordered(delta):
        order=sorted(items,key=lambda i:(tier(i),i["priority"]+delta[i["id"]]),reverse=True)
        return order
    return ordered(simple),ordered(shifts)


def logs(db,owner,now):
    rows=list(db.scalars(select(Log).where(Log.user_id==owner,Log.created_at<=now,
        Log.created_at>=now-timedelta(days=180)).order_by(Log.created_at,Log.id)))
    marker=next((i for i,r in reversed(list(enumerate(rows))) if r.action=="reset"),0)
    return rows[marker:]


def decisions(db,owner,now,records,scope=None,event_ids=None):
    start=max([now-timedelta(days=180)]+[utc(r.created_at) for r in records if r.action=="reset"])
    at=func.coalesce(Alert.reviewed_at,Alert.created_at)
    query=(select(Alert.event_id,Alert.id,Alert.review_status,at.label("at")).join(Event,Event.id==Alert.event_id)
           .where(Alert.user_id==owner,Event.created_at<=now,Alert.created_at<=now,at>start,at<=now,
                  (Alert.company_id.is_(None)|(Alert.company_id==Event.company_id)),
                  Alert.review_status.in_((*RATINGS,*FLAGS))))
    if scope is not None:
        query=query.where(Event.company_id.in_(scope))
    if event_ids is not None:
        query=query.where(Event.id.in_(event_ids))
    latest={}
    for row in db.execute(query.order_by(at,Alert.id)):
        latest[row.event_id]=(utc(row.at),row.id,row.review_status)
    trials={r.details["exposure"] for r in records if r.kind=="trial" and r.action=="assisted"}
    for r in records:
        if r.details.get("exposure") in trials:
            continue
        if r.kind!="decision" or (event_ids is not None and r.event_id not in event_ids):
            continue
        when=utc(r.created_at)
        if r.event_id not in latest or latest[r.event_id][0]<=when:
            latest[r.event_id]=(when,r.id,r.action)
    return latest


def _event_version(event):
    # Hash the reviewed inputs so a headline change within the same document also invalidates a card.
    return sha256(json.dumps([event.id, event.company_id, event.raw_document_id, event.event_type,
        event.information_speed, event.title, event.priority_score, event.ticker], default=str).encode()).hexdigest()


def review_progress(db, records, scope, now, portfolio_id):
    first = {}
    for record in records:
        if (record.kind == "exposure" and record.details.get("version") == MODEL
                and record.details.get("sample")):
            first.setdefault(utc(record.created_at).date(), record)
    ids = {i for record in first.values() for i in record.details["sample"]}
    current = {}
    if ids:
        query = (select(Event.id, Event.title, Event.company_id, Event.event_type, Event.information_speed,
            Event.raw_document_id, Event.priority_score, Event.created_at, Company.ticker, Company.name,
            RawDocument.title.label("document_title"), Source.source_type,
            RawDocument.raw_payload_json["is_mock"].as_boolean().label("mock_flag"))
            .join(Company, Company.id==Event.company_id).outerjoin(RawDocument,Event.raw_document_id==RawDocument.id)
            .outerjoin(Source, RawDocument.source_id==Source.id)
            .where(Event.id.in_(ids), Event.company_id.in_(scope), Event.created_at<=now))
        current = {event.id:event for event in db.execute(query) if not is_mock(event)}
    reviews = {}
    for record in first.values():
        cards = {}
        for source in record.details["candidates"]:
            ident = source["id"]
            event = current.get(ident)
            if (event and ident in record.details["sample"] and not source["mock"] and source["eligible"]
                    and source.get("signature") == _event_version(event)
                    and utc(event.created_at) <= utc(record.created_at)):
                cards[ident] = dict(id=ident, title=event.title, ticker=event.ticker,
                                    href=f"/events/{ident}/evidence-resolution")
        reviews[record.id] = cards
    return evaluate_exposures(records, MODEL, reviews=reviews, now=now, portfolio_id=portfolio_id)


def rank_developments(db, user_id, scope, now, candidates, report, portfolio_id=None):
    records=logs(db,user_id,now)
    latest=decisions(db,user_id,now,records,scope)
    ids=list(candidates)
    actionable={}
    if ids:
        alerts=select(Alert.event_id,Alert.id).join(Event,Event.id==Alert.event_id).where(
            Alert.user_id==user_id,Alert.event_id.in_(ids),Alert.created_at<=now,
            (Alert.company_id.is_(None)|(Alert.company_id==Event.company_id))).order_by(
                (Alert.review_status=="unreviewed").desc(),Alert.created_at.desc(),Alert.id.desc())
        for event_id,alert_id in db.execute(alerts):
            actionable.setdefault(event_id,alert_id)
    sets={True:{},False:{}}
    examples={True:{},False:{}}
    held_out={family(e) for e in candidates.values()}
    eligible=[i for i in latest if latest[i][2] in RATINGS]
    if eligible:
        query=select(Event.id,Event.title,Event.company_id,Event.event_type,Event.information_speed,
                     Event.raw_document_id,Company.name,RawDocument.title.label("document_title"),Source.source_type,
                     RawDocument.raw_payload_json["is_mock"].as_boolean().label("mock_flag")).join(
                     Company,Company.id==Event.company_id).outerjoin(RawDocument,Event.raw_document_id==RawDocument.id).outerjoin(
                     Source,RawDocument.source_id==Source.id).where(
                     Event.id.in_(eligible),Event.company_id.in_(scope),Event.created_at<=now)
        # The limit applies to distinct explicit decisions in each cohort, never to unread alerts.
        for event in sorted(db.execute(query),key=lambda r:latest[r.id][:2],reverse=True):
            mock=is_mock(event)
            if len(sets[mock])<500:
                sets[mock][event.id]=(_features(event),RATINGS[latest[event.id][2]])
                if family(event) not in held_out:
                    examples[mock][event.id]=sets[mock][event.id]
    order=report["events"]
    for rank,item in enumerate(order,1):
        ident=item["id"]
        label=latest.get(ident)
        item.update(default_rank=rank,proposed_rank=rank,type_rank=rank,effect=None,alert_id=actionable.get(ident),
                    rating=label[2] if label else None,rated_at=label[0].isoformat() if label else None,
                    protected=any(tier(item)))
    modes={is_mock(row) for row in candidates.values()} or {False}
    # Keep each provenance group in its own display positions.
    proposal=order.copy()
    simple=order.copy()
    trained=False
    for mode in modes:
        indices=[j for j,item in enumerate(order) if is_mock(candidates[item["id"]])==mode]
        batch=[order[i] for i in indices]
        fit=_fit(examples[mode])
        trained |= fit is not None
        baseline,learned=compare_orders(batch,candidates,examples[mode],fit)
        for i,a,b in zip(indices,baseline,learned):
            simple[i],proposal[i]=a,b
    for i,item in enumerate(proposal,1):
        item["proposed_rank"]=i
    for i,item in enumerate(simple,1):
        item["type_rank"]=i
    stats=review_progress(db, records, scope, now, portfolio_id)
    preference=next((r.action for r in reversed(records) if r.kind=="preference"),"standard")
    losses=[row["id"] for row in order[:5] if row["protected"] and row["proposed_rank"]>5]
    if losses:
        stats.update(eligible=False,reason="A protected item would leave the first five. Standard order retained.",
                     current_miss_ids=losses)
    active=preference=="enable" and stats["eligible"] and modes=={False} and trained
    if active:
        report["events"]=proposal
    if not trained and not losses and not stats["protected_misses"] and not stats["drift"]:
        stats.update(eligible=False,reason="Not enough independent examples in both classes.")
    report.update(training_count=sum(len(sets[key]) for key in modes),mock_training_count=len(sets[True]) if True in modes else 0,
        personalized=active,evaluation=dict(stats,feature_version=FEATURES,trained=trained,
        fitting_count=sum(len(examples[k]) for k in modes),cutoff=now.isoformat(),can_enable=stats["eligible"] and modes=={False} and trained))
    return records


def alert_decision(db,owner,event_id,action,alert_id=None,exposure=None,at=None):
    if event_id and action in (*RATINGS,*FLAGS,"withdraw"):
        db.add(Log(user_id=owner,kind="decision",event_id=event_id,created_at=at or datetime.now(UTC),
                   action=action,details=dict(alert=alert_id,exposure=exposure,version=MODEL)))


def record_exposure(db,owner,report,candidates,shown,portfolio_id,now,records):
    items=report["events"]
    if not shown or shown!=[r["id"] for r in items][:len(shown)]:
        raise ValueError("Brief changed. Refresh before rating.")
    def order(field):
        return [e["id"] for e in sorted(items,key=lambda r:r[field])]
    standard,simple,learned=order("default_rank"),order("type_rank"),order("proposed_rank")
    event_info=[dict(id=e["id"],family=family(candidates[e["id"]]),tier=tier(e),priority=e["priority"],
                     signature=_event_version(candidates[e["id"]]),reason=e["effect"],eligible=e["rating"] is None,mock=is_mock(candidates[e["id"]])) for e in items]
    sample=[]
    reset=next((entry.id for entry in reversed(records) if entry.action=="reset"),None)
    key=sha256(json.dumps([MODEL,reset,now.date().isoformat(),portfolio_id,shown,standard,simple,learned,event_info],
                          sort_keys=True).encode()).hexdigest()
    if len(items)>=5 and not any(e["mock"] for e in event_info):
        rng=Random(key)
        sample=sorted(set(standard[:5]+simple[:5]+learned[:5]))
        more=[i for i in standard if i not in sample]
        sample+=rng.sample(more,min(len(more),2))
        rng.shuffle(sample)
        if (any(not e["eligible"] for e in event_info if e["id"] in sample) or
                len({e["family"] for e in event_info if e["id"] in sample})!=len(sample)):
            sample=[]
    existing=db.scalar(select(Log).where(Log.user_id==owner,Log.dedupe==key))
    if existing:
        return existing
    details=dict(version=MODEL,features=FEATURES,cutoff=now.isoformat(),shown=shown,standard=standard,simple=simple,
                 learned=learned,candidates=event_info,sample=sample,portfolio_id=portfolio_id,
                 protected=[e["id"] for e in items if e["protected"]],fitting_count=report["evaluation"]["fitting_count"])
    record=Log(user_id=owner,kind="exposure",action="display",dedupe=key,details=details,created_at=now)
    db.add(record)
    return record
