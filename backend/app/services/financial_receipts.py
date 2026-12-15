"""Private evidence decisions. A receipt never writes or promotes a financial value."""
from collections import Counter, defaultdict
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Company, FinancialExtractionCandidate as Candidate, FinancialReceipt, RawDocument
from app.models.document_asset import DocumentAsset
from app.models.source_fact_revision import SourceFactRevision
from app.services.fact_comparison import POLICY, compare, digest, fact, relationships


def _statement(metric):
    if metric in {"cash", "current_assets", "current_liabilities", "book_equity", "debt",
                  "long_term_debt_total", "long_term_debt_current", "long_term_debt_noncurrent",
                  "commercial_paper", "short_term_borrowings", "current_debt"}:
        return "Balance sheet"
    if metric in {"revenue", "ebit", "net_income", "net_income_parent", "net_income_nci",
                  "tax_expense", "pre_tax_income", "basic_shares", "diluted_shares"}:
        return "Income statement"
    if metric in {"stock_issuances", "capex", "dividends", "buybacks", "depreciation",
                  "long_term_debt_repaid", "long_term_debt_issued", "debt_repaid", "new_debt_issued"}:
        return "Cash flows"
    return "Other evidence"


def _sources(db, company_id, documents, lock):
    # Never load ORM relationships, document binaries or unrelated source captures.
    assets = dict(db.execute(select(DocumentAsset.raw_document_id, DocumentAsset.sha256)
        .where(DocumentAsset.raw_document_id.in_(documents))).all())
    query = select(RawDocument.id, RawDocument.content_hash, RawDocument.url,
        RawDocument.raw_text, RawDocument.raw_payload_json).where(
            RawDocument.company_id == company_id, RawDocument.id.in_(documents)).order_by(RawDocument.id)
    return {doc.id: digest(doc.id, doc.content_hash, doc.url, doc.raw_text, doc.raw_payload_json, assets.get(doc.id))
            for doc in db.execute(query.with_for_update() if lock else query)}


def _snapshot(row, hashes):
    kind = "financial-evidence" if row.source_page else "sections"
    return dict(**fact(row), source_hash=hashes.get(row.raw_document_id), review_status=row.review_status,
        locator_hash=digest(row.source_locator_json, row.source_page, row.source_line_number, row.source_text,
                            row.source_cell_reference, row.source_section, row.source_table_name,
                            row.source_row_label, row.source_column_label, row.reported_label,
                            row.extraction_method, row.extraction_warnings, row.value, row.unit),
        statement=_statement(row.metric_code), href=f"/documents/{row.raw_document_id}/{kind}?candidate_id={row.id}")


def _group(row):
    return row.metric_code, row.fiscal_year, row.period_type


def _context(db, issuer, owner, *, lock=False, selected=None):
    query = select(Candidate).where(Candidate.company_id == issuer).order_by(Candidate.id)
    rows = list(db.scalars(query.with_for_update().execution_options(populate_existing=True) if lock else query))
    keys = {_group(r) for r in selected} if selected is not None else None
    relevant = [r for r in rows if keys is None or _group(r) in keys]
    statement_checks = relationships(rows)
    relevant_ids = {row.id for row in relevant}
    linked = [check for check in statement_checks if relevant_ids.intersection(check["contributors"])]
    contributors = {key for check in linked for key in check["contributors"]}
    scoped = [row for row in rows if row.id in relevant_ids or row.id in contributors]
    sources = _sources(db, issuer, {row.raw_document_id for row in scoped}, lock)
    facts = {row.id:_snapshot(row, sources) for row in scoped}
    family = defaultdict(list)
    for row in relevant:
        family[_group(row)].append(row.id)
    evidence = {key:digest(POLICY, issuer, [facts[i] for i in ids]) for key, ids in family.items()}
    dependencies = defaultdict(list)
    for check in linked:
        # Even an incomplete equation can stay incomplete while a contributor changes.
        evidence_hash = digest(check, [facts[i] for i in check["contributors"]])
        for candidate_id in check["contributors"]:
            dependencies[candidate_id].append(evidence_hash)
    history = defaultdict(list)
    for record in db.scalars(select(FinancialReceipt).where(FinancialReceipt.user_id == owner,
            FinancialReceipt.company_id == issuer, FinancialReceipt.candidate_id.in_(relevant_ids))
            .order_by(FinancialReceipt.sequence)):
        history[record.candidate_id].append(record)
    result = {}
    for row in selected if selected is not None else relevant:
        records = history[row.id]
        checks_hash = digest(dependencies[row.id])
        stamp = digest(evidence[_group(row)], row.id, checks_hash)
        result[row.id] = dict(fact=facts[row.id], records=records, stamp=stamp, checks_hash=checks_hash,
            fingerprint=digest(owner, stamp, records[-1].id if records else None),
            peers=[facts[i] for i in family[_group(row)] if i != row.id])
    return rows, result, statement_checks


def _read(record):
    at = record.created_at
    return dict(id=record.id, sequence=record.sequence, policy=record.policy, supersedes_id=record.supersedes_id,
        created_at=at if at.tzinfo else at.replace(tzinfo=UTC), decision=record.decision, reason=record.reason,
        fact=record.snapshot["fact"], replacement_id=record.snapshot.get("replacement_id"))


def _append(db, owner, evidence, decision, reason, replacement=None):
    snapshot = evidence["fact"]
    previous = evidence["records"][-1] if evidence["records"] else None
    record = FinancialReceipt(company_id=snapshot["fields"]["issuer"], user_id=owner, candidate_id=snapshot["id"],
        sequence=previous.sequence + 1 if previous else 1, supersedes_id=previous.id if previous else None,
        policy=POLICY, fingerprint=evidence["stamp"], decision=decision, reason=reason,
        snapshot=dict(fact=snapshot, replacement_id=replacement, checks_hash=evidence["checks_hash"],
                      related=[item["id"] for item in evidence["peers"]],
                      peer_hash=digest(evidence["peers"])),
        created_at=datetime.now(UTC))
    db.add(record)
    return record


def record_reviews(db, owner, selected, decision, reason):
    """Append in the caller's transaction. Never confer approval from legacy status."""
    if not owner or not selected:
        return
    db.flush()
    _, context, _ = _context(db, selected[0].company_id, owner, selected=selected)
    for row in selected:
        data = context[row.id]
        previous = data["records"][-1] if data["records"] else None
        if previous and previous.fingerprint == data["stamp"] and previous.decision == decision:
            continue
        _append(db, owner, data, decision, reason)


def decision_history(db, issuer, owner, candidate_id, recorded_through):
    query = select(FinancialReceipt).where(FinancialReceipt.company_id == issuer,
        FinancialReceipt.user_id == owner, FinancialReceipt.candidate_id == candidate_id)
    if recorded_through:
        if recorded_through.tzinfo is None:
            raise HTTPException(422, "Specify a time zone for the history cutoff.")
        query = query.where(FinancialReceipt.created_at <= recorded_through.astimezone(UTC))
    return [_read(r) for r in db.scalars(query.order_by(FinancialReceipt.sequence))]


def decide(db, issuer, owner, command):
    if not db.scalar(select(Company.id).where(Company.id == issuer).with_for_update()):
        raise HTTPException(404, "Company not found.")
    _, context, _ = _context(db, issuer, owner, lock=True)
    evidence = context.get(command.candidate_id)
    if not evidence:
        raise HTTPException(404, "Evidence not found in this company.")
    if evidence["fingerprint"] != command.fingerprint:
        raise HTTPException(409, "Evidence or decision changed. Reload to inspect the new version.")
    if command.decision == "reopen" and not evidence["records"]:
        raise HTTPException(409, "There is no previous decision to reopen.")
    if command.decision == "propose":
        if command.replacement_id not in {item["id"] for item in evidence["peers"]}:
            raise HTTPException(422, "Select a related source for this company, period and metric.")
    elif command.replacement_id is not None:
        raise HTTPException(422, "Only a proposal can name a replacement.")
    if command.decision in {"retain", "propose"} and not evidence["fact"]["source_hash"]:
        raise HTTPException(409, "The original source cannot be linked to this issuer.")
    record = _append(db, owner, evidence, command.decision, command.reason, command.replacement_id)
    try:
        db.flush()
        result = _read(record)
        db.commit()
        return result
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another decision was saved. Refresh before retrying.") from None


def _status(item, comparisons, records, stamp):
    if records:
        last = records[-1]
        if last.policy != POLICY or last.fingerprint != stamp:
            return "changed"
        if last.decision in {"retain", "reviewed"} and item["source_hash"]:
            return "checked"
        return "unresolved"
    if item["review_status"] != "needs_review":
        return "legacy"
    if any(c["status"] in {"changed", "amendment"} for c in comparisons):
        return "changed"
    if len(comparisons) == 1 and comparisons[0]["status"] == "repeated":
        return "repeated"
    return "unresolved"


def _next_review(data, status, kind):
    """Reading this list never changes the shared queue or confers review status."""
    records = data["records"]
    if not records:
        return ("history" if kind == "history" else "batch" if kind in {"statement", "component"}
                else "inspect"), []
    previous = records[-1]
    if status == "changed":
        old, new = previous.snapshot["fact"], data["fact"]
        changes = []
        for name, label in (("value", "reported value"), ("reported_unit", "unit"),
                            ("decimals", "precision"), ("fields", "reporting context"),
                            ("source_hash", "source capture"), ("locator_hash", "source details"),
                            ("review_status", "shared review status")):
            if old.get(name) != new[name]:
                changes.append(label)
        if previous.snapshot.get("peer_hash") != digest(data["peers"]):
            changes.append("related filings" if "peer_hash" in previous.snapshot else "prior comparison unavailable")
        if previous.snapshot.get("checks_hash") != data["checks_hash"]:
            changes.append("statement checks" if "checks_hash" in previous.snapshot else "prior checks unavailable")
        if previous.policy != POLICY:
            changes.append("comparison policy")
        return "recheck", changes or ["evidence version"]
    if status == "checked":
        return "checked", []
    if previous.decision in {"unresolved", "propose"}:
        return "open", []
    return ("history" if kind == "history" and previous.decision != "reopen" else "inspect"), []


def evidence_report(db, issuer, owner):
    from app.services.financial_review_batch import review_batch
    from app.services.review_decisions import _dependencies

    at = datetime.now(UTC)
    checks = review_batch(db, issuer, user_id=owner, compare=False)
    by_id = {item["id"]:item for item in checks["items"]}
    rows, context, statement_checks = _context(db, issuer, owner)
    dependencies = _dependencies(db, owner, {issuer})
    revisions = {r.financial_candidate_id:dict(revision=r.revision_number,
        observed_at=r.observed_at, superseded_at=r.superseded_at) for r in db.scalars(
        select(SourceFactRevision).where(SourceFactRevision.company_id == issuer,
            SourceFactRevision.financial_candidate_id.in_(context)))}
    items = []
    for row in rows:
        data = context[row.id]
        item = data["fact"]
        peers = [dict(candidate_id=peer["id"], **compare(item, peer)) for peer in data["peers"]]
        status = _status(item, peers, data["records"], data["stamp"])
        check = by_id.get(row.id, {})
        next_review, changes = _next_review(data, status, check.get("kind", "history"))
        items.append(dict(**item, fingerprint=data["fingerprint"], status=status, comparisons=peers,
            next_review=next_review, changes=changes,
            source_revision=revisions.get(row.id), related_versions=sorted(dependencies.get((issuer, row.metric_code), set())),
            history=[_read(record) for record in data["records"]], kind=check.get("kind", "history"),
            reason=check.get("reason", "Existing candidate history. No new approval inferred.")))
    return dict(company_id=issuer, checked_at=at, policy=POLICY, counts=Counter(i["status"] for i in items),
                items=items, checks=statement_checks)
