"""Point-in-time close proposals. Reported portfolio snapshots remain authoritative."""
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP, localcontext
from hashlib import sha256
import json
from urllib.parse import urlsplit

from sqlalchemy import select

from app.models import (Company, DcfAssumptionSet, DcfOutput, EarningsRecord, MarketPrice, Portfolio,
                        PortfolioBenchmarkConfig, PortfolioSnapshot, PortfolioTransaction, ValuationModel)
from app.models.portfolio import CloseProposal
from app.providers.market_data.parsing import EXCHANGES
from app.services.portfolio_replay import replay_portfolio, snapshot_replay_is_verified
from app.services.portfolio_research_inputs import _session_closes
from app.services.portfolio_research_prices import PortfolioMarketEvidence, available_at, sourced, utc

ZERO = Decimal(0)
CENT = Decimal("0.01")
METHOD = "ledger-session-v1"


def money(value):
    return float(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)) if value is not None else None


def digest(inputs):
    return sha256(json.dumps(inputs,sort_keys=True,default=str,separators=(",",":")).encode()).hexdigest()


def dates(company,year):
    mic = EXCHANGES.get((company.primary_exchange or company.exchange or "").upper()) if company else None
    return _session_closes(mic, year) if mic in {"XNAS","XNYS","XBOM","XNSE"} else {}


def _quote(row, status):
    return dict(status=status, price=str(row.price), price_id=row.id, provider=row.provider_name,
                price_type=row.price_type, source=row.source_url, run_id=row.import_run_id,
                as_of=row.as_of_date.isoformat(), observed=utc(row.observed_at).isoformat(),
                ingested=utc(row.created_at).isoformat(),
                source_time=utc(row.source_timestamp).isoformat() if row.source_timestamp else None,
                lag_days=(available_at(row).date()-row.as_of_date).days, mock=row.claim_type=="Mock Data")


def _comparison_quote(row, status):
    quote = _quote(row, status)
    quote["available"] = available_at(row).isoformat()
    # Never copy credential-bearing links or signed queries into the comparison export.
    url = row.source_url or ""
    try:
        parts = urlsplit(url)
        if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                or parts.query or parts.fragment or "\\" in url or any(c.isspace() for c in url)):
            quote["source"] = None
    except ValueError:
        quote["source"] = None
    return quote


def _conflict(eligible):
    # The first differing record sets the cutoff, even if later records agree.
    ordered = sorted(eligible, key=lambda pair: (available_at(pair[0]), pair[0].id))
    first = ordered[0][0]
    differing = next(r for r, _ in ordered if r.price != first.price)
    low = min((r for r, _ in ordered), key=lambda r: r.price)
    high = max((r for r, _ in ordered), key=lambda r: r.price)
    # Bound the payload but retain both extremes and the original disagreement.
    shown = {first.id, differing.id, low.id, high.id}
    for row, _ in ordered:
        if len(shown) >= 8:
            break
        shown.add(row.id)
    quotes = [_comparison_quote(r, status) for r, status in ordered if r.id in shown]
    low_price, high_price = Decimal(str(low.price)), Decimal(str(high.price))
    return dict(count=len(ordered), quotes=quotes, spread=format(high_price-low_price, ".6f"),
                first_seen=available_at(differing).isoformat(),
                same_display_price=(low_price.quantize(CENT, rounding=ROUND_HALF_UP)
                                    == high_price.quantize(CENT, rounding=ROUND_HALF_UP)))


def select_mark(company,day,cutoff,prices):
    close = dates(company,day.year).get(day)
    result = dict(status="missing", session_close=close.isoformat() if close else None,
                  price=None,source_time=None,observed=None,provider=None,price_id=None,lag_days=None)
    if not close:
        return dict(result,status="no_session")
    if close>cutoff:
        return dict(result,status="not_closed")
    mic=EXCHANGES.get((company.primary_exchange or company.exchange or "").upper())
    eligible=[]
    for r in prices:
        if (r.company_id!=company.id or r.as_of_date!=day or available_at(r)>cutoff or not r.observed_at
                or r.ticker.upper()!=company.ticker.upper() or r.currency.upper()!=company.currency.upper()
                or (r.exchange and EXCHANGES.get(r.exchange.upper())!=mic)
                or (r.market and r.market!=company.market)
                or r.price_type not in ("close","end_of_day","official_close","manual_close")
                or r.adjustment_state not in ("unadjusted","not_applicable")
                or not Decimal(str(r.price)).is_finite() or r.price<=0 or utc(r.observed_at)<close):
            continue
        source_time=utc(r.source_timestamp) if r.source_timestamp else None
        if source_time and (source_time<close or source_time>utc(r.observed_at) or source_time>close+timedelta(hours=6)):
            continue
        status=("date_only" if not source_time else "delayed" if r.delay_minutes else
                "verified_close" if sourced(r,cutoff) and source_time==close and
                r.price_type in ("close","end_of_day","official_close") else "provisional")
        eligible.append((r,status))
    if not eligible:
        return result
    if len({r.price for r,_ in eligible})>1:
        return dict(result, status="conflicting", conflict=_conflict(eligible),
                    mock=any(r.claim_type=="Mock Data" for r, _ in eligible))
    row,status=min(eligible,key=lambda pair:(pair[1]!="verified_close",available_at(pair[0]),pair[0].id))
    return {**result, **_quote(row, status)}


def _replay_cutoff(lines, blockers, day, holdings, prices, transactions):
    conflicts = [line["conflict"] for line in lines if "conflict" in line]
    if not conflicts or len(conflicts) != len(blockers):
        return None
    first = min(datetime.fromisoformat(c["first_seen"]) for c in conflicts)
    # The form accepts whole UTC minutes. Equality would include the conflict.
    earlier = (first - timedelta(microseconds=1)).replace(second=0, microsecond=0)
    if earlier.date() < day or any(max(utc(tx.created_at), utc(tx.updated_at)) > earlier for tx in transactions):
        return None
    if any(not select_mark(h.company, day, earlier, prices[h.company_id])["price"] for h in holdings):
        return None
    return earlier.isoformat()


def benchmark(db,p,prior,day,cutoff,kind,total,flow,verified):
    config=db.scalar(select(PortfolioBenchmarkConfig).where(PortfolioBenchmarkConfig.portfolio_id==p.id,
                                                            PortfolioBenchmarkConfig.active.is_(True)))
    result=dict(ticker=config.ticker if config else None,basis=kind,return_pct=None,portfolio_pct=None,
                difference_pp=None,reason="Select an eligible benchmark in setup.",sources=[])
    if not config:
        # This message is part of the existing proposal fingerprint for books without a selected series.
        return dict(result,reason="A selected benchmark and two reconciled closes are required.")
    result.update(listing=dict(company_id=config.benchmark_company_id, provider=config.provider_name,
                  symbol=config.provider_symbol, currency=config.currency, effective=config.effective_from.isoformat(),
                  selected_at=utc(config.updated_at).isoformat(), retrospective=utc(config.updated_at)>cutoff),marks=[])
    if kind!="price":
        return dict(result,reason="No verified total-return index and distribution convention.")
    if not prior:
        return dict(result,reason="A reconciled opening close is required.")
    if config.effective_from>prior.snapshot_date or config.currency!=p.base_currency:
        return dict(result,reason="Dates or currencies do not match.")
    co=db.get(Company,config.benchmark_company_id) if config.benchmark_company_id else None
    if not co or co.ticker!=config.ticker or co.currency!=config.currency:
        return dict(result,reason="Benchmark security identity unavailable. Choose a stored listing in setup.")
    marks=result["marks"]
    for d in (prior.snapshot_date,day):
        prices=list(db.scalars(select(MarketPrice).where(MarketPrice.company_id==co.id,MarketPrice.as_of_date==d,
            MarketPrice.provider_name==config.provider_name, MarketPrice.provider_symbol==config.provider_symbol)))
        mark=select_mark(co,d,cutoff,prices)
        price=next((r for r in prices if r.id==mark["price_id"]),None)
        marks.append(dict(mark,date=d.isoformat(), adjustment=price.adjustment_state if price else None))
    if any(m["status"]!="verified_close" for m in marks):
        return dict(result,reason="Benchmark needs two dated, verified price closes.")
    if len({(m["adjustment"],m["price_type"]) for m in marks})!=1:
        return dict(result,reason="The close type or adjustment basis changed between dates.")
    if db.scalar(select(PortfolioTransaction.id).where(PortfolioTransaction.portfolio_id==p.id,
            PortfolioTransaction.company_id==co.id, PortfolioTransaction.transaction_type.in_(("split","bonus")),
            PortfolioTransaction.transaction_date>prior.snapshot_date, PortfolioTransaction.transaction_date<=day,
            PortfolioTransaction.created_at<=cutoff, PortfolioTransaction.updated_at<=cutoff).limit(1)):
        return dict(result,reason="Recorded benchmark share action requires an adjusted comparison series.")
    if not verified:
        return dict(result,reason="Reconcile both portfolio closes before comparing performance.")
    if any(row["kind"] in {"deposit","withdrawal","dividend"} for row in flow):
        return dict(result,reason="Cash flows or income need a comparable return series and timing.")
    change=(Decimal(marks[1]["price"])/Decimal(marks[0]["price"])-1)*100
    if prior.total_portfolio_value<=0:
        return dict(result,reason="Opening value must be positive.")
    performance=(total/prior.total_portfolio_value-1)*100
    return dict(result,return_pct=float(change),portfolio_pct=float(performance),
                difference_pp=float(performance-change),sources=[m["price_id"] for m in marks],
                reason="Price change with cash held flat. No external flows or distributions in this interval.")


def exposure(db,p,lines,total,cutoff):
    """One contribution per security. Ambiguous model choices are excluded."""
    ids={line["company_id"] for line in lines}
    claims={}
    for r in db.scalars(select(EarningsRecord).where(EarningsRecord.user_id==p.user_id,
            EarningsRecord.company_id.in_(ids),EarningsRecord.kind=="claim",EarningsRecord.created_at<=cutoff)
            .order_by(EarningsRecord.id)):
        claims[r.company_id]=r
    candidates=defaultdict(list)
    query=(select(ValuationModel.company_id,ValuationModel.id,DcfAssumptionSet.id,DcfOutput.id,
                  DcfOutput.intrinsic_value_per_share,DcfAssumptionSet.cash_flow_currency,
                  DcfAssumptionSet.discount_rate_currency, DcfOutput.created_at)
           .join(DcfAssumptionSet,DcfAssumptionSet.valuation_model_id==ValuationModel.id)
           .join(DcfOutput,DcfOutput.assumption_set_id==DcfAssumptionSet.id)
           .where(ValuationModel.user_id==p.user_id,ValuationModel.company_id.in_(ids),
                  ValuationModel.model_type=="fcff_dcf",DcfAssumptionSet.scenario=="Base",
                  DcfOutput.created_at<=cutoff.replace(tzinfo=None)))
    for row in db.execute(query):
        candidates[row[0]].append(row)
    covered,effect=ZERO,ZERO
    seen=set()
    for line in lines:
        cid=line["company_id"]
        claim=claims.get(cid)
        active=claim and claim.details.get("action")!="retire" and claim.details["rule"]["expires"]>=cutoff.date().isoformat()
        line.update(claim_id=claim.id if active else None,model_id=None,modeled_effect=None,
                    exclusion="No single eligible saved base scenario.")
        matches=candidates[cid]
        if cid in seen or len(matches)!=1 or not line["price"] or line["value"] is None:
            continue
        seen.add(cid)
        _,model,assumption,output,value,currency,discount,created=matches[0]
        if (not value or not Decimal(str(value)).is_finite() or currency!=line["currency"] or
                discount!=currency or currency!=p.base_currency or utc(created)>cutoff):
            line["exclusion"]="Scenario value or currency basis unavailable."
            continue
        market=Decimal(line["quantity"])*Decimal(line["price"])
        impact=Decimal(line["quantity"])*Decimal(str(value))-market
        line.update(model_id=model,assumption_id=assumption,output_id=output,model_date=utc(created).isoformat(),
                    modeled_effect=money(impact),exclusion=None)
        covered+=market
        effect+=impact
    return dict(covered_pct=float(100*covered/total) if total and total>0 else None,
                covered=money(covered),uncovered=money(total-covered) if total is not None else None,
                effect=money(effect) if covered else None)


def clock():
    return datetime.now(UTC)


def preview_close(db,p,day,cutoff,kind="price"):
    now=clock()
    cutoff=utc(cutoff)
    if cutoff>now or day>cutoff.date():
        raise ValueError("Use a session and evidence cutoff that have already occurred.")
    holdings,cash,replay=replay_portfolio(db,p,day)
    holdings,cash=holdings or [],cash or []
    blockers=list(replay["blockers"])
    if replay["status"]!="complete":
        blockers.append("INCOMPLETE_LEDGER")
    snapshots=list(db.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id==p.id,
        PortfolioSnapshot.snapshot_date<=day,PortfolioSnapshot.created_at<=cutoff)
        .order_by(PortfolioSnapshot.snapshot_date.desc()).limit(35)))
    original=next((s for s in snapshots if s.snapshot_date==day),None)
    prior=next((s for s in snapshots if s.snapshot_date<day and s.calculation_status=="complete" and
                s.total_portfolio_value is not None and s.base_currency==p.base_currency),None)
    start=prior.snapshot_date if prior else day
    prior_ok=bool(prior and snapshot_replay_is_verified(prior,db))
    transactions=list(db.scalars(select(PortfolioTransaction).where(PortfolioTransaction.portfolio_id==p.id,
        PortfolioTransaction.transaction_date<=day).order_by(PortfolioTransaction.transaction_date,PortfolioTransaction.id)))
    if any(max(utc(tx.created_at),utc(tx.updated_at))>cutoff for tx in transactions):
        blockers.append("ACTIVITY_AFTER_CUTOFF")
    currencies={r.currency for r in [*cash,*holdings,*transactions]}
    ids={h.company_id for h in holdings}
    evidence=PortfolioMarketEvidence(db,ids,currencies,p.base_currency,start,day,cutoff)
    prices=defaultdict(list)
    for row in db.scalars(select(MarketPrice).where(MarketPrice.company_id.in_(ids),MarketPrice.as_of_date==day)):
        prices[row.company_id].append(row)
    mock="mock data" in (p.name+" "+(p.description or "")).lower()
    market=cash_total=ZERO
    lines=[]
    sessions=set()
    for h in holdings:
        company=h.company
        sessions.update(d for d in dates(company,day.year) if d<=day)
        mark=select_mark(company,day,cutoff,prices[h.company_id])
        if "conflict" in mark:
            with localcontext() as context:
                context.prec = 42
                span = Decimal(mark["conflict"]["spread"]) * abs(h.quantity)
                mark["conflict"]["position_spread"] = format(span.normalize(), "f")
        mock |= mark.get("mock",False)
        fx=evidence.cash_mark(h.currency,day)
        if not fx or not mark["price"]:
            blockers.append(h.ticker+" · "+(mark["status"] if not mark["price"] else "FX unavailable"))
            value=None
        else:
            value=h.quantity*Decimal(mark["price"])*fx.value
            market+=value
        lines.append(dict(mark,company_id=h.company_id,ticker=h.ticker,currency=h.currency,quantity=str(h.quantity),
                         value=money(value),fx_id=fx.fx_id if fx else None,rate=str(fx.value) if fx else None))
    if not holdings:
        sessions.update(d for d in _session_closes("XNYS",day.year) if d<=day)
        if day not in sessions or _session_closes("XNYS",day.year)[day]>cutoff:
            blockers.append("NO_CLOSED_SESSION")
    balances=[]
    for balance in cash:
        fx=evidence.cash_mark(balance.currency,day)
        if not fx:
            blockers.append("MISSING_CASH_FX")
        else:
            cash_total+=balance.amount*fx.value
        balances.append(dict(currency=balance.currency,amount=str(balance.amount),fx_id=fx.fx_id if fx else None,
                             rate=str(fx.value) if fx else None))
    flows=[]
    totals=defaultdict(lambda:ZERO)
    external=defaultdict(lambda:ZERO)
    seen=set()
    for t in transactions:
        if not start<t.transaction_date<=day:
            continue
        identity=(t.transaction_date,t.ticker,t.transaction_type,t.quantity,t.price,t.fees,t.currency)
        if identity in seen:
            blockers.append("POSSIBLE_DUPLICATE_ACTIVITY")
        seen.add(identity)
        fx=evidence.cash_mark(t.currency,t.transaction_date)
        if not fx:
            blockers.append("MISSING_FLOW_FX")
            continue
        k=t.transaction_type
        amount=t.quantity*fx.value
        signed=ZERO
        if k in ("deposit","withdrawal"):
            signed=amount if k=="deposit" else -amount
            totals["external"]+=signed
        elif k=="dividend":
            signed=amount
            totals["income"]+=signed
        elif k in ("fee","tax"):
            signed=-amount
            totals["fees_tax"]+=signed
        elif k in ("buy","sell"):
            signed=amount*t.price*(1 if k=="sell" else -1)
            totals["trades"]+=signed
        totals["fees_tax"]-=t.fees*fx.value
        end_fx=evidence.cash_mark(t.currency,day)
        if end_fx:
            external[t.currency]+=(signed/fx.value-t.fees)*(end_fx.value-fx.value)
        else:
            blockers.append("MISSING_END_FX")
        flows.append(dict(id=t.id,kind=k,ticker=t.ticker,date=t.transaction_date.isoformat(),currency=t.currency,
                          quantity=str(t.quantity),price=str(t.price),fees=str(t.fees),fx_id=fx.fx_id,
                          amount=money(signed-t.fees*fx.value)))
    total=None if blockers else market+cash_total
    waterfall=None
    if prior_ok and total is not None and prior.total_market_value is not None:
        cash_fx=sum(external.values(),ZERO)
        for opening in (prior.payload_json or {}).get("cash_balances",[]):
            currency=opening.get("currency")
            if currency and currency!=p.base_currency:
                a,b=evidence.cash_mark(currency,start),evidence.cash_mark(currency,day)
                if not a or not b or opening.get("amount") is None:
                    prior_ok=False
                    break
                cash_fx+=Decimal(str(opening["amount"]))*(b.value-a.value)
        if prior_ok:
            bridge=dict(opening=prior.total_portfolio_value,external=totals["external"],income=totals["income"],
                        fees_tax=totals["fees_tax"],market=market-prior.total_market_value+totals["trades"],cash_fx=cash_fx)
            residual=total-sum(bridge.values())
            waterfall={k:money(v) for k,v in bridge.items()}
            waterfall.update(residual=money(residual),closing=money(total),
                             rounding=money(Decimal(str(money(total)))-sum((Decimal(str(money(v))) for v in bridge.values()),ZERO)
                                            -Decimal(str(money(residual)))))
    verified=bool(waterfall and abs(residual)<=CENT and all(r["status"]=="verified_close" for r in lines))
    state="unavailable" if total is None else "reconciled" if verified else "provisional"
    comparison=benchmark(db,p,prior,day,cutoff,kind,total,flows,verified)
    scenario=exposure(db,p,lines,total,cutoff)
    dates_seen={s.snapshot_date for s in snapshots if s.calculation_status=="complete"}
    gaps=[d.isoformat() for d in sorted(sessions)[-10:] if d not in dates_seen]
    proposals=list(db.scalars(select(CloseProposal).where(CloseProposal.portfolio_id==p.id,
        CloseProposal.session_date==day).order_by(CloseProposal.id.desc())))
    history=[dict(id=r.id,reason=r.reason,total=r.details["total"],status=r.details["status"],
                  created=utc(r.created_at).isoformat(),supersedes=r.supersedes_id,
                  sources=[l["price_id"] for l in r.details["lines"]]) for r in proposals]
    fx_sources={str(k):v.model_dump(mode="json") for k,v in evidence.fx_sources.items()}
    inputs=dict(method=METHOD,session=day.isoformat(),currency=p.base_currency,lines=lines,balances=balances,
                fx=fx_sources,activity=replay.get("input_sha256"),opening=prior.id if prior else None,
                original=original.id if original else None,waterfall=waterfall,total=money(total),
                benchmark=comparison,flows=flows,status=state,blockers=blockers,mock=mock)
    fingerprint=digest(inputs)
    return dict(inputs,fingerprint=fingerprint,cutoff=cutoff.isoformat(),history=history,gaps=gaps,scenario=scenario,
                replay_cutoff=_replay_cutoff(lines, blockers, day, holdings, prices, transactions),
                opening_date=start.isoformat() if prior else None,original_total=money(original.total_portfolio_value) if original else None,
                saved_id=next((r.id for r in proposals if r.fingerprint==fingerprint),None),
                cash=money(cash_total),market=money(market) if total is not None else None)


def propose_close(db,p,day,cutoff,kind,fingerprint,reason):
    db.scalar(select(Portfolio.id).where(Portfolio.id==p.id).with_for_update())
    result=preview_close(db,p,day,cutoff,kind)
    if result["fingerprint"]!=fingerprint or result["total"] is None or not reason.strip():
        raise ValueError("Close unavailable or inputs changed. Refresh and check the reason.")
    if result["saved_id"]:
        return result["saved_id"]
    history=result.pop("history")
    item=CloseProposal(portfolio_id=p.id,session_date=day,fingerprint=fingerprint,details=result,
                       supersedes_id=history[0]["id"] if history else None,reason=reason.strip())
    db.add(item)
    db.commit()
    return item.id
