"""Frozen forward evaluation. Missing judgments are never inferred from clicks or silence."""
from collections import Counter
from datetime import UTC, timedelta
from random import Random
from statistics import fmean


def interval(deltas):
    if not deltas:
        return None
    if len(deltas)<10:
        return dict(mean=fmean(deltas),lower=None,upper=None)
    blocks=[deltas[i:i+5] for i in range(0,len(deltas),5)]
    rng=Random(1701)
    # Sample whole blocks of adjacent judged days. Never split a day into independent events.
    means=sorted(fmean(x for block in rng.choices(blocks,k=len(blocks)) for x in block) for _ in range(1000))
    return dict(mean=fmean(deltas),lower=means[24],upper=means[974])


def evaluate_days(days):
    decisions={k:v for d in days for k,v in d["labels"].items()}
    classes=Counter(decisions.values())
    results={arm:fmean(day[arm] for day in days) if days else None for arm in ("standard","simple","learned")}
    bounds={arm:interval([d["learned"]-d[arm] for d in days]) for arm in ("standard","simple")}
    misses=[m for d in days for m in d["misses"]]
    drift=len(days)>=10 and sum(d["learned"]-d["standard"] for d in days[-10:])<0
    reason=("A protected item was lost." if misses else "The last ten judged days lost to standard." if drift else
            "Need 30 judged days, 100 events and 20 of each label." if len(days)<30 or len(decisions)<100 or min(classes[0],classes[1])<20
            else "Gain must reach 0.25 per five with a positive 95% lower bound against both baselines."
            if not all(b and b["mean"]>=0.25 and b["lower"] is not None and b["lower"]>0 for b in bounds.values())
            else None)
    return dict(eligible=reason is None,reason=reason or "Eligible for opt-in ordering.",days=len(days),
                judged=len(decisions), useful=classes[1], not_useful=classes[0],
                needed=dict(days=max(0,30-len(days)),events=max(0,100-len(decisions)),
                            useful=max(0,20-classes[1]),not_useful=max(0,20-classes[0])),
                protected_misses=len(misses),miss_ids=misses[:20],averages=results,
                bounds=bounds,drift=drift,better_baseline=max(("standard","simple"),key=results.get) if days else None)


def utc(dt):
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def evaluate_exposures(records,model,*,reviews=None,now=None,portfolio_id=None):
    labels={}
    by_day={}
    assisted={r.details["exposure"] for r in records if r.kind=="trial" and r.action=="assisted"}
    corrections=set()
    losses=set()
    arms=("standard","simple","learned")
    corrected=Counter()
    reviewed=Counter()
    abstained=0
    for r in records:
        if r.kind=="decision":
            exposure=r.details.get("exposure")
            previous=labels.get(r.event_id)
            if exposure in assisted or (now is not None and utc(r.created_at)>now):
                continue
            if exposure and (r.action in ("duplicate","wrong_source","false_positive","withdraw") or
                    (previous and previous.details.get("exposure")==exposure and previous.action!=r.action)):
                corrections.add((exposure,r.event_id))
            labels[r.event_id]=r
        if r.kind=="exposure" and r.details.get("version")==model and r.details.get("sample"):
            by_day.setdefault(utc(r.created_at).date(),r)
    days=[]
    comparisons=[]
    invalidated=0
    incomplete=0
    missing=0
    used=set()
    for day,r in sorted(by_day.items()):
        info=r.details
        if r.id in assisted or (now is not None and utc(r.created_at)>now):
            continue
        ids=info["sample"]
        # Displacement is observable even before any ratings are submitted.
        losses.update(i for i in info["protected"] if i in info["standard"][:5] and i not in info["learned"][:5])
        if info.get("fitting_count",0)<6:
            abstained+=1
        families={entry["family"] for entry in info["candidates"] if entry["id"] in ids}
        if used & families or len(families)<len(ids):
            incomplete+=1
            continue
        if reviews is not None and not all(i in reviews.get(r.id,{}) for i in ids):
            invalidated+=1
            incomplete+=1
            continue
        # Require a separate rating from the randomized review, made after the frozen cutoff.
        valid={i:int(labels[i].action=="useful") for i in ids if i in labels and
               labels[i].details.get("exposure")==r.id and labels[i].action in ("useful","not_useful") and
               utc(r.created_at)<utc(labels[i].created_at)<=utc(r.created_at)+timedelta(days=7)}
        deadline = utc(r.created_at)+timedelta(days=7)
        if (reviews is not None and now <= deadline and info.get("portfolio_id")==portfolio_id):
            cards=[]
            for i in ids:
                decision=labels.get(i)
                linked=bool(decision and decision.details.get("exposure")==r.id)
                cards.append(dict(reviews[r.id][i], judged=i in valid,
                    rating=decision.action if linked else None,
                    rated_at=utc(decision.created_at).isoformat() if linked else None))
            comparisons.append(dict(id=r.id,cutoff=utc(r.created_at).isoformat(),expires=deadline.isoformat(),
                                    remaining=len(ids)-len(valid),items=cards))
        for arm in arms:
            for i in info[arm][:5]:
                if i in valid or (r.id,i) in corrections:
                    reviewed[arm]+=1
                    corrected[arm]+=int((r.id,i) in corrections)
        if len(valid)!=len(ids):
            missing+=len(ids)-len(valid)
            incomplete+=1
            continue
        used.update(families)
        scores={order:sum(valid[i] for i in info[order][:5]) for order in ("standard","simple","learned")}
        days.append(dict(day=day.isoformat(),labels=valid,misses=[],**scores))
    result=evaluate_days(days)
    if losses:
        result.update(eligible=False,reason="A protected item was lost.",protected_misses=len(losses),
                      miss_ids=sorted(losses)[:20])
    return dict(result,incomplete=incomplete,missing=missing,comparisons=comparisons,invalidated=invalidated,
        assisted=len(assisted),sparse=abstained,corrections={k:dict(changed=corrected[k],reviewed=reviewed[k]) for k in arms})
