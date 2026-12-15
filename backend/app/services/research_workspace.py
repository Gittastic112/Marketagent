"""Dated issuer context, immutable notes, and voluntary local task measurements."""
import csv
from datetime import UTC, datetime
from io import StringIO

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import CaseRevision, Company, Portfolio, PortfolioHolding, ResearchRecord, ThesisAssumption, ThesisNote
from app.models.dcf import DcfAssumptionSet as Version, ValuationModel
from app.services.assumption_diff_service import AssumptionDiffService
from app.services.assumption_provenance import required_fields_by_model, unavailable_discount_component
from app.services.fact_comparison import digest
from app.services.workspace_evidence import cutoff, evidence_list, source_detail, utc


class Changed(Exception):
    pass


def _unit(field, currency):
    if field in {"diluted_shares", "basic_shares"}:
        return "shares"
    if field in {"beta", "sales_to_capital_ratio"}:
        return "ratio"
    if field in {"company_age", "projection_years_count"}:
        return "years"
    if field in {"revenue_growth_years_json", "target_operating_margin", "current_operating_margin", "tax_rate",
                 "risk_free_rate", "equity_risk_premium", "cost_of_equity", "pre_tax_cost_of_debt", "debt_to_capital",
                 "equity_to_capital", "wacc_start", "wacc_terminal", "terminal_growth_rate", "terminal_roic",
                 "probability_of_failure", "target_roe"}:
        return "fraction"
    if field.endswith(("story", "text", "method", "note", "currency")) or field == "scenario":
        return "text"
    if field == "current_market_price":
        return (currency or "unknown") + "/share"
    return currency or "currency unknown"


def _models(db, user, company_id, end, version):
    query = (select(Version, ValuationModel.model_type).join(ValuationModel)
             .where(ValuationModel.company_id == company_id, ValuationModel.user_id == user,
                    ValuationModel.created_at <= end, Version.created_at <= end, Version.updated_at <= end)
             .order_by(Version.created_at.desc(), Version.id.desc()))
    available = db.execute(query.with_only_columns(Version.id, Version.valuation_model_id,
                           Version.scenario, Version.created_at, maintain_column_froms=True).limit(150)).all()
    choices = [dict(id=v.id, model=v.valuation_model_id, scenario=v.scenario,
                    saved=utc(v.created_at).isoformat()) for v in available]
    selected = db.execute(query.where(Version.id == version) if version else query.limit(1)).first()
    if not selected:
        if version:
            raise LookupError
        return [], None
    current, model_type = selected
    previous = db.scalar(query.with_only_columns(Version).where(
        Version.valuation_model_id == current.valuation_model_id, Version.scenario == current.scenario,
        (Version.created_at < current.created_at) |
        ((Version.created_at == current.created_at) & (Version.id < current.id))).limit(1))
    fields = AssumptionDiffService.DIFF_FIELDS
    inputs = {key:getattr(current, key) for key in fields}
    required = required_fields_by_model().get(model_type, [])
    missing = [key for key in required if inputs.get(key) in (None, "", {})
               and not unavailable_discount_component(key, inputs.get(key), inputs, model_type)]
    rows = []
    for key, value in inputs.items():
        old = getattr(previous, key) if previous else None
        if value is None and old is None and key not in required:
            continue
        rows.append(dict(field=key, current=value, previous=old,
                         unit=_unit(key, current.cash_flow_currency),
                         old_unit=_unit(key, previous.cash_flow_currency) if previous else None,
                         changed=bool(previous and (value != old or
                            _unit(key, previous.cash_flow_currency) != _unit(key, current.cash_flow_currency)))))
    return choices, dict(id=current.id, model=current.valuation_model_id, scenario=current.scenario,
                         previous=previous.id if previous else None, stale=current.is_stale, missing=missing,
                         rows=rows, saved=utc(current.created_at).isoformat())


def _portfolio(db, user, company_id, end, portfolio_id):
    if not portfolio_id:
        return None
    created = db.scalar(select(Portfolio.created_at).where(Portfolio.id == portfolio_id, Portfolio.user_id == user))
    if not created:
        raise LookupError
    if utc(created) > end:
        return None
    portfolio = portfolio_id
    positions = db.scalars(select(PortfolioHolding).where(PortfolioHolding.company_id == company_id,
        PortfolioHolding.portfolio_id == portfolio, PortfolioHolding.as_of_date <= end.date(),
        PortfolioHolding.updated_at <= end).order_by(PortfolioHolding.id))
    return dict(id=portfolio, positions=[dict(quantity=str(p.quantity), currency=p.currency,
        date=p.as_of_date.isoformat()) for p in positions])


def _context(db, user, issuer, context):
    end = cutoff(context.on)
    ticker = db.scalar(select(Company.ticker).where(Company.id == issuer))
    if not ticker:
        raise LookupError
    versions, model = _models(db, user, issuer, end, context.version)
    book = _portfolio(db, user, issuer, end, context.portfolio_id)
    return dict(company_id=issuer, ticker=ticker, on=context.on.isoformat(),
                versions=versions, model=model, portfolio=book)


def _revisit(note, current, model, portfolio):
    """Compare what was cited with the bounded evidence already authorized for this date."""
    changes = []
    for index, old in enumerate(note.citations or []):
        label = "Contrary" if index else "Primary"
        now = current.get(old["key"])
        if not now or not now["available"]:
            changes.append(dict(reason=label+" evidence unavailable in this view", key=None))
        elif now["fingerprint"] != old["fingerprint"]:
            changes.append(dict(reason=label+" evidence changed", key=now["key"]))
    if note.model and model and note.model.get("model") == model["model"]:
        if note.model.get("id") != model["id"]:
            changes.append(dict(reason="Different model version selected",key=None))
        elif note.model.get("input_hash") != digest(model["rows"]):
            changes.append(dict(reason="Selected model inputs changed",key=None))
    if note.book and portfolio and note.book.get("id")==portfolio["id"] and note.book!=portfolio:
        changes.append(dict(reason="Selected portfolio positions differ",key=None))
    return dict(id=note.id, on=note.as_of.isoformat(), saved=utc(note.created_at).isoformat(),
                next_test=note.next_test, changes=changes)


def workspace(db, user, issuer, context):
    result = _context(db, user, issuer, context)
    end = cutoff(context.on)
    cards, truncated = evidence_list(db, user, issuer, end)
    assumptions = db.execute(select(ThesisAssumption.id, ThesisAssumption.description, ThesisNote.id.label("note"))
        .join(ThesisNote, ThesisNote.id == ThesisAssumption.thesis_note_id)
        .where(ThesisNote.user_id == user, ThesisNote.company_id == issuer, ThesisAssumption.updated_at <= end,
               ThesisAssumption.created_at <= end, ThesisNote.created_at <= end)
        .order_by(ThesisAssumption.id.desc()).limit(50))
    current = {card["key"]: card for card in cards}
    details = ResearchRecord.details
    notes = db.execute(select(ResearchRecord.id, ResearchRecord.as_of, ResearchRecord.created_at,
        details["citations"].label("citations"), details["next_test"].as_string().label("next_test"),
        details["model"].label("model"), details["portfolio"].label("book"))
        .where(ResearchRecord.user_id == user, ResearchRecord.company_id == issuer,
               ResearchRecord.kind == "note", ResearchRecord.created_at <= end, ResearchRecord.as_of <= context.on)
        .order_by(ResearchRecord.id.desc()).limit(100))
    assumptions = [dict(row._mapping) for row in assumptions]
    # A backfilled document must not displace a currently open case test.
    seen, preferred = set(), None
    details = CaseRevision.details
    for row in db.execute(select(CaseRevision.case_id, details["choice"].as_string(),
            details["support"].as_string(), details["contrary"].as_string(),
            details["context"]["portfolio_id"].as_integer()).where(
            CaseRevision.user_id == user, CaseRevision.created_at <= end, CaseRevision.kind == "decision",
            details["context"]["company_id"].as_integer() == issuer).order_by(CaseRevision.id.desc())):
        key, choice, support, contrary, book = row
        if key in seen or (book and book != context.portfolio_id):
            continue
        seen.add(key)
        if choice in ("watch","investigate"):
            preferred = next((k for k in (contrary,support) if k in current), None)
            if preferred:
                break
    result.update(preferred_source=preferred, assumptions=assumptions, evidence=cards, truncated=truncated,
        display_key=digest("research-table", user)[:24],
        notes=[_revisit(n, current, result["model"], result["portfolio"]) for n in notes],
        inputs=digest(issuer, result["on"], result["model"], result["portfolio"], assumptions,
                      [(item["key"], item["fingerprint"]) for item in cards]))
    return result


def preview(db, user, issuer, command, *, lock=False):
    basis = _context(db, user, issuer, command)
    basis.pop("versions")
    if basis["model"]:
        model = basis["model"]
        model["input_hash"] = digest(model["rows"])
        model["rows"] = [row for row in model["rows"] if row["changed"]]
    citations = []
    for key in [command.source, command.contrary]:
        if key:
            card = source_detail(db, user, issuer, command.on, key, lock=lock)
            if not card["available"]:
                raise Changed("Source unavailable. Select another source before saving.")
            card.pop("excerpt")
            citations.append(card)
    details = dict(**basis, citations=citations, choice=command.choice, assumption=command.assumption,
                   judgment=command.judgment, implication=command.implication, next_test=command.next_test,
                   exportable=all(item["exportable"] for item in citations))
    return dict(**details, fingerprint=digest(user, details))


def _read(row):
    if not row:
        raise LookupError
    return dict(id=row.id, saved=utc(row.created_at).isoformat(), **row.details)


def note(db, user, issuer, note_id):
    return _read(db.scalar(select(ResearchRecord).where(ResearchRecord.id == note_id,
        ResearchRecord.user_id == user, ResearchRecord.company_id == issuer, ResearchRecord.kind == "note")))


def _existing(db, user, request_id, stamp):
    row = db.scalar(select(ResearchRecord).where(ResearchRecord.user_id == user,
                                               ResearchRecord.request_id == request_id))
    if row and row.request_hash != stamp:
        raise Changed("This request already saved different content. Preview again.")
    return row


def record(db, user, issuer, command, kind):
    body = command.model_dump(mode="json")
    if kind == "study":
        # Unchanged legacy retries must keep the original request hash.
        for field in ("first_issue_ms", "interruptions", "repeated_decisions"):
            if field not in command.model_fields_set:
                body.pop(field, None)
    stamp = digest(issuer, kind, body)
    request = str(command.request_id)
    row = _existing(db, user, request, stamp)
    if row:
        return _read(row)
    if kind == "note":
        details = preview(db, user, issuer, command, lock=True)
        if command.fingerprint != details["fingerprint"]:
            raise Changed("The evidence or inputs changed. Review a fresh preview.")
    else:
        current = workspace(db, user, issuer, command)
        if command.mode == "personal" and command.on != datetime.now(UTC).date():
            raise ValueError("Use replay mode for historical dates.")
        if command.inputs != current["inputs"]:
            raise Changed("Inputs changed during this session. Start a new comparison.")
        details = command.model_dump(mode="json", exclude={"request_id"})
    row = ResearchRecord(user_id=user, company_id=issuer, request_id=request, request_hash=stamp,
                         kind=kind, as_of=command.on, details=details, created_at=datetime.now(UTC))
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        row = _existing(db, user, request, stamp)
        if not row:
            raise Changed("Unable to confirm the save. Check history before retrying.") from None
    return _read(row)


def study(db, user):
    records = [_read(row) for row in db.scalars(select(ResearchRecord).where(
        ResearchRecord.user_id == user, ResearchRecord.kind == "study").order_by(ResearchRecord.id.desc()))]
    days = {r["saved"][:10] for r in records if r["mode"] == "personal" and r["outcome"] == "completed"}
    by_mode = {}
    for mode in ("personal", "assisted", "replay"):
        trials = [r for r in records if r["mode"]==mode]
        by_mode[mode] = dict(
            attempts=len(trials), completed=sum(r["outcome"]=="completed" for r in trials),
            blocked=sum(r["outcome"]=="blocked" for r in trials),
            misses=sum(r["misses"] for r in trials),
            first_issue_count=sum(r.get("first_issue_ms") is not None for r in trials),
            interruptions=sum(r.get("interruptions",0) for r in trials),
            repeated_decisions=sum(r.get("repeated_decisions",0) for r in trials),
        )
    completed = {r["task"] for r in records if r["mode"]=="personal" and r["outcome"]=="completed"}
    tasks = ("onboarding","quiet_day","earnings","correction","broken_source","close","return")
    return dict(personal_days=len(days), days_left=max(0,5-len(days)), by_mode=by_mode,
                untried=[task for task in tasks if task not in completed], sessions=records)


def _cell(value):
    text = str(value)
    return "'" + text if text.lstrip().lstrip("\ufeff").lstrip().startswith(("=", "+", "-", "@", "'")) else text


def export_note(db, user, issuer, note_id):
    saved = note(db, user, issuer, note_id)
    if not saved["exportable"]:
        raise PermissionError
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["Classification", "Field", "Value", "Source", "Published", "Observed"])
    for item in saved["citations"]:
        current = source_detail(db, user, issuer, datetime.fromisoformat(saved["on"]).date(), item["key"])
        if not current["exportable"] or current["fingerprint"] != item["fingerprint"]:
            raise Changed("Citation changed or no longer available for export.")
        writer.writerow(map(_cell, [item["claim"], item["review"], item["title"], item["href"],
                                   item["published"] or "Unknown", item["observed"]]))
    for key in ("on", "saved", "ticker", "choice", "assumption", "judgment", "implication", "next_test"):
        writer.writerow(["Source Summary" if key in ("on","saved","ticker") else "User Assumption", key, _cell(saved[key])])
    if saved["model"]:
        writer.writerow(["User Assumption", "Saved model version", saved["model"]["id"]])
        for row in saved["model"]["rows"]:
            writer.writerow(["User Assumption", row["field"], _cell(row["current"]), _cell(row["unit"])])
    return {"csv":stream.getvalue()}
