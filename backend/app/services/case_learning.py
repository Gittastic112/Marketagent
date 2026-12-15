"""Score disclosed outcomes by event family. Investment experience and relevance are separate."""
from datetime import date
from decimal import Decimal

from fastapi import HTTPException

from app.services.case_watch import current, SCOPE
from app.services.fact_comparison import digest


def number(x):
    return Decimal(str(x))


def scores(case,day,selected=None):
    history=case["history"]
    reports={r["watch"]:r for r in case["checks"]}
    forecasts={c["revision"]:c for c in history if c["kind"]=="claim" and (
        selected is None or c["revision"] in selected.get("references",[]))}
    results=[]
    counted=set()
    watched=set()
    for w in current(history):
        claim=forecasts.get(w["claim"])
        if not claim:
            continue
        watched.add(claim["revision"])
        info=dict(claim=claim["revision"],end=w["end"],metric=claim["metric"],unit=claim["unit"],
            target=claim["target"],low=claim["low"],high=claim["high"],baseline=claim["baseline_value"],
            horizon=(date.fromisoformat(w["end"])-date.fromisoformat(claim["recorded"][:10])).days,
            family=digest(w["end"],*[w["basis"].get(k) for k in SCOPE]),hold=None)
        report=reports.get(w["revision"])
        if not report:
            info["hold"]="Watch closed"
        elif info["horizon"]<=0 or w["end"]>str(day):
            info["hold"]="Future or invalid horizon"
        elif selected and selected["recorded"][:10]>=w["end"]:
            info["hold"]="Decision did not precede period end"
        elif w["recorded"][:10]>w["end"]:
            info["hold"]="Retrospective watch"
        elif report["status"] not in ("Met","Breached","Expired"):
            info["hold"]=report["status"]
        receipts=[w["receipt"]]+[r["receipt"] for r in history if r["kind"]=="resolve" and
            r["watch"]==w["revision"] and r["recorded"][:10]<=str(day)]
        receipts.extend(r["report"] for entry in history if entry["kind"]=="checkpoint" and entry["on"]<=str(day)
                        for r in entry["frozen"] if r["watch"]==w["revision"])
        if report:
            receipts.append(report)
        by_edition={}
        for receipt in receipts:
            for a in receipt["observations"]:
                if (a["published"]<=str(day) and a["observed"][:10]<=str(day)
                    and a["state"] in ("confirmed","amended")):
                    by_edition.setdefault(a["edition"],a)
        editions=sorted(by_edition.values(),key=lambda a:(max(a["published"],a["observed"][:10]),a["observed"]))
        if not editions and not info["hold"]:
            info["hold"]="No eligible confirmed disclosure"
        if editions:
            first=editions[0]
            info.update(first=first,latest=editions[-1],corrections=editions[1:])
            if first["published"]>claim["expires"] or first["observed"][:10]>claim["expires"]:
                info["hold"]="First result outside prediction window"
        if info["family"] in counted:
            info["hold"]="Event family already counted"
        if not info["hold"]:
            actual=number(first["value"])
            error=number(claim["target"])-actual
            baseline=number(claim["baseline_value"])
            covered=None if claim["low"] is None else number(claim["low"])<=actual<=number(claim["high"])
            info.update(error=float(error),absolute_error=float(abs(error)),baseline_error=float(abs(baseline-actual)),
                        covered=covered,latest_error=float(number(claim["target"])-number(editions[-1]["value"])))
            counted.add(info["family"])
        results.append(info)
    for ref,c in forecasts.items():
        if ref not in watched:
            results.append(dict(claim=ref,metric=c["metric"],target=c["target"],unit=c["unit"],
                                hold="No dated watch",end=None))
    intervals=[r["covered"] for r in results if not r["hold"] and r["covered"] is not None]
    eligible=[r for r in results if not r["hold"]]
    return dict(rows=results,count=len(eligible),intervals=len(intervals),inside=sum(intervals),
                better=sum(r["absolute_error"]<r["baseline_error"] for r in eligible))


def performance(outcome):
    if not outcome:
        return dict(hold="No comparable outcome supplied",gaps=["Costs unknown","Benchmark unavailable"])
    x=outcome
    gaps=[]
    move=number(x.ending)-number(x.opening)-number(x.flows)
    gross=move+number(x.distributions)
    residual=net=relative=rate=None
    if x.repricing is not None and x.operating is not None:
        residual=float(move-number(x.repricing)-number(x.operating))
    else:
        gaps.append("Repricing or operating component unknown")
    if x.flows:
        gaps.append("Flow timing required for a return")
    if x.benchmark_return is None:
        gaps.append("Benchmark unavailable")
    if x.costs is None:
        gaps.append("Costs unknown")
    else:
        net=gross-number(x.costs)
        if not x.flows:
            rate=float(100*net/number(x.opening))
            if x.benchmark_return is not None:
                relative=rate-x.benchmark_return
    return dict(gross=float(gross),net=float(net) if net is not None else None,residual=residual,
                return_pct=rate,relative_points=relative,gaps=gaps,hold=None)


def checkpoint(case,action,day):
    decision=next((r for r in case["history"] if r["kind"]=="decision" and r["revision"]==action.decision),None)
    if not decision or not decision["recorded"][:10]<=action.on.isoformat()<=str(day):
        raise HTTPException(422,"Choose a saved decision and a date between its recording and today.")
    if action.outcome:
        context=decision["context"]
        currency=(context.get("portfolio") or {}).get("base_currency") or (context.get("listing") or {}).get("currency")
        if currency and currency!=action.outcome.currency:
            raise HTTPException(422,"The outcome must use the decision currency.")
    hypothetical=decision["choice"] in ("pass","watch") or decision["ownership"]!="Held"
    frozen=[]
    for w in case["checks"]:
        if w["claim"] in decision.get("references",[]):
            rows=[r for r in w["observations"] if max(r["published"],r["observed"][:10])<=str(action.on)]
            frozen.append(dict(watch=w["watch"],report=dict(observations=rows)))
    return dict(original=decision["reason"],choice=decision["choice"],start=decision["recorded"][:10],
        basis="Hypothetical" if hypothetical else "User Assumption · held at decision",
        performance=performance(action.outcome),forecast_scores=scores(case,action.on,decision),
        frozen=frozen,checked_on=day)
