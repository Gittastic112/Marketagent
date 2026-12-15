"""Decision manifests refer only to immutable revisions of this owner's case."""
from copy import deepcopy
from decimal import Decimal

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from app.models import DcfAssumptionSet, MarketPrice, ValuationModel
from app.services import case_claims
from app.services.fact_comparison import digest


def latest(history,kind):
    return next((e for e in reversed(history) if e["kind"]==kind),None)


def plain(value):
    return jsonable_encoder(value,custom_encoder={Decimal:str})


def version_allowed(db,user,company,version,lock=False):
    query=select(DcfAssumptionSet.id).join(ValuationModel).where(ValuationModel.user_id==user,
        ValuationModel.company_id==company,DcfAssumptionSet.id==version)
    return db.scalar(query.with_for_update() if lock else query) is not None


def references(case):
    history=case["history"]
    return [c["revision"] for c in case_claims.active(history)]+[
        row["revision"] for k in ("forecast","allocation") if (row:=latest(history,k))]


def source_checks(db,user,case,entries,day,lock):
    checks={}
    for entry in entries:
        for card in entry.get("citations",[]):
            key=card["key"]
            try:
                new=case_claims.edition(db,user,case["company_id"],key,day,lock)
            except HTTPException:
                new=None
            checks[card["edition"]]=dict(key=key,status=(
                "Unavailable" if not new else "Changed" if card["edition"]!=new["edition"] else "Matching"),
                current=new["edition"] if new else None,exportable=bool(new and new["exportable"] and card.get("exportable")))
    return checks


def price_status(db,quote,company,lock):
    if not quote:
        return "No verified close attached"
    q=select(MarketPrice).where(MarketPrice.id==quote["price_id"],MarketPrice.company_id==company)
    p=db.scalar(q.with_for_update() if lock else q)
    if not p:
        return "Original close unavailable"
    if (p.price!=Decimal(quote["price"]) or p.currency!=quote["currency"] or p.ticker!=quote["ticker"]
            or p.as_of_date.isoformat()!=quote["as_of"] or p.adjustment_state!=quote["adjustment"]):
        return "Original close changed"
    return "Matching"


def manifest(db,user,case,basis,day,lock):
    history=case["history"]
    refs=references(case)
    entries=[r for r in history if r["revision"] in refs]
    forecast=latest(entries,"forecast")
    allocation=latest(entries,"allocation")
    quote=forecast.get("quote") if forecast else None
    checks=source_checks(db,user,case,entries+[basis],day,lock)
    gaps=[]
    if not case_claims.active(history):
        gaps.append("No active testable claim")
    if not forecast:
        gaps.append("No saved case forecast")
    else:
        if not version_allowed(db,user,case["company_id"],forecast["version"],lock):
            gaps.append("Forecast model unavailable")
        if forecast.get("claim") and forecast["claim"] not in refs:
            gaps.append("Forecast linked to an earlier claim")
        if basis["model"] and basis["model"]["id"]!=forecast["version"]:
            gaps.append("Forecast and selected model versions differ")
        gaps.extend(f"{k} · {v['hold']}" for k,v in forecast["paths"].items() if v["hold"])
    status=price_status(db,quote,case["company_id"],lock)
    if status!="Matching":
        gaps.append(status)
    if not allocation:
        gaps.append("No funding comparison")
    elif plain(case["capital"])!=allocation["basis"]:
        gaps.append("Funding comparison uses an earlier basis")
    if not basis["citations"]:
        gaps.append("No direct decision evidence")
    gaps.extend(c["key"]+" · "+c["status"] for c in checks.values() if c["status"]!="Matching")
    before=latest(history,"decision")
    data=dict(references=refs,checks=checks,unknowns=gaps,quote=quote,capital=plain(case["capital"]),
              earlier=before["revision"] if before else None,revision_digest=digest(entries))
    data["changed"]=[]
    if before:
        data["changed"]=[k for k in ("context","positions","model","citations","ownership","references","checks","quote","capital")
                         if before.get(k)!=plain({**basis,**data}.get(k))]
    return data


def export(db,user,case,revision,day,live):
    history=case["history"]
    entry=next((e for e in history if e["kind"]=="decision" and e["revision"]==revision),None)
    if not entry:
        raise HTTPException(404,"Decision unavailable.")
    attached=[r for r in history if r["revision"] in entry.get("references",[]) and r["revision"]<revision]
    if entry.get("revision_digest") and entry["revision_digest"]!=digest(attached):
        raise HTTPException(409,"Original case references no longer reconcile.")
    checks=source_checks(db,user,case,attached+[entry],day,False)
    changes=[k for k in ("context","positions","model","ownership","capital","references")
             if plain(live.get(k))!=entry.get(k)]
    if entry.get("quote") and price_status(db,entry["quote"],case["company_id"],False)!="Matching":
        changes.append("quote")
    def safe(row):
        item=deepcopy(row)
        if item.get("quote"):
            item["quote"].pop("source",None)
        if item.get("version") and not version_allowed(db,user,case["company_id"],item["version"]):
            if item["kind"]=="forecast":
                return dict(kind="forecast",revision=item["revision"],status="Model unavailable")
            item["model"]=None
        for i,card in enumerate(item.get("citations",[])):
            check=checks[card["edition"]]
            if not check["exportable"]:
                item["citations"][i]=dict(key=card["key"],side=card["side"],edition=card["edition"],
                    status="Withheld",claim=card["claim"])
                if card["side"]=="baseline":
                    item.pop("baseline_value",None)
        return item
    return dict(case_id=case["id"],decision=safe(entry),original_idea=safe(history[0]),
                attached=[safe(e) for e in attached],current_checks=checks,
                changed_since=changes,checked_on=day,scope="Private decision record. Source text excluded.")
