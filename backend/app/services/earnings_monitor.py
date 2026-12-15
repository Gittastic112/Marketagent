"""Private SEC coverage for held issuers. The existing worker checks only explicitly selected issuers."""
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
import json
import re
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select
from sqlalchemy.orm import aliased

from app.models import Company, EarningsRecord as Record, Portfolio, PortfolioHolding, ProcessingRun, RawDocument, Source
from app.providers.market_data.parsing import EXCHANGES
from app.services import earnings_sources as sources
from app.services.earnings_claims import evaluate, reconcile
from app.services.market_data.risk_sessions import session_dates
from app.services.sec_ingestion import SecFilingMetadata, get_valid_sec_user_agent

RUN = "quarterly_earnings"
NY = ZoneInfo("America/New_York")
EXPECTED = "Last 210 days, up to 8 reports • SEC 10-Q, 8-K items 2.02 and 4.02, Exhibit 99.1 and amendments"


def digest(data):
    return sha256(json.dumps(data,sort_keys=True,default=str).encode()).hexdigest()


def utc(dt):
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def companies(db, owner, portfolio_id=None):
    query = (select(Company.id, Company.ticker, Company.cik, Company.market, Company.primary_exchange,
                    Company.exchange, Portfolio.id.label("portfolio"), Portfolio.name)
             .join(PortfolioHolding, PortfolioHolding.company_id == Company.id)
             .join(Portfolio, PortfolioHolding.portfolio_id == Portfolio.id)
             .where(Portfolio.user_id == owner, PortfolioHolding.quantity != 0))
    if portfolio_id:
        if not db.scalar(select(Portfolio.id).where(Portfolio.id == portfolio_id, Portfolio.user_id == owner)):
            raise LookupError
        query = query.where(Portfolio.id == portfolio_id)
    result = {}
    for co in db.execute(query.order_by(Company.ticker,Portfolio.id)):
        result.setdefault(co.id,dict(company=co,holdings=[]))["holdings"].append(dict(id=co.portfolio,name=co.name))
    return result


def coverage(co, runs, expected, now, provider):
    today = now.astimezone(NY).date()
    mic = EXCHANGES.get((co.primary_exchange or co.exchange or "").upper())
    sessions = session_dates(mic,today.year) if mic in ("XNYS","XNAS") else ()
    valid = next((utc(r.finished_at) for r in runs if r.status=="success" and r.finished_at), None)
    latest = runs[0] if runs else None
    meta = latest.metadata_json if latest else {}
    state = meta.get("state", latest.status if latest else "not_checked")
    reason = meta.get("reason","No completed check.")
    start = now
    if latest:
        delay = 30 if meta.get("retryable") else 15
        start = max(start,utc(latest.finished_at or latest.started_at)+timedelta(minutes=delay))
    future = next((day for day in sessions if day >= start.astimezone(NY).date()),None)
    if future and future != start.astimezone(NY).date():
        start = datetime.combine(future,time(7),NY).astimezone(UTC)
    configured = bool(provider and co.market=="US" and re.fullmatch(r"[0-9]{1,10}",co.cik or "")
                      and int(co.cik)>0 and sessions)
    lag = max(0,(today-date.fromisoformat(expected)).days) if expected else 0
    if latest and latest.status in ("queued","running"):
        state, reason = latest.status, "Check pending. No coverage conclusion yet."
    elif not configured:
        state, reason = "not_configured", "Requires an active SEC source, identity, CIK and supported US calendar."
    elif state in ("partial","failed"):
        reason = meta.get("reason","Check interrupted. Inspect Processing Runs.")
    elif today not in sessions:
        state, reason = "no_filing_due", "No check planned on this non-session day. Amendments remain possible."
    elif lag:
        state, reason = "delayed", "Expected filing date passed. Verify the calendar or record a new expectation."
    elif expected and expected > today.isoformat() and not latest:
        state, reason = "no_filing_due", "Before the analyst's expected filing date. Amendments can still be checked."
    stale = not valid or (now-valid)>timedelta(hours=36)
    if stale and state in ("updated","checked_unchanged"):
        state, reason = "stale", "Last valid check is over 36 hours old."
    return dict(state=state, reason=reason, expected=expected, sources=EXPECTED,
                last_attempt=utc(latest.started_at).isoformat() if latest else None,
                last_valid=valid.isoformat() if valid else None, run_id=latest.id if latest else None,
                lag_days=lag, retryable=meta.get("retryable",False), stale=stale,
                next_check=start.isoformat() if configured and future else None,
                permitted=bool(configured and future==today and start<=now and state not in ("queued","running")))


def provider_id(db):
    try:
        get_valid_sec_user_agent()
    except ValueError:
        return None
    return db.scalar(select(Source.id).where(Source.active.is_(True),Source.source_type=="sec").order_by(Source.id))


def history(db,owner,ids,now):
    runs = db.scalars(select(ProcessingRun).where(ProcessingRun.run_type==RUN, ProcessingRun.company_id.in_(ids),
         ProcessingRun.metadata_json["user_id"].as_string()==owner,ProcessingRun.started_at<=now)
         .order_by(ProcessingRun.id.desc())).all()
    records = db.scalars(select(Record).where(Record.user_id==owner,Record.company_id.in_(ids),
                         Record.created_at<=now).order_by(Record.id)).all()
    return runs, records


CHECK_MODES = ("check", "check_and_draft")
DRAFT_MODES = ("draft", "check_and_draft")


def _identity(co):
    return digest([co.cik, co.market, co.primary_exchange or co.exchange, co.ticker])


def _automation(co, setting, latest, status, now):
    mode = setting.details["mode"] if setting else "off"
    local = now.astimezone(NY)
    day = local.date()
    active = mode in CHECK_MODES
    ready = bool(status["next_check"] and latest and latest.status == "success"
                 and latest.metadata_json.get("issuer") == _identity(co))
    basis = dict(mode=mode, version=setting.id if setting else 0, enabled=active,
                 can_enable=ready, next_at=None, due=False, retry=False)
    if not active:
        return dict(basis, state="manual")
    if not latest or setting.details.get("issuer") != _identity(co) or not status["next_check"]:
        return dict(basis, state="paused")
    if latest.status in ("queued", "running"):
        return dict(basis, state="pending")
    attempted = utc(latest.started_at).astimezone(NY)
    retry = (latest.status == "failed" and status["retryable"] and attempted.date() == day
             and latest.metadata_json.get("schedule_version") == setting.id
             and not latest.metadata_json.get("retry") and not latest.created_count)
    if not ready and not retry:
        return dict(basis, state="paused")
    earliest = datetime.fromisoformat(status["next_check"]).astimezone(NY)
    first = day if retry or attempted.date() < day or attempted.hour < 7 else day + timedelta(days=1)
    mic = EXCHANGES.get((co.primary_exchange or co.exchange or "").upper())
    sessions = session_dates(mic, day.year)
    target = next((d for d in sessions if d >= max(first, earliest.date())), None)
    if not target:
        target = next(iter(session_dates(mic, day.year + 1)), None)
    if not target or (retry and target != day):
        return dict(basis, state="paused")
    start = max(datetime.combine(target, time(7), NY), earliest)
    return dict(basis, state="retry" if retry else "planned", next_at=start.astimezone(UTC).isoformat(),
                due=bool(status["permitted"] and start <= local), retry=bool(retry))


def active_schedules(now):
    """Only the most recent opt-in for a still-held issuer can wake the worker."""
    later = aliased(Record)
    newer = select(later.id).where(later.kind == "automation", later.user_id == Record.user_id,
        later.company_id == Record.company_id, later.id > Record.id).exists()
    held = select(PortfolioHolding.id).join(Portfolio, Portfolio.id == PortfolioHolding.portfolio_id).where(
        Portfolio.user_id == Record.user_id, PortfolioHolding.company_id == Record.company_id,
        PortfolioHolding.quantity != 0).exists()
    # Completed session checks can be skipped without taking the global worker lock.
    morning = datetime.combine(now.astimezone(NY).date(), time(7), NY).astimezone(UTC)
    done = select(ProcessingRun.id).where(ProcessingRun.run_type == RUN,
        ProcessingRun.company_id == Record.company_id, ProcessingRun.status == "success",
        ProcessingRun.metadata_json["user_id"].as_string() == Record.user_id,
        ProcessingRun.started_at >= morning, ProcessingRun.started_at <= now).exists()
    return select(Record).where(Record.kind == "automation", Record.created_at <= now,
        Record.details["mode"].as_string().in_(CHECK_MODES), ~newer, held, ~done)


def in_window(now):
    local = now.astimezone(NY)
    return local.hour >= 7 and local.date() in session_dates("XNYS", local.year)


def _latest_setting(db, owner, cid):
    return db.scalar(select(Record).where(Record.user_id == owner, Record.company_id == cid,
        Record.kind == "automation").order_by(Record.id.desc()).limit(1))


def enqueue_automatic(db, now):
    if not in_window(now):
        return
    for setting in db.scalars(active_schedules(now).order_by(Record.id)).all():
        owner, cid = setting.user_id, setting.company_id
        db.scalar(select(Company.id).where(Company.id == cid).with_for_update())
        current = _latest_setting(db, owner, cid)
        co = companies(db, owner).get(cid, {}).get("company")
        if not co or not current or current.id != setting.id:
            continue
        runs = db.scalars(select(ProcessingRun).where(ProcessingRun.run_type == RUN,
            ProcessingRun.company_id == cid, ProcessingRun.metadata_json["user_id"].as_string() == owner)
            .order_by(ProcessingRun.id.desc()).limit(1)).all()
        provider = provider_id(db)
        status = coverage(co, runs, None, now, provider)
        plan = _automation(co, setting, runs[0] if runs else None, status, now)
        if plan["due"]:
            db.add(ProcessingRun(company_id=cid, source_id=provider, started_at=now, status="queued",
                run_type=RUN, source_type="sec", metadata_json={"user_id": owner, "scope": EXPECTED,
                "issuer": _identity(co), "schedule_version": setting.id, "retry": plan["retry"],
                "session": now.astimezone(NY).date().isoformat()}))
    db.commit()


def _reading_key(details):
    # Compare the entire extraction, including the filing identity, dates, gaps,
    # corrections, guidance and reliance flags. The file and its lineage stay on the receipt.
    return digest({k: v for k, v in details.items() if k not in ("digest", "reprocessed_from")})


def _timeline(records):
    timeline, readings = [], {}
    for record in records:
        if record.kind != "source":
            continue
        receipt = dict(record.details, id=record.id, seen=utc(record.created_at).isoformat(), run_id=record.run_id)
        key = _reading_key(record.details)
        if key in readings and not receipt["issue"] and "reprocessed_from" not in receipt:
            receipt["same_fields_as"] = readings[key]
        else:
            readings[key] = record.id
        timeline.append(receipt)
    return timeline


def _draft_history(records, row):
    # Older workers drafted on every new hash. Keep those exact snapshots retrievable
    # without counting them as fresh research or consuming a slot in the last ten.
    through = {0: 0}
    current = 0
    for receipt in row["timeline"]:
        if "same_fields_as" not in receipt:
            current = receipt["id"]
        through[receipt["id"]] = current

    automatic, drafts, saved = {}, [], None
    complete = ("updated", "checked_unchanged")
    for record in records:
        if record.kind != "draft":
            continue
        data = record.details
        end = through.get(data["through"], data["through"])
        coverage = data["coverage"]
        snapshot = (end, data["version"], coverage["expected"])
        draft = dict(data, id=record.id)
        if record.run_id is not None and snapshot in automatic:
            original = automatic[snapshot]
            original.setdefault("repeats", []).append(draft)
            if record.identity == row["fingerprint"]:
                saved = original["id"]
            continue
        if record.run_id is not None:
            automatic[snapshot] = draft
        drafts.append(draft)
        if record.identity == row["fingerprint"] or (
            end == current and coverage["state"] in complete and row["coverage"]["state"] in complete
            and coverage["expected"] == row["coverage"]["expected"]
            and all(data[k] == row[k] for k in ("version", "events", "unresolved", "unread", "verdict"))
        ):
            saved = record.id
    return saved, drafts[-10:][::-1]


def report(db,owner,now,portfolio_id=None):
    scope = companies(db,owner,portfolio_id)
    provider = provider_id(db)
    runs, records = history(db,owner,list(scope),now)
    rows = []
    today = now.astimezone(NY).date()
    for cid, entry in scope.items():
        co = entry["company"]
        mine = [r for r in records if r.company_id==cid]
        def last(kind):
            return next((r for r in reversed(mine) if r.kind==kind),None)
        timeline = _timeline(mine)
        # A later successful interpretation of the same bytes can resolve
        # a parsing gap without changing the evidence known at an earlier cutoff.
        replacements = {r["reprocessed_from"]:r["id"] for r in timeline if "reprocessed_from" in r}
        for receipt in timeline:
            if receipt["id"] in replacements:
                receipt["reprocessed_by"] = replacements[receipt["id"]]
        active = [r for r in timeline if "reprocessed_by" not in r and "same_fields_as" not in r]
        calendar,claim,read = last("calendar"),last("claim"),last("read")
        expected = calendar.details["expected"] if calendar else None
        if expected and any(r["kind"]=="formal" and r["filed"] >= expected and not r["issue"]
                            and r["form"]=="10-Q" for r in timeline):
            expected = None
        attempts = [r for r in runs if r.company_id == cid and r.status != "cancelled"]
        status = coverage(co,attempts,expected,now,provider)
        automation = _automation(co, last("automation"), attempts[0] if attempts else None, status, now)
        events = reconcile(active)
        rule = claim.details["rule"] if claim and claim.details["action"]!="retire" else None
        verdict = evaluate(rule,events,today,complete=status["state"] in ("updated","checked_unchanged")
                           and not any(r["issue"] and not r["period"] for r in active))
        unread = [e["period"] for e in events if any(i>(read.details["through"] if read else 0) for i in e["ids"])]
        key = digest([today, [r["id"] for r in timeline], claim.id if claim else None,expected,status["state"],unread])
        row = dict(
            automation=automation, id=cid, ticker=co.ticker, holdings=entry["holdings"], coverage=status,
            timeline=timeline, events=events, verdict=verdict, claim=claim.details if claim else None,
            history=[dict(r.details, created_at=utc(r.created_at).isoformat()) for r in mine if r.kind == "claim"],
            version=claim.id if claim else 0, calendar_version=calendar.id if calendar else 0,
            fingerprint=key, unread=unread, last_read=utc(read.created_at).isoformat() if read else None,
            unresolved=[r["id"] for r in active if r["issue"] or r.get("missing")],
        )
        row["draft_id"], row["drafts"] = _draft_history(mine, row)
        rows.append(row)
    return dict(companies=rows,as_of=now.isoformat(),scheduled=any(r["automation"]["enabled"] for r in rows))


def queue(db,owner,cid,now):
    db.scalar(select(Company.id).where(Company.id==cid).with_for_update())
    row = next((r for r in report(db,owner,now)["companies"] if r["id"]==cid),None)
    if not row:
        raise LookupError
    state = row["coverage"]
    if state["state"] in ("queued","running"):
        return state["run_id"]
    if not state["permitted"]:
        raise ValueError("Check unavailable. Review calendar, configuration and cooldown.")
    run = ProcessingRun(company_id=cid,source_id=provider_id(db),started_at=now,status="queued",run_type=RUN,
                        source_type="sec",metadata_json={"user_id":owner,"scope":EXPECTED,
                            "issuer":_identity(companies(db, owner)[cid]["company"])})
    db.add(run)
    db.commit()
    return run.id


def _draft_details(row, now):
    details = {k: row[k] for k in ("coverage", "events", "unread", "unresolved", "verdict", "version")}
    return dict(details, through=max((r["id"] for r in row["timeline"]), default=0), cutoff=now.isoformat())


def record(db,owner,cid,request,now):
    if request.action=="check":
        return queue(db,owner,cid,now)
    db.scalar(select(Company.id).where(Company.id==cid).with_for_update())
    row = next((r for r in report(db,owner,now)["companies"] if r["id"]==cid),None)
    if not row:
        raise LookupError
    if request.action=="retained":
        return link_retained(db,owner,cid,now)
    kind = request.action
    key = row["fingerprint"]
    if kind == "automation":
        if not request.mode or request.version != row["automation"]["version"]:
            raise ValueError("Choose an option on the current version. Refresh to check the saved setting.")
        if request.mode in CHECK_MODES and not row["automation"]["can_enable"]:
            raise ValueError("Complete one successful manual check for this issuer before scheduling.")
        details = dict(mode=request.mode, issuer=_identity(companies(db, owner)[cid]["company"]))
        key = str(request.version)
    elif kind in ("draft","read"):
        if request.fingerprint!=key:
            raise ValueError("Evidence changed. Reload before continuing.")
        if kind=="draft" and row["draft_id"]:
            return row["draft_id"]
        through = max((r["id"] for r in row["timeline"]),default=0)
        if kind=="draft":
            details = _draft_details(row, now)
        else:
            details = dict(through=through,cutoff=now.isoformat())
            key = digest([through,now])
    elif kind=="calendar":
        if request.version!=row["calendar_version"]:
            raise ValueError("Calendar changed. Reload before continuing.")
        details = dict(expected=request.expected.isoformat() if request.expected else None)
        key = str(request.version)
    else:
        if request.version!=row["version"] or not request.reason or (kind!="revise" and not row["claim"]):
            raise ValueError("Check the current version and enter a reason.")
        rule = request.rule.model_dump(mode="json") if kind=="revise" and request.rule else (
            row["claim"]["rule"] if kind!="revise" and row["claim"]["action"]!="retire" else None)
        if not rule:
            raise ValueError("Define a claim before continuing.")
        details = dict(action=kind,reason=request.reason,rule=rule,previous=request.version,
                       definition="quarterly-gaap-usd-v1",source_ids=[r["id"] for r in row["timeline"]])
        key,kind = str(request.version),"claim"
    item = Record(user_id=owner,company_id=cid,kind=kind,identity=key,details=details,created_at=now)
    db.add(item)
    db.commit()
    return item.id


def link_retained(db,owner,cid,now):
    """Reference existing public SEC quarterly filings. This is not a provider check."""
    cik = db.scalar(select(Company.cik).where(Company.id==cid))
    if not cik:
        raise ValueError("Company needs a CIK before linking retained SEC reports.")
    query = (select(RawDocument.id,RawDocument.raw_payload_json,RawDocument.raw_text,RawDocument.url)
             .join(Source,Source.id==RawDocument.source_id)
             .where(RawDocument.company_id==cid,Source.source_type=="sec",
                    RawDocument.document_type=="sec_filing_metadata",RawDocument.ingested_at<=now,
                    RawDocument.raw_payload_json["form_type"].as_string().in_(("10-Q","10-Q/A")))
             .order_by(RawDocument.id.desc()).limit(8))
    seen = set(db.scalars(select(Record.identity).where(Record.user_id==owner,Record.company_id==cid,
                                                       Record.kind=="source")))
    count=0
    for doc in reversed(db.execute(query).all()):
        meta=doc.raw_payload_json
        try:
            filing=SecFilingMetadata(meta["accession_number"],meta["form_type"],date.fromisoformat(meta["filing_date"]),
                                     date.fromisoformat(meta["report_date"]),meta["primary_document"])
            if (not doc.raw_text or filing.filing_date>now.date()
                    or doc.url!=sources.allowed(cik,filing,filing.primary_document)):
                continue
            part=sources.capture(cik,filing,stored_body=doc.raw_text)[0]
        except (KeyError,TypeError,ValueError):
            continue
        key=digest([part["accession"],part["part"],part["digest"]])
        if key in seen:
            continue
        seen.add(key)
        db.add(Record(user_id=owner,company_id=cid,kind="source",identity=key,created_at=now,
                      details=dict(part,retained_document=doc.id)))
        count+=1
    db.commit()
    return count


def execute(db,run,now):
    started = datetime.now(UTC)
    owner, cid = run.metadata_json["user_id"],run.company_id
    db.scalar(select(Company.id).where(Company.id == cid).with_for_update())
    co = companies(db,owner).get(cid,{}).get("company")
    setting = _latest_setting(db, owner, cid)
    version = run.metadata_json.get("schedule_version")
    if version and (not setting or setting.id != version or setting.details["mode"] not in CHECK_MODES
                    or not co or setting.details["issuer"] != _identity(co)
                    or run.metadata_json.get("session") != now.astimezone(NY).date().isoformat()):
        run.status, run.finished_at = "cancelled", now
        run.metadata_json = dict(run.metadata_json, reason="Schedule, issuer, holding or session changed before execution.")
        db.commit()
        return
    draft_version = setting.id if setting and setting.details["mode"] in DRAFT_MODES else None
    run.status = "running"
    db.commit()
    state, reason, retryable = "failed","Check could not be completed.",False
    issues,skipped = [],[]
    repeated = 0
    try:
        if (not co or not run.source_id or provider_id(db)!=run.source_id
                or run.metadata_json.get("issuer", _identity(co)) != _identity(co)
                or not coverage(co,[],None,now,True)["permitted"]):
            raise ValueError("Eligibility changed")
        filings = sources.discover(co.cik)
        existing = {r.identity:r for r in db.scalars(select(Record).where(
            Record.company_id == cid, Record.user_id == owner, Record.kind == "source"))}
        seen = set(existing)
        readings = {_reading_key(r.details) for r in existing.values()}
        selected = []
        for filing in filings:
            if (now.astimezone(NY).date()-filing.filing_date).days>210:
                skipped.append(dict(accession=filing.accession_number,reason="Outside 210-day window"))
                continue
            if filing.filing_date > now.astimezone(NY).date() or (filing.report_date and filing.report_date > filing.filing_date):
                issues.append("Future filing date")
                continue
            if filing.accepted_at:
                accepted = datetime.fromisoformat(filing.accepted_at)
                if not accepted.tzinfo or accepted>now:
                    issues.append("Unverified acceptance time")
                    continue
            if filing.form_type.startswith("8-K") and not ({"2.02","4.02"} & set(filing.items.replace(" ","").split(","))):
                if not filing.items:
                    issues.append("Unclassified current report")
                skipped.append(dict(accession=filing.accession_number,reason="No matching item"))
                continue
            selected.append(filing)
        if len(filings)>=80 and (now.date()-filings[-1].filing_date).days<=210:
            issues.append("Submissions listing truncated")
        if len(selected)>8:
            issues.append("Older accessions outside the eight-report limit")
        for filing in reversed(selected[:8]):
            try:
                parts = sources.capture(co.cik,filing)
            except ValueError:
                issues.append("Unsupported or incomplete statement")
                continue
            for part in parts:
                run.fetched_count = (run.fetched_count or 0)+1
                if part["issue"]:
                    issues.append(part["issue"])
                key = digest([part["accession"],part["part"],part["digest"]])
                original = existing.get(key)
                if (original and original.details.get("issue") and not part["issue"]
                        and original.details["kind"] == part["kind"] and part["kind"] in ("cover", "release", "formal")
                        and not original.details.get("figures") and original.details.get("url") == part["url"]):
                    # Only supersede an unreadable extraction, never an amendment,
                    # a change in file bytes or a warning about non-reliance.
                    key = digest([key, "reprocessed", original.id])
                    part["reprocessed_from"] = original.id
                if key in seen:
                    run.skipped_duplicate_count += 1
                    continue
                reading = _reading_key(part)
                if reading in readings and not part["issue"] and "reprocessed_from" not in part:
                    repeated += 1
                readings.add(reading)
                db.add(Record(user_id=owner,company_id=cid,kind="source",identity=key,run_id=run.id,
                              details=part,created_at=now))
                seen.add(key)
                run.created_count += 1
        if issues:
            state,reason = "partial",issues[0]
        elif run.created_count > repeated:
            state,reason = "updated","New filing evidence. Figures remain unreviewed."
        elif repeated:
            state,reason = "checked_unchanged","File hashes changed. Tracked filing fields are unchanged."
        else:
            state,reason = "checked_unchanged","Checked scoped SEC filings. No new receipts."
    except (httpx.TimeoutException,httpx.NetworkError,TimeoutError):
        retryable, reason = True,"Provider unreachable. Retry after cooldown."
    except httpx.HTTPStatusError as exc:
        retryable = exc.response.status_code in (408,429,500,502,503,504)
        reason = "Provider declined or could not complete the request."
    except (TypeError,ValueError,KeyError,AttributeError):
        reason = "Check configuration or provider response."
    if state=="failed" and run.created_count:
        state="partial"
    run.status = {"failed":"failed","partial":"partial_success"}.get(state,"success")
    run.metadata_json = dict(run.metadata_json,state=state,reason=reason,retryable=retryable,
                             issues=issues,excluded=skipped,repeated_readings=repeated)
    if state in ("failed","partial"):
        run.error_count=max(1,len(issues))
        run.error_details_json=dict(error_type="quarterly_"+state,message=reason)
    run.finished_at=now+(datetime.now(UTC)-started) if abs(started-now)<timedelta(minutes=1) else now
    if draft_version and state == "updated":
        db.flush()
        db.scalar(select(Company.id).where(Company.id == cid).with_for_update())
        current = _latest_setting(db, owner, cid)
        if current and current.id == draft_version and cid in companies(db, owner):
            row = next(r for r in report(db, owner, run.finished_at)["companies"] if r["id"] == cid)
            if row["coverage"]["run_id"] == run.id and not row["draft_id"] and row["coverage"]["state"] == "updated":
                details = _draft_details(row, run.finished_at)
                db.add(Record(user_id=owner, company_id=cid, kind="draft", identity=row["fingerprint"],
                              details=details, created_at=run.finished_at, run_id=run.id))
                run.metadata_json = dict(run.metadata_json, draft_version=draft_version)
    db.commit()
