"""Local disclosure comparisons. A group is a dependency hint, never independent verification."""
from fastapi import HTTPException
from sqlalchemy import select

from app.models import FinancialExtractionCandidate as Candidate, RawDocument, BriefSource
from app.services.fact_comparison import digest, fact
from app.services.workspace_evidence import source_detail


def active(history):
    retired = {r.get("supersedes") for r in history if r["kind"] == "claim"}
    return [r for r in history if r["kind"] == "claim" and r["revision"] not in retired]


def edition(db,user,company,key,day,lock=False):
    if not company:
        raise HTTPException(422,"Connect a listing first.")
    try:
        card = source_detail(db,user,company,day,key,lock=lock)
    except LookupError:
        raise HTTPException(404, "Source unavailable for this owner, listing or date.") from None
    if not card["available"]:
        raise HTTPException(409, "Source unavailable. Choose an accessible edition.")
    kind, number = key.split(".")
    excerpt = card.pop("excerpt")
    if kind == "private":
        origin = db.scalar(select(BriefSource.source_sha256).where(BriefSource.id==int(number),BriefSource.user_id==user))
    else:
        document = int(number)
        if kind == "fact":
            row = db.get(Candidate,document)
            document = row.raw_document_id
            info = fact(row)
            card.update(metric=row.metric_code, value=info["value"], unit=row.unit, period=row.period_type,
                        fiscal_year=row.fiscal_year, fields=info["fields"], document_id=document)
        raw = db.execute(select(RawDocument.content_hash,RawDocument.raw_text)
                         .where(RawDocument.id==document,RawDocument.company_id==company)).one()
        origin = raw.content_hash
        if raw.raw_text:
            card["text_hash"] = digest(raw.raw_text)
    normalized = " ".join(excerpt.casefold().split()) if excerpt else None
    return dict(card, origin=digest(origin), passage=digest(normalized) if normalized else None,
                edition=digest(card["fingerprint"],excerpt,card.get("text_hash")))


def linked(db,user,case,action,day,lock):
    cards = [dict(edition(db,user,case["company_id"],key,day,lock),side=side)
        for side in ("baseline","comparison","support","contrary","inconclusive")
        if (key:=getattr(action,side))]
    base = cards[0]
    for row in cards:
        if row["side"] in ("baseline","comparison") and (
            row.get("metric") != action.metric or row.get("value") is None or
            row.get("unit") != action.unit or row.get("period") != action.period or
            not row.get("fiscal_year") or not row["published"]):
            raise HTTPException(422,"Match the disclosed metric, reporting period and exact unit to a dated fact.")
    if action.comparison:
        prior=cards[1]
        fields=("issuer","dimensions","basis","consolidation","currency","scale","concept","namespace")
        if (prior["fiscal_year"] >= base["fiscal_year"] or any(
                base["fields"].get(k) != prior["fields"].get(k) or base["fields"].get(k) is None for k in fields)):
            raise HTTPException(422,"An earlier comparable period with a complete basis is required.")
    if action.expires < day or (action.supersedes and action.supersedes not in
                                {c["revision"] for c in active(case["history"])}):
        raise HTTPException(422,"Check the test date and the current claim revision.")
    groups=[]
    for card in cards:
        identities = {card["origin"],card["passage"]} - {None}
        matched=[g for g in groups if g & identities]
        for group in matched:
            groups.remove(group)
            identities.update(group)
        groups.append(identities)
    for card in cards:
        card["group"]=next(i for i,g in enumerate(groups,1) if card["origin"] in g)
    return dict(citations=cards,independent_groups=len(groups),cutoff=day.isoformat(),
                baseline_value=base["value"],fiscal_year=base["fiscal_year"])


def changes(db,user,case,day):
    changed,seen=[],{}
    for test in active(case["history"]):
        keys=[]
        for ref in test["citations"]:
            key=ref["key"]
            if key not in seen:
                try:
                    seen[key]=edition(db,user,case["company_id"],key,day)["edition"]
                except HTTPException:
                    seen[key]=None
            if seen[key]!=ref["edition"]:
                keys.append(key)
        if keys:
            changed.append(dict(revision=test["revision"],keys=sorted(set(keys))))
    return changed
