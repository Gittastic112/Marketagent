"""Compare isolated uses of a fixed amount at one recorded session. Never reprice a holding."""
from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select

from app.models import CaseRevision, MarketPrice, PortfolioSnapshot
from app.services.portfolio_replay import latest_share_actions, snapshot_replay_is_verified


def context(db,user,case,day,lock=False):
    book=case["portfolio_id"]
    if not book:
        return None
    currency=case["current"]["portfolio"]["base_currency"]
    snapshots=select(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id==book,
        PortfolioSnapshot.snapshot_date<=day).order_by(PortfolioSnapshot.snapshot_date.desc()).limit(1)
    s=db.scalar(snapshots.with_for_update() if lock else snapshots)
    policies=select(CaseRevision).where(CaseRevision.user_id==user,CaseRevision.kind=="policy",
        CaseRevision.details["book"].as_integer()==book).order_by(CaseRevision.id.desc())
    policy=next((dict(r.details,id=r.id) for r in db.scalars(policies)
                 if r.details["effective"]<=day.isoformat()),None)
    result=dict(book=book,currency=currency,policy=policy,lines=[],hold=None)
    if not s:
        return dict(result,hold="No dated snapshot.")
    lines=(s.payload_json or {}).get("holdings",[])
    result.update(snapshot=s.id,as_of=s.snapshot_date.isoformat(),total=s.total_portfolio_value,cash=s.total_cash)
    if (s.calculation_status!="complete" or not s.total_portfolio_value or s.total_portfolio_value<0 or
            s.total_cash is None or s.total_cash<0 or s.missing_fx_pairs_json or currency!=s.base_currency or
            len(lines)!=s.holdings_count or s.priced_holdings_count!=len(lines) or not snapshot_replay_is_verified(s,db)):
        return dict(result,hold="Snapshot, FX or ledger coverage incomplete.")
    if any(latest_share_actions(db,book,day,s.snapshot_date+timedelta(days=1))):
        return dict(result,hold="Share action after the snapshot. Refresh the basis.")
    prices=select(MarketPrice).where(MarketPrice.company_id.in_([h.get("company_id") for h in lines]),
        MarketPrice.as_of_date==s.snapshot_date,
        MarketPrice.price_type.in_(("close","end_of_day","manual_close","official_close")))
    quotes=list(db.scalars(prices.with_for_update() if lock else prices))
    seen=set()
    for h in lines:
        issuer=h.get("company_id")
        if (not issuer or issuer in seen or not h.get("ticker") or h.get("market_value_base") is None
                or h["market_value_base"]<0 or h.get("market_fx_is_stale") or h.get("is_stale_price")
                or not h.get("market_price") or h.get("market_price_as_of")!=result["as_of"]):
            return dict(result,hold="Ambiguous holding or stale price or FX.")
        marks=[p for p in quotes if p.company_id==issuer and p.currency==h.get("currency") and p.ticker==h["ticker"]]
        if (not any(p.id==h.get("market_price_id") for p in marks) or any(
                abs(p.price-Decimal(str(h["market_price"])))>=Decimal(".005") for p in marks)):
            return dict(result,hold="Missing or conflicting close for "+h["ticker"])
        seen.add(issuer)
        result["lines"].append({k:h.get(k) for k in ("company_id","ticker","currency","market_price_id",
            "market_price","market_value_base","quantity","market_fx_rate_to_base","market_fx_observation_id")})
    if abs(sum(Decimal(str(h["market_value_base"])) for h in lines)+s.total_cash-s.total_portfolio_value)>Decimal(".01"):
        return dict(result,hold="Snapshot totals do not reconcile.")
    return result


def objectives(case,action,day):
    ctx=case["capital"]
    if not ctx or action.effective>day or (ctx["policy"] and action.effective.isoformat()<ctx["policy"]["effective"]):
        raise HTTPException(422,"Use an owned portfolio and a current effective date.")
    return dict(book=ctx["book"],currency=ctx["currency"],previous=(ctx["policy"] or {}).get("id"))


def compare(case,a,day):
    ctx=case["capital"]
    company=case["company_id"]
    listing=case["current"]["listing"]
    if not listing or a.currency!=listing["currency"] or (ctx and ctx["currency"]!=a.currency):
        raise HTTPException(422,"A matching listing and portfolio currency are required. FX conversion unavailable.")
    if ctx and ctx["hold"]:
        raise HTTPException(422,ctx["hold"])
    policy=(ctx or {}).get("policy") or {}
    if policy and (policy["currency"]!=a.currency or policy["horizon"] not in (None,a.days)):
        raise HTTPException(422,"Match the policy currency and horizon.")
    lines={h["company_id"]:h for h in ctx["lines"]} if ctx else {}
    if a.replace and (a.replace==company or a.replace not in lines):
        raise HTTPException(422,"Choose a different recorded holding.")
    values={k:float(v["market_value_base"]) for k,v in lines.items()}
    values.setdefault(company,0)
    if set(a.exposure)-set(map(str,values)):
        raise HTTPException(422,"Exposure outside this comparison.")
    cost=a.amount+a.fee
    start=ctx["as_of"] if ctx else day.isoformat()
    rows=[]
    for name,from_id,rate in [("Unchanged",None,None),("Cash",None,a.cash_rate),("Replacement",a.replace,a.foregone_total)]:
        if name=="Replacement" and not from_id:
            continue
        cash=float(ctx["cash"]) if ctx else None
        total=float(ctx["total"]) if ctx else None
        after=values.copy()
        delta=0
        flags=[]
        if rate is not None:
            if from_id and cost>values[from_id] or (not from_id and cash is not None and cost>cash):
                rows.append(dict(name=name,hold="Insufficient funding including fees"))
                continue
            if from_id:
                after[from_id]-=cost
            elif cash is not None:
                cash-=cost
            after[company]+=a.amount
            if total is not None:
                total-=a.fee
                if total<=0:
                    raise HTTPException(422,"Costs consume the whole book.")
            delta=a.amount*(a.appreciation+a.income)/100-a.fee-cost*rate/100
        weight=100*after[company]/total if total else None
        if policy.get("minimum_cash") is not None and cash<policy["minimum_cash"]:
            flags.append("Cash below floor")
        if policy.get("max_weight") is not None and max(after.values())*100>total*policy["max_weight"]:
            flags.append("Issuer concentration above limit")
        unknown=[k for k,v in after.items() if v and str(k) not in a.exposure]
        losses={str(k):v*a.exposure[str(k)]*a.loss/10000 for k,v in after.items() if str(k) in a.exposure}
        rows.append(dict(name=name,cash=cash,weight=weight,total=total,change=round(delta,6),conflicts=flags,
            values=after,losses=losses,unknown=unknown,known_loss=round(sum(losses.values()),6) if losses else None))
    return dict(basis=ctx,as_of=start,ends=(day.fromisoformat(start)+timedelta(days=a.days)).isoformat(),
                rows=rows,claim="User Assumption",tested_on=day,listing=listing)
