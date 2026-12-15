"""Private cases are append-only. Preview and confirmation resolve the same local inputs."""
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import BriefSource, CaseRevision, Company, Portfolio, PortfolioHolding
from app.models.research_list import CompanyResearchList, CompanyResearchListMember
from app.services import case_learning, case_watch, case_memo, case_portfolio, case_claims, case_forecasts, research_workspace
from app.services.fact_comparison import digest
from app.services.workspace_evidence import cutoff, utc


def today():
    return datetime.now(UTC).date()


def conflict():
    raise HTTPException(409, "This case or a linked input changed. Reload and preview again.")


def require(value):
    if value is None:
        raise HTTPException(404, "The case or linked item is unavailable.")
    return value


def last(history, kind):
    return next((r for r in reversed(history) if r["kind"] == kind), None)


def identity(db, user, data, lock=False):
    def read(query):
        return require(db.execute(query.with_for_update() if lock else query).first())

    company, portfolio, group = data.get("company_id"), data.get("portfolio_id"), data.get("list_id")
    result = dict(company_id=company, portfolio_id=portfolio, list_id=group, listing=None, portfolio=None)
    if company:
        row = read(select(Company.id, Company.ticker, Company.name, Company.market, Company.primary_exchange,
                          Company.currency, Company.regulatory_id, Company.isin).where(Company.id == company))
        result["listing"] = dict(row._mapping)
    if portfolio:
        book = read(select(Portfolio.name, Portfolio.base_currency).where(Portfolio.id == portfolio,
                    Portfolio.user_id == user))
        result["portfolio"] = dict(book._mapping)
    if group:
        row = read(select(CompanyResearchList.name).join(CompanyResearchListMember,
            CompanyResearchListMember.list_id == CompanyResearchList.id).where(
            CompanyResearchList.user_id == user, CompanyResearchList.id == group,
            CompanyResearchList.archived.is_(False), CompanyResearchListMember.company_id == company))
        result["list_name"] = row.name
    return result


def stream(db, user, key, lock=False):
    query = select(CaseRevision).where(CaseRevision.user_id == user, CaseRevision.case_id == str(key))
    rows = db.scalars((query.with_for_update() if lock else query).order_by(CaseRevision.revision)
                      .execution_options(populate_existing=True)).all()
    if not rows:
        require(None)
    return [dict(r.details, kind=r.kind, revision=r.revision, recorded=utc(r.created_at).isoformat()) for r in rows]


def summarize(key, history, held):
    original = history[0]
    link = last(history, "listing") or original
    decision = last(history, "decision") or {}
    due = decision.get("due")
    company, book = link["company_id"], link["portfolio_id"]
    owned = "No portfolio selected" if not book else (
        "Listing needed" if not company else "Held" if (book, company) in held else "No recorded position")
    return dict(id=key, revision=history[-1]["revision"], question=original["question"],
                observed_on=original["observed_on"], listing=link["listing"], company_id=company,
                portfolio_id=book, ownership=owned, choice=decision.get("choice", "idea"),
                reason=decision.get("reason"), next_test=decision.get("next_test"), due=due,
                due_now=bool(due and due <= today().isoformat()), evidence_state=(
                    "Gaps recorded" if decision.get("gaps") else
                    "Evidence linked" if decision.get("support") or decision.get("contrary") else "No evidence linked"))


def holdings(db, user):
    return set(db.execute(select(PortfolioHolding.portfolio_id, PortfolioHolding.company_id)
        .join(Portfolio, Portfolio.id == PortfolioHolding.portfolio_id)
        .where(Portfolio.user_id == user, PortfolioHolding.quantity != 0,
               PortfolioHolding.as_of_date <= today())).all())


def catalog(db, user, choices):
    # Only cases with open watches need local evidence. Skip their valuations and portfolio snapshots.
    cols = ("question", "observed_on", "company_id", "portfolio_id", "listing", "choice", "reason",
            "next_test", "due", "gaps", "support", "contrary", "watch", "resolution")
    rows = db.execute(select(CaseRevision.case_id, CaseRevision.kind, CaseRevision.revision,
        *(CaseRevision.details[k].label(k) for k in cols)).where(CaseRevision.user_id == user)
        .order_by(CaseRevision.id))
    groups = defaultdict(list)
    for row in rows:
        groups[row.case_id].append(dict(row._mapping))
    held = holdings(db, user)
    books = {b.id:b.name for b in db.execute(select(Portfolio.id, Portfolio.name).where(Portfolio.user_id == user))}
    items = [summarize(k,h,held) for k,h in groups.items()]
    items = [c for c in reversed(items) if c["portfolio_id"] is None or c["portfolio_id"] in books]
    for item in items:
        rows=groups[item["id"]]
        closed={r["watch"] for r in rows if r["resolution"] in ("retire","revoke")}
        if any(r["kind"]=="watch" and r["revision"] not in closed for r in rows):
            try:
                watched=db.scalars(select(CaseRevision).where(CaseRevision.user_id==user,
                    CaseRevision.case_id==item["id"],CaseRevision.kind.in_(("claim","watch","resolve")))
                    .order_by(CaseRevision.revision)).all()
                history=[dict(r.details,kind=r.kind,revision=r.revision,recorded=utc(r.created_at).isoformat()) for r in watched]
                context=dict(item,history=history,current=identity(db,user,item))
                checks=case_watch.checks(db,user,context,today())
            except HTTPException:
                item["reopen"]="Check listing or access"
                continue
            due=[r for r in checks if r["attention"]]
            if due:
                item["reopen"]=f"Review claim #{due[0]['claim']} · {due[0]['status']}"
    result = dict(items=sorted(items, key=lambda c:(not c.get("reopen"),not c["due_now"],c["due"] or "9999")),today=today())
    if choices:
        result.update(companies=[dict(r._mapping) for r in db.execute(select(
            Company.id, Company.name, Company.ticker, Company.market, Company.primary_exchange, Company.currency
        ).where(Company.active.is_(True)).order_by(Company.name, Company.id))],
            portfolios=[dict(id=k,name=v) for k,v in books.items()])
    return result


def read(db, user, key, lock=False):
    history = stream(db,user,key,lock)
    result = summarize(str(key),history,holdings(db,user))
    result["history"] = history
    result["current"] = identity(db,user,result,lock)
    result["capital"] = case_portfolio.context(db,user,result,today(),lock)
    result["claim_changes"] = case_claims.changes(db,user,result,today())
    result["checks"] = case_watch.checks(db,user,result,today(),lock)
    result["scores"] = case_learning.scores(result,today())
    return result


def decision_basis(db,user,case,action,lock):
    if action.due and action.due < today():
        raise HTTPException(422, "Choose today or a later review date.")
    company, book = case["company_id"], case["portfolio_id"]
    cards = [dict(case_claims.edition(db,user,company,key,today(),lock),side=side)
             for side,key in (("support",action.support),("contrary",action.contrary)) if key]
    basis = dict(question=case["question"], context=case["current"], citations=cards, cutoff=today(),
                 ownership=case["ownership"], positions=[], model=None)
    if book and company:
        query = select(PortfolioHolding.quantity, PortfolioHolding.currency, PortfolioHolding.as_of_date,
                       PortfolioHolding.average_cost).where(PortfolioHolding.portfolio_id == book,
                       PortfolioHolding.company_id == company, PortfolioHolding.as_of_date <= today()).order_by(PortfolioHolding.id)
        basis["positions"] = [dict(r._mapping) for r in db.execute(query.with_for_update() if lock else query)]
    if action.version:
        if not company or not case_memo.version_allowed(db,user,company,action.version,lock):
            require(None)
        try:
            _, basis["model"] = research_workspace._models(db,user,company,cutoff(today()),action.version)
        except LookupError:
            require(None)
    basis.update(case_memo.manifest(db,user,case,basis,today(),lock))
    return basis


def export_decision(db,user,key,revision):
    from app.schemas.investment_case import Decision
    case=read(db,user,key)
    selected=require(next((e for e in case["history"] if e["kind"]=="decision" and e["revision"]==revision),None))
    version=selected.get("version")
    if version and not case_memo.version_allowed(db,user,case["company_id"],version):
        version=None
    live=decision_basis(db,user,case,Decision(choice="pass",kind="decision",reason="Read only",version=version),False)
    return case_memo.export(db,user,case,revision,today(),live)


def preview(db,user,key,edit,lock=False):
    case = read(db,user,key,lock)
    if case["revision"] != edit.revision:
        conflict()
    action = edit.action
    data = action.model_dump(mode="json")
    if action.kind == "listing":
        if case["company_id"] and (case["company_id"]!=action.company_id or case["portfolio_id"]
                                   or not action.portfolio_id or action.list_id
                                   or case["listing"]!=case["current"]["listing"]):
            conflict()
        if case["portfolio_id"] not in (None,action.portfolio_id):
            conflict()
        data.update(identity(db,user,data,lock))
    elif action.kind == "claim":
        data.update(case_claims.linked(db,user,case,action,today(),lock))
    elif action.kind == "forecast":
        data.update(case_forecasts.forecast(db,user,case,action,today(),lock))
    elif action.kind == "policy":
        data.update(case_portfolio.objectives(case,action,today()))
    elif action.kind == "allocation":
        data.update(case_portfolio.compare(case,action,today()))
    elif action.kind in ("watch","resolve"):
        data.update(case_watch.command(db,user,case,action,today(),lock))
    elif action.kind == "checkpoint":
        data.update(case_learning.checkpoint(case,action,today()))
    elif action.kind == "decision":
        data.update(decision_basis(db,user,case,action,lock))
    else:
        raise HTTPException(422, "Unsupported case action.")
    data = jsonable_encoder(data, custom_encoder={Decimal:str})
    return dict(details=data, fingerprint=digest(user,str(key),edit.revision,data))


def previous(db,user,command,stamp):
    row = db.scalar(select(CaseRevision).where(CaseRevision.user_id == user,
                                               CaseRevision.request_id == str(command.request_id)))
    if row and row.request_hash != stamp:
        conflict()
    return row


def write(db,user,key,command):
    stamp = digest(str(key),command.model_dump(mode="json"))
    prior = previous(db,user,command,stamp)
    if prior:
        return read(db,user,prior.case_id)
    try:
        if key is None:
            if command.observed_on > today():
                raise HTTPException(422, "An observation cannot be in the future.")
            key, revision, kind = str(command.request_id), 1, "idea"
            data = command.model_dump(mode="json",exclude={"request_id"})
            data.update(identity(db,user,data,True))
        else:
            result = preview(db,user,key,command,True)
            if result["fingerprint"] != command.fingerprint:
                conflict()
            data, revision, kind = result["details"], command.revision+1, command.action.kind
        db.add(CaseRevision(user_id=user,case_id=str(key),request_id=str(command.request_id),request_hash=stamp,
                            revision=revision,kind=kind,details=data,created_at=datetime.now(UTC)))
        db.flush()
        response = read(db,user,key)
        db.commit()
        return response
    except (IntegrityError, HTTPException) as exc:
        db.rollback()
        prior = previous(db,user,command,stamp)
        if prior:
            return read(db,user,prior.case_id)
        if isinstance(exc,HTTPException):
            raise
        conflict()


def visible(db,user,case):
    """Recheck private sources before serializing. The frozen record is never edited."""
    from app.services.workspace_evidence import _private_query
    cards=[card for r in case["history"] for card in r.get("citations",[]) if card["key"].startswith("private.")]
    if not cards:
        return case
    active={f"private.{src.id}" for src in db.scalars(_private_query(user,case["company_id"],cutoff(today()))
            .where(BriefSource.id.in_([int(c["key"].split(".")[1]) for c in cards])))}
    history=[]
    for entry in case["history"]:
        if entry.get("citations"):
            entry=dict(entry,citations=[dict(key=c["key"],side=c["side"],edition=c["edition"],available=False,
                title="Private source unavailable",claim="Source Summary",locator="Access withdrawn",observed=c["observed"])
                if c["key"].startswith("private.") and c["key"] not in active else c for c in entry["citations"]])
        history.append(entry)
    return dict(case,history=history)
