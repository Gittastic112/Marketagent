"""Local case monitoring. External collection stays under the separate earnings permission."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException

from app.models import Company, FinancialExtractionCandidate as Candidate, RawDocument
from app.services import case_claims, earnings_claims, earnings_monitor
from app.services.fact_comparison import digest, fact
from app.services.workspace_evidence import _facts, _card, cutoff, utc

SCOPE=("issuer","basis","consolidation","dimensions","unit","currency","scale","namespace","concept","period_type")


def current(history):
    events={}
    for row in history:
        if row["kind"]=="watch":
            events[row["revision"]]=dict(row,closed=None)
        if row["kind"]=="resolve" and row["watch"] in events:
            item=events[row["watch"]]
            if row["resolution"] in ("retire","revoke"):
                item["closed"]=row["resolution"]
            if row["resolution"]=="revise":
                item["threshold"]=row["threshold"]
            item["receipt"]=row["receipt"]
    return list(events.values())


def span(fields):
    if fields.get("instant"):
        return 0
    if fields.get("start") and fields.get("end"):
        return (date.fromisoformat(fields["end"])-date.fromisoformat(fields["start"])).days
    return None


def comparable(base,info,claim):
    fields=info["fields"]
    if any(base.get(k) is None or base.get(k)!=fields[k] for k in SCOPE):
        return False
    days=span(fields)
    prior=span(base)
    if days is None or prior is None or abs(prior-days)>8:
        return False
    annual=claim["period"]=="annual"
    if days==0:
        return prior==0
    return 355<=days<=373 if annual else claim["period"] in ("quarter","quarterly") and 79<=days<=100


def observations(db,company,claim,end,now,lock=False):
    """Independent of today's quote. Collapse identical editions before interpreting changes."""
    base=claim["citations"][0]["fields"]
    saved=datetime.fromisoformat(claim["recorded"])
    query=_facts(company,now).where(Candidate.metric_code==claim["metric"],
        Candidate.updated_at<=now).order_by(RawDocument.ingested_at,Candidate.id)
    if lock:
        query=query.with_for_update(of=[RawDocument,Candidate])
    rows=[]
    blocked=set()
    for doc in db.execute(query):
        row=doc[-1]
        info=fact(row)
        fields=info["fields"]
        if (fields["instant"] or fields["end"])!=end:
            continue
        card=_card(doc,now,row)
        if not card or not card["available"] or not card["published"]:
            blocked.add("Missing dated access")
            continue
        published=card["published"][:10]
        if (published<=saved.date().isoformat() or published<end or utc(row.created_at)<=saved
                or utc(doc.ingested_at)<=saved or (doc.published_at and utc(doc.published_at)<=saved)):
            blocked.add("Pre-existing or ambiguous timing")
            continue
        if (not comparable(base,info,claim) or info["missing"] or row.review_status=="rejected"
                or card["claim"]!=claim["citations"][0]["claim"]):
            blocked.add("Different duration, definition or incomplete disclosure")
            continue
        loc=row.source_locator_json or {}
        state=("non_reliance" if loc.get("non_reliance") else "preliminary" if loc.get("preliminary") else
               "amended" if (info["form"] or "").endswith("/A") else "confirmed")
        text=db_text_hash(db,doc.id)
        stamp=digest(fields,info["value"],info["accession"],info["decimals"],state,doc.content_hash,text,row.source_text)
        observed=max(utc(doc.ingested_at),utc(row.created_at),utc(row.updated_at))
        rows.append(dict(key=card["key"],value=info["value"],edition=stamp,state=state,published=published,
            observed=observed.isoformat(),accession=info["accession"],end=end,claim=card["claim"],review=card["review"]))
    unique={}
    for row in sorted(rows,key=lambda a:(max(a["published"],a["observed"][:10]),a["observed"],a["key"])):
        unique.setdefault(row["edition"],row)
    return list(unique.values()),sorted(blocked)


def db_text_hash(db,document):
    from sqlalchemy import select
    return digest(db.scalar(select(RawDocument.raw_text).where(RawDocument.id==document)))


def coverage(db,user,case,now):
    company=case["company_id"]
    co=db.get(Company,company)
    permission=earnings_monitor._latest_setting(db,user,company)
    runs,entries=earnings_monitor.history(db,user,[company],now)
    last=next((utc(r.finished_at).isoformat() for r in runs if r.status=="success" and r.finished_at),None)
    mode=permission.details["mode"] if permission and permission.details.get("issuer")==earnings_monitor._identity(co) else "off"
    held=case["ownership"]=="Held"
    events=earnings_claims.reconcile(earnings_monitor._timeline(entries))
    return dict(external="No collection by cases",mode=mode if held else "off",permission=permission.id if held and permission else None,
        last_success=last if held else None,latest=runs[0].status if runs and held else None,
        stale=not held or not last or now-datetime.fromisoformat(last)>timedelta(hours=36)),events


def inspect(db,user,case,monitor,claim,day,provider,events,lock=False):
    threshold=monitor["threshold"]
    end=monitor["end"]
    actuals=[]
    blocked=[]
    prior=next((e for e in events if e["period"]==end),None)
    changed=[]
    now=cutoff(day)
    if monitor["listing"]!=case["current"]["listing"] or monitor["identity"]!=earnings_monitor._identity(db.get(Company,case["company_id"])):
        status="Paused · listing changed"
    elif monitor["scope"]=="held" and case["ownership"]!="Held":
        status="Paused · no recorded holding"
    elif not claim:
        status="Superseded claim"
    else:
        for row in claim["citations"]:
            try:
                edition=case_claims.edition(db,user,case["company_id"],row["key"],day,lock)["edition"]
            except HTTPException:
                edition=None
            if edition!=row["edition"]:
                changed.append(dict(key=row["key"],edition=edition))
        actuals,blocked=observations(db,case["company_id"],claim,end,now,lock)
        if prior and (prior["withdrawn"] or prior["status"] in ("non_reliance","conflicting","review")):
            status="Reliance or conflict review"
        elif changed:
            status="Cited evidence changed"
        elif claim["expires"]<day.isoformat():
            status="Expired"
        elif not comparable(claim["citations"][0]["fields"],claim["citations"][0],claim):
            status="Incomplete baseline"
        elif not actuals:
            status="Unanswerable" if blocked else "Overdue · no comparable actual" if end<day.isoformat() else "Pending"
        elif actuals[-1]["state"] in ("preliminary","non_reliance"):
            status="Review "+actuals[-1]["state"]
        elif len({x["value"] for x in actuals})>1 and actuals[-1]["state"]!="amended":
            status="Conflicting reports"
        else:
            value=Decimal(actuals[-1]["value"])
            limit=Decimal(str(threshold))
            ok=value>=limit if monitor["direction"]=="at_least" else value<=limit
            status="Met" if ok else "Breached"
    stamp=digest(monitor["claim"],end,status,changed,[x["edition"] for x in actuals],blocked,
                 (prior or {}).get("status"),(prior or {}).get("withdrawn"))
    fresh=stamp!=(monitor.get("receipt") or {}).get("stamp")
    return dict(watch=monitor.get("revision"),claim=monitor["claim"],scope=monitor["scope"],end=end,
        threshold=threshold,direction=monitor["direction"],status=status,observations=actuals,changed=changed,
        blocked=blocked,stamp=stamp,attention=fresh and status!="Pending",coverage=provider,
        external_event=prior,next_check="On opening Today or this case",checked_on=day.isoformat())


def checks(db,user,case,day,lock=False):
    monitors=[w for w in current(case["history"]) if not w["closed"]]
    if not monitors:
        return []
    claims={c["revision"]:c for c in case_claims.active(case["history"])}
    provider,events=coverage(db,user,case,cutoff(day))
    return [inspect(db,user,case,w,claims.get(w["claim"]),day,provider,events,lock) for w in monitors]


def command(db,user,case,action,day,lock):
    if action.kind=="resolve":
        result=next((r for r in case["checks"] if r["watch"]==action.watch),None)
        if not result:
            raise HTTPException(409,"This watch is no longer active.")
        return dict(receipt=result)
    claim=next((c for c in case_claims.active(case["history"]) if c["revision"]==action.claim),None)
    if not claim or any(r["claim"]==action.claim for r in case["checks"]):
        raise HTTPException(409,"Choose an active claim without an existing watch.")
    fields=claim["citations"][0]["fields"]
    start=fields.get("instant") or fields.get("end")
    if ((start and action.end.isoformat()<=start) or action.end.isoformat()>claim["expires"] or
            action.end<day or (action.scope=="held")!=(case["ownership"]=="Held") or
            case["current"]["listing"]!=case["listing"]):
        raise HTTPException(422,"Match listing, ownership and a future period inside the claim deadline.")
    info=dict(listing=case["current"]["listing"],identity=earnings_monitor._identity(db.get(Company,case["company_id"])),
              collection="local only",metric=claim["metric"],unit=claim["unit"],basis=fields,expires=claim["expires"])
    provider,events=coverage(db,user,case,cutoff(day))
    receipt=inspect(db,user,case,{**action.model_dump(mode="json"),**info},claim,day,provider,events,lock)
    return dict(info,receipt=receipt)
