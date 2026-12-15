"""Reconcile only matching issuer and quarter. Never write to an underlying thesis."""
from collections import defaultdict
from datetime import date

INPUTS = {"revenue":"Revenue and growth", "cost":"Operating margin",
          "gross_profit":"Operating margin", "net_income":"Net income"}


def reconcile(receipts):
    grouped = defaultdict(list)
    for r in receipts:
        if r["kind"] != "cover" and r["period"]:
            grouped[r["period"]].append(r)
    for r in receipts:
        for affected in r.get("affected",[]):
            if affected != r["period"] and affected in grouped:
                grouped[affected].append(r)
    events = []
    for period, records in sorted(grouped.items(), reverse=True):
        values, prior, changes, status, basis = {}, {}, {}, "review", None
        keys = set()
        conflict = False
        for source in sorted(records, key=lambda r: (r["filed"], r["kind"] != "release", r["id"])):
            if source["kind"] == "notice":
                status = "non_reliance"
                continue
            amended = source["form"].endswith("/A")
            current = source["figures"]
            key = (source["kind"], source["form"], source["filed"])
            if key in keys or (basis == "formal" and source["kind"] == "release"):
                conflict = True
            keys.add(key)
            if source["issue"] or not current:
                conflict = True
                continue
            if not amended and status == "non_reliance":
                continue
            if amended and source["kind"] == "formal" and basis == "formal":
                prior = values
                if set(prior) != set(current):
                    conflict = True
                changes = {k: v - prior[k] for k,v in current.items() if k in prior and v != prior[k]}
                status = "changed" if changes else "amended"
            elif values and any(values[k] != current[k] for k in values.keys() & current.keys()):
                conflict = True
            elif amended:
                status = "review"
            else:
                status = "preliminary" if source["kind"] == "release" else "confirmed"
            values, basis = current, source["kind"]
        events.append(dict(period=period, figures=values, prior=prior, changes=changes, basis=basis,
                           status="conflicting" if conflict else status,
                           withdrawn=any(r["withdrawn"] for r in records), ids=[r["id"] for r in records]))
    return events


def evaluate(rule, events, today, *, complete):
    outcome = dict(verdict="insufficient_evidence", passages=[], reason="Define a dated claim.")
    if not rule:
        return outcome
    metric, limit = rule["metric"], rule["threshold"]
    outcome["driver"] = INPUTS[metric]
    if date.fromisoformat(rule["expires"]) < today:
        return dict(outcome, reason="Expired. Review the definition and time window.")
    if not complete:
        return dict(outcome, reason="Incomplete, delayed or stale coverage. Check the sources.")
    dates = []
    for event in events[:rule["window"]]:
        if (event["status"] in ("review", "non_reliance", "conflicting") or event["withdrawn"]
                or metric not in event["figures"]
                or (event["basis"] != "formal" and rule["requirement"] == "formal")):
            return dict(outcome, reason="Source, definition, guidance or reliance needs review.")
        dates.append(date.fromisoformat(event["period"]))
        actual = event["figures"][metric]
        agrees = actual >= limit if rule["direction"] == "at_least" else actual <= limit
        outcome["passages"].append(dict(period=event["period"], actual=actual,
                                         side="for" if agrees else "against", ids=event["ids"]))
    if len(dates) < rule["window"] or any(not 80 <= (a-b).days <= 100 for a,b in zip(dates, dates[1:])):
        return dict(outcome, reason="Need consecutive comparable quarters.")
    if not 0 <= (today-dates[0]).days <= 150:
        return dict(outcome, reason="Latest reported period is outside the 150-day evidence window.")
    verdict = "supports" if all(p["side"]=="for" for p in outcome["passages"]) else "challenges"
    return dict(outcome, verdict=verdict, reason="Every quarter must meet the threshold. A breach contradicts it.")
