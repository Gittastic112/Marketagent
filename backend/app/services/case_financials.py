"""One local review item per candidate, with explicit connections to the case."""
from collections import Counter, defaultdict

from app.services.case_claims import active
from app.services.financial_receipts import evidence_report
from app.services.investment_cases import read, require


def review(db,user,key):
    case=read(db,user,key)
    company=require(case["company_id"])
    report=evidence_report(db,company,user)
    affected=defaultdict(set)
    for claim in active(case["history"]):
        for card in claim["citations"]:
            affected[card["key"]].add(claim["revision"])
    amended={k for event in case["claim_changes"] for k in event["keys"]}
    rows=[]
    for fact in report["items"]:
        source="fact."+str(fact["id"])
        versions=fact["related_versions"]
        status="recheck" if source in amended else fact["next_review"]
        changes=list(fact["changes"])
        if source in amended:
            changes.append("cited passage or source edition changed")
        previous=fact["history"][-1] if fact["history"] else None
        rows.append(dict(id=fact["id"],metric=fact["metric"],year=fact["year"],unit=fact["reported_unit"],
            value=fact["value"],missing=fact["missing"],status=status,claims=sorted(affected[source]),
            versions=versions,reason=fact["reason"],changes=changes,kind=fact["kind"],
            previous={k:previous[k] for k in ("id","decision","reason","sequence")} if previous else None,
            consequence="Check linked inputs" if versions or affected[source] else "Impact unknown"))
    rows.sort(key=lambda r:(r["status"]!="recheck",r["status"] in {"checked","history","batch"},
        not(r["claims"] or r["versions"]),-(r["year"] or 0),r["id"]))
    return dict(rows=rows,counts=Counter(r["status"] for r in rows),policy=report["policy"])
