"""Group a live, owner-scoped queue without granting approval or dropping evidence."""
from collections import defaultdict
from datetime import UTC, datetime, timedelta
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import FinancialExtractionCandidate as Candidate, Portfolio, PortfolioHolding, ProcessingRun, ReviewActivity
from app.models.dcf import DcfAssumptionSet, DcfDecisionLog, ValuationModel
from app.services.financial_review_batch import queue_preview_token, review_batch
from app.services.processing_run_visibility import visible_processing_run_filter
from app.services.review_queue import build_review_queue
from app.services.valuation_review import version_receipt_data

POLICY = "review-order-v1"


def _digest(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def _utc(value):
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def _dependencies(db, owner, issuers):
    """Only an explicit source binding in a current owned receipt establishes a dependency."""
    versions = (select(ValuationModel.company_id, ValuationModel.id.label("model"),
        DcfAssumptionSet.id.label("version"), func.row_number().over(partition_by=ValuationModel.id,
        order_by=(DcfAssumptionSet.created_at.desc(), DcfAssumptionSet.id.desc())).label("pos"))
        .join(DcfAssumptionSet, DcfAssumptionSet.valuation_model_id == ValuationModel.id)
        .where(ValuationModel.user_id == owner, ValuationModel.company_id.in_(issuers)).subquery())
    result = defaultdict(set)
    query = (select(versions.c.company_id, DcfDecisionLog)
        .join(DcfDecisionLog, DcfDecisionLog.assumption_set_id == versions.c.version)
        .where(versions.c.pos == 1, DcfDecisionLog.valuation_model_id == versions.c.model,
               DcfDecisionLog.decision_type.startswith("version_save:")))
    for company, log in db.execute(query):
        sources = version_receipt_data(log).get("sources")
        for source in sources if isinstance(sources, list) else []:
            if isinstance(source, dict) and isinstance(source.get("metric"), str):
                result[company, source["metric"]].add(log.assumption_set_id)
    return result


def _financial_context(db, items, user_id):
    pending = {item["company_id"] for item in items if item["domain"] == "financial"
               and item["state"] == "needs_review"}
    checks, stamps = {}, {}
    for company in sorted(pending):
        report = review_batch(db, company, user_id=user_id, compare=False)
        stamps[company] = report["fingerprint"]
        checks.update((item["id"], item) for item in report["items"])
    metrics = dict(db.execute(select(Candidate.id, Candidate.metric_code)
        .where(Candidate.company_id.in_(pending), Candidate.review_status == "needs_review")).all()) if pending else {}
    return checks, stamps, metrics, _dependencies(db, user_id, pending) if pending else {}


def _group(items, view, context):
    checks, stamps, metrics, dependencies = context
    groups = {}
    for item in items:
        domain, issuer, row_id = item["domain"], item["company_id"], item["record_id"]
        kind = domain
        fingerprint = ""
        related = set()
        if domain == "financial" and item["state"] == "needs_review":
            check = checks.get(row_id)
            if check and _utc(check["updated_at"]) != item["relevant_at"]:
                check = None
            kind = "matches" if check and check["eligible"] else check["kind"] if check else "incomplete"
            item["reason"] = check["reason"] if check else "Evidence changed during review. Refresh to compare it."
            related = dependencies.get((issuer, metrics.get(row_id)), set())
            fingerprint = stamps.get(issuer, "")
        grouped = view == "decisions" and kind == "matches"
        key = _digest("matches", issuer)[:32] if grouped else _digest(domain, row_id)[:32]
        group = groups.setdefault(key, dict(group_id=key, kind=kind, members=[], related_versions=set(),
            source_status="missing" if kind == "incomplete" else "failed" if domain == "source_failure" else
            "matched" if kind == "matches" else "inspect", evidence=fingerprint))
        group["members"].append(item)
        group["related_versions"].update(related)
    for group in groups.values():
        group["count"] = len(group["members"])
        group["related_versions"] = sorted(group["related_versions"])
        group["fingerprint"] = _digest(group.pop("evidence"), group["members"], group["related_versions"])
    return list(groups.values())


def _order(groups, holdings, captured, dispositions):
    # Pin conflicts, explicit dependencies, alerts and thesis impacts. Give each
    # issuer/domain a turn within a priority level before repeating its backlog.
    turns = defaultdict(int)
    for group in groups:
        first, kind = group["members"][0], group["kind"]
        saved = bool(group["related_versions"])
        high = saved or kind in {"conflict", "alert", "thesis", "source_failure"}
        held = first["company_id"] in holdings
        age = max((captured - m["relevant_at"]).days for m in group["members"])
        reasons = [dict(conflict="Conflicting reported evidence", amendment="Amendment needs comparison",
            thesis="Unreviewed thesis evidence", alert="Open alert", source_failure="Unresolved source run",
            matches="Matches retained source. No approval inferred").get(kind, "Workflow needs a check")]
        if saved:
            reasons.append("Metric linked to a saved version")
        if held:
            reasons.append("Current holding")
        reasons.append(f"Oldest record is {age} days old")
        group["severity"] = "critical" if high else "routine" if kind == "matches" else "review"
        last = dispositions.get(group["group_id"])
        deferred = bool(last and last.fingerprint == group["fingerprint"] and last.action == "defer"
                        and _utc(last.expires_at) > datetime.now(UTC))
        group.update(deferred_until=_utc(last.expires_at) if deferred else None,
                     deferred_reason=last.reason if deferred else None)
        tier = 0 if high else 3 if deferred else 1 if kind != "matches" or age >= 7 else 2
        if kind == "matches" and age >= 7:
            reasons.append("Waiting at least a week")
        group["reasons"] = reasons
        group["_priority"] = (tier, not held, -age, group["group_id"])
        for member in group["members"]:
            member["severity_basis"] = " · ".join([POLICY, *reasons])
    groups.sort(key=lambda g: g["_priority"])
    for group in groups:
        first = group["members"][0]
        seq = group.pop("_priority")
        key = (seq[0], first["company_id"], first["domain"])
        group["_order"] = (seq[0], turns[key], *seq[1:])
        turns[key] += 1
    groups.sort(key=lambda g: g["_order"])
    for group in groups:
        del group["_order"]


def _activity(db, user_id):
    a = ReviewActivity
    last = db.scalar(select(a).where(a.user_id == user_id).order_by(a.sequence.desc()).limit(1))
    current = {}
    if last:
        recent = (select(func.max(a.sequence)).where(a.user_id == user_id, a.action.in_(["defer", "resume"]))
                  .group_by(a.group_id))
        current = {row.group_id: row for row in db.scalars(select(a).where(a.user_id == user_id, a.sequence.in_(recent)))}
    return last, current


def _match_batches(groups, context, user_id, limit):
    """Keep the queue unchanged, prepare only confirmed source matches across its pages."""
    checks, stamps, _, _ = context
    for position, group in enumerate(groups):
        if group["kind"] != "matches" or group["deferred_until"]:
            continue
        members = group["members"]
        company = members[0]["company_id"]
        ids = [item["record_id"] for item in members[:250]]
        yield dict(company_id=company, ticker=members[0]["ticker"], count=len(members),
                   candidate_ids=ids, components=sum(checks[i]["kind"] == "component" for i in ids),
                   preview_token=queue_preview_token(company, user_id, stamps[company], ids),
                   page=position // limit + 1, group_id=group["group_id"])


def review_decisions(db, user_id, *, view, state=None, company_id=None, portfolio_id=None, domain=None,
                     limit=6, page=1, cursor=None, focus_ids=None):
    now = datetime.now(UTC)
    captured = now
    if cursor:
        try:
            captured = datetime.fromtimestamp(int(cursor.split("-")[0]) / 1_000_000, UTC)
        except (OverflowError, OSError, ValueError):
            raise HTTPException(422, "Invalid inbox cutoff.") from None
        if captured > now:
            raise HTTPException(422, "The review cutoff is in the future.")
    report = build_review_queue(db, user_id, state=state, company_id=company_id, portfolio_id=portfolio_id,
                                domain=domain, captured=captured, limit=None, focus_ids=focus_ids)
    items = report["items"]
    if len({r["identity"] for r in items}) != report["total"]:
        raise HTTPException(409, "Review records changed. Refresh to reconcile the current list.")
    context = _financial_context(db, items, user_id)
    groups = _group(items, view, context)
    held = select(PortfolioHolding.company_id).join(Portfolio).where(
        Portfolio.user_id == user_id, PortfolioHolding.quantity != 0)
    if portfolio_id:
        held = held.where(Portfolio.id == portfolio_id)
    last, dispositions = _activity(db, user_id)
    _order(groups, set(db.scalars(held)), captured, dispositions)
    if view == "decisions" and state == "needs_review" and focus_ids is None:
        report["match_batches"] = list(_match_batches(groups, context, user_id, limit))
    # A cursor pins the owner, cutoff, view, filter, underlying evidence and order.
    # Recompute the projection on every read. No server-side financial cache.
    scope = dict(company_id=company_id, portfolio_id=portfolio_id, state=state, domain=domain, view=view)
    cutoff = round(captured.timestamp() * 1_000_000)
    digest = _digest(POLICY, user_id, company_id, scope, limit, cutoff,
                     [(g["group_id"], g["fingerprint"], g["deferred_until"]) for g in groups])
    token = f"{cutoff}-{digest[:32]}"
    if cursor and cursor != token:
        raise HTTPException(409, "The review list changed. Refresh before continuing.")
    offset = (page - 1) * limit
    visible = groups[offset:offset + limit]
    critical = [i for i, g in enumerate(groups) if g["severity"] == "critical"]
    missing = sum(g["count"] for g in groups if g["source_status"] == "missing")
    gaps = []
    skipped = select(ProcessingRun.id).where(
        visible_processing_run_filter(user_id), ProcessingRun.status == "skipped",
        ProcessingRun.source_type.in_(("sec", "rss", "fred", "market_data", "macro")),
        ProcessingRun.started_at.between(captured - timedelta(days=7), captured))
    if portfolio_id:
        skipped = skipped.where(ProcessingRun.company_id.in_(held))
    if company_id:
        skipped = skipped.where(ProcessingRun.company_id == company_id)
    if focus_ids is not None:
        skipped = skipped.where(ProcessingRun.company_id.in_(focus_ids))
    skipped_ids = list(db.scalars(skipped.order_by(ProcessingRun.started_at.desc(), ProcessingRun.id.desc()).limit(10)))
    if skipped_ids:
        gaps.append("Skipped source attempts in the last seven days. Showing up to ten most recent.")
    if missing:
        gaps.append(f"{missing} candidates lack a verified source match. Inspect individually.")
    if report["counts"]["waiting_for_source"]:
        gaps.append(f'{report["counts"]["waiting_for_source"]} source attempts failed or completed partly.')
    position = None
    if last and all(last.scope_json.get(key) == value for key, value in scope.items()):
        index = next((i for i, g in enumerate(groups) if g["group_id"] == last.group_id and
                      g["fingerprint"] == last.fingerprint), None)
        if index is not None:
            position = dict(scope, group_id=last.group_id, page=1 + index // limit)
    report.update(items=[g["members"][0] for g in visible], returned=len(visible), view=view,
        group_total=len(groups), groups=visible, critical_count=len(critical),
        critical_pages=sorted({i // limit + 1 for i in critical}), policy_version=POLICY,
        conflict_count=sum(g["count"] for g in groups if g["kind"] == "conflict"),
        cursor=token, activity_version=last.sequence if last else 0, position=position,
        source_status="partial" if gaps else "covered" if items else "empty", gaps=gaps, skipped_run_ids=skipped_ids,
        limit=limit, page=page, has_next=offset+len(visible) < len(groups), truncated=len(groups) > len(visible))
    return report


def save_activity(db, user_id, command):
    scope = command.model_dump(include={"view", "state", "domain", "portfolio_id", "company_id"})
    report = review_decisions(db, user_id, **scope, cursor=command.cursor, limit=command.limit,
                              page=command.page)
    group = next((g for g in report["groups"] if g["group_id"] == command.group_id), None)
    if not group or report["activity_version"] != command.expected_version:
        raise HTTPException(409, "Another tab or new evidence changed this review. Refresh first.")
    _, dispositions = _activity(db, user_id)
    prior = dispositions.get(command.group_id)
    now = datetime.now(UTC)
    row = ReviewActivity(user_id=user_id, sequence=command.expected_version + 1, created_at=now,
        action=command.action, group_id=command.group_id, fingerprint=group["fingerprint"],
        scope_json={**scope, "policy_version": report["policy_version"], "reasons": group["reasons"]},
        prior_action=prior.action if prior else None, reason=command.reason.strip() if command.reason else None,
        expires_at=now + timedelta(hours=command.hours) if command.hours else None)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Position changed in another tab. Refresh before retrying.") from None
    return dict(version=command.expected_version + 1, group_id=command.group_id)
