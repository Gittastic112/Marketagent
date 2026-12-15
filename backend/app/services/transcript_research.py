"""Edition-specific SEC prepared remarks, private passage reviews and opt-in overlapping polls."""

from datetime import UTC, datetime, time, timedelta
from hashlib import sha256
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, RawDocument
from app.models.transcript_research import TranscriptPassageReview, TranscriptPollSchedule
from app.providers.research_sources.errors import SourceAdapterError
from app.providers.research_sources.issuer_transcripts import (
    CIK,
    COVERAGE,
    EDITIONS,
    align,
    discover_filings,
    fetch_edition,
    passages,
    verified_text,
)
from app.schemas.source_adapters import SourceAdapterResult
from app.schemas.transcript_research import TranscriptPoll
from app.services.processing_runs import start_processing_run
from app.services.sec_xbrl_extractor import company_sec_cik
from app.services.source_adapters.workflows import _company, _document, audited_action

ADAPTER = "sec_issuer_transcript"
BY_ACCESSION = {edition.accession: edition for edition in EDITIONS}


def _supported(company):
    return company.market == "US" and str(company_sec_cik(company) or "").zfill(10) == CIK


def _require(company):
    if not _supported(company):
        raise SourceAdapterError(
            "TRANSCRIPT_COVERAGE_UNAVAILABLE",
            "This issuer lacks qualified first-party transcript coverage.",
            422,
        )


def _rows(db, company_id):
    return list(
        db.scalars(
            select(RawDocument)
            .where(
                RawDocument.company_id == company_id,
                RawDocument.document_type == "earnings_transcript",
                RawDocument.raw_payload_json["adapter"].as_string() == ADAPTER,
            )
            .order_by(RawDocument.published_at, RawDocument.id)
        )
    )


def _verified_original(edition, row):
    text = verified_text(edition, row.raw_text)
    digest = sha256(text.encode("ascii")).hexdigest()
    if row.url != edition.url or row.raw_payload_json.get("source_sha256") != digest:
        raise SourceAdapterError(
            "TRANSCRIPT_ORIGINAL_CHANGED", "The stored transcript locator or source hash changed.", 409
        )
    return text


def poll(db: Session, company_id, request, *, user_agent):
    company = _company(db, company_id)
    _require(company)
    now = datetime.now(UTC)
    cutoff = request.published_before.astimezone(UTC) if request.published_before else min(
        now, datetime.combine(request.as_of, time.max, UTC)
    )
    start = request.as_of - timedelta(days=request.overlap_days - 1)
    eligible = [e for e in EDITIONS if e.published <= cutoff and e.published.date() >= start]
    notices, pages = ({}, 0) if request.replay else discover_filings(start, cutoff, user_agent)
    if not request.replay and any(
        notices.get(e.accession, {}).get("published_at") != e.published.isoformat()
        or notices[e.accession]["form"] != ("8-K" if e.version == 1 else "8-K/A")
        for e in eligible
    ):
        raise SourceAdapterError(
            "TRANSCRIPT_NOTICE_MISMATCH",
            "A qualified exhibit no longer matches its official SEC submission notice.",
            409,
        )
    call_ids = {e.call_id for e in eligible}
    # Include a predecessor outside the overlap when its correction is inside it.
    selected = [e for e in EDITIONS if e.call_id in call_ids and e.published <= cutoff]
    retained = {row.raw_payload_json["accession"]: row for row in _rows(db, company_id)}
    originals = {}
    for edition in selected:
        existing = retained.get(edition.accession)
        if existing:
            _verified_original(edition, existing)
        if request.replay:
            if existing is None:
                raise SourceAdapterError(
                    "TRANSCRIPT_ORIGINAL_MISSING",
                    "This archive window has an edition that has not been retained locally.",
                    409,
                )
        else:
            originals[edition.accession] = fetch_edition(edition, user_agent)
    retrieved = {key: sha256(body.encode("ascii")).hexdigest() for key, body in originals.items()}
    ids, created = [], 0
    if originals:
        # SQLite's legacy transaction mode defers BEGIN past SELECT and SAVEPOINT.
        # Ensure the existing document helper's savepoints join one outer transaction.
        conn = db.connection()
        if conn.dialect.name == "sqlite" and not conn.connection.driver_connection.in_transaction:
            conn.exec_driver_sql("BEGIN")
        # Serialize new editions after network I/O. Another poll may have stored a
        # byte-distinct delivery of the same verified accession in the meantime.
        db.scalar(select(Company.id).where(Company.id == company_id).with_for_update())
        retained = {row.raw_payload_json["accession"]: row for row in _rows(db, company_id)}
    for edition in selected:
        if edition.accession in retained:
            existing = retained[edition.accession]
            _verified_original(edition, existing)
            ids.append(existing.id)
            continue
        original = originals[edition.accession]
        doc, added = _document(
            db,
            adapter=ADAPTER,
            company_id=company_id,
            record_id=edition.call_id,
            title=edition.title + " · " + edition.accession,
            kind="earnings_transcript",
            raw_payload={"accession": edition.accession, "source_sha256": retrieved[edition.accession]},
            text=original,
            metadata={
                "accession": edition.accession,
                "source_sha256": retrieved[edition.accession],
                "version": edition.version,
                "call_date": edition.call,
                "publication_basis": "SEC acceptanceDateTime",
                "source_cik": CIK,
                "submission_metadata_url": f"https://data.sec.gov/submissions/CIK{CIK}.json",
                "claim_type": "Source Summary",
                "original_encoding": "ASCII",
                "section": "prepared_remarks",
            },
            observed_at=now,
            url=edition.url,
            published_at=edition.published,
        )
        _verified_original(edition, doc)
        created += int(added)
        ids.append(doc.id)
    notice_rows = [notices[k] for k in sorted(notices)]
    pending = [notices[k] for k in sorted(notices.keys() - BY_ACCESSION.keys())]
    return SourceAdapterResult(
        adapter=ADAPTER,
        raw_document_ids=ids,
        fetched_count=len(selected),
        created_count=created,
        duplicate_count=len(ids) - created,
        observed_at=now,
        details={
            "coverage": COVERAGE,
            "from_date": str(start),
            "published_before": cutoff.isoformat(),
            "calls": len(call_ids),
            "editions": len(ids),
            "network_requests": pages + (0 if request.replay else len(selected)),
            "replay": request.replay,
            "sec_notice_count": len(notices) if not request.replay else None,
            "unqualified_notice_count": len(pending) if not request.replay else None,
            "notice_window_sha256": sha256(
                json.dumps(notice_rows, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            if not request.replay
            else None,
            "unqualified_notices": pending[:50],
            "unqualified_notices_truncated": len(pending) > 50,
            "discovery_basis": "SEC 8-K and 8-K/A submission dates and accession IDs. Only qualified call exhibits enter the transcript archive.",
            "automatic_assumptions": 0,
            "retrieved_sha256": retrieved,
            "edition_accessions": [e.accession for e in selected],
        },
    )


def _calls(db, company_id, before=None):
    calls = {}
    for row in _rows(db, company_id):
        edition = BY_ACCESSION.get((row.raw_payload_json or {}).get("accession"))
        if not edition or before is not None and edition.published > before:
            continue
        source = _verified_original(edition, row)
        call = calls.setdefault(
            edition.call_id,
            {"call_id": edition.call_id, "title": edition.title, "call_date": edition.call, "editions": []},
        )
        prior = call["editions"][-1] if call["editions"] else None
        if edition.version != (prior["version"] + 1 if prior else 1):
            raise SourceAdapterError(
                "TRANSCRIPT_EDITION_GAP", "A required earlier edition is unavailable.", 409
            )
        segments = align(edition, passages(edition, source), prior["segments"] if prior else [])
        anchors = {s["anchor"] for s in segments}
        call["editions"].append(
            {
                "document_id": row.id,
                "version": edition.version,
                "accession": edition.accession,
                "source_url": row.url,
                "source_sha256": row.raw_payload_json["source_sha256"],
                "published_at": edition.published,
                "observed_at": row.raw_payload_json["observed_at"],
                "previous_document_id": prior["document_id"] if prior else None,
                "removed_anchors": [s["anchor"] for s in prior["segments"] if s["anchor"] not in anchors]
                if prior
                else [],
                "segments": segments,
            }
        )
    return list(calls.values())


def _compare(calls):
    comparisons = []
    for early, late in zip(calls, calls[1:]):
        a, b = early["editions"][-1], late["editions"][-1]
        for topic in sorted({s["topic"] for s in a["segments"]} & {s["topic"] for s in b["segments"]}):

            def representative(edition):
                items = [s for s in edition["segments"] if s["topic"] == topic]
                return next((s for s in items if s["classification"] == "management_guidance"), items[0])

            x, y = representative(a), representative(b)
            comparisons.append(
                {
                    "topic": topic,
                    "earlier_call_id": early["call_id"],
                    "later_call_id": late["call_id"],
                    "earlier_document_id": a["document_id"],
                    "later_document_id": b["document_id"],
                    "earlier_anchor": x["anchor"],
                    "later_anchor": y["anchor"],
                    "basis": "Same topic in the latest eligible edition of each call. Changes in guidance need analyst review.",
                }
            )
    return comparisons


def _schedule(row):
    return {
        "enabled": bool(row and row.enabled),
        "overlap_days": row.overlap_days if row else 7,
        "next_run_at": row.next_run_at if row else None,
        "last_run_id": row.last_run_id if row else None,
    }


def _review(row):
    return {
        "id": row.id,
        "document_id": row.document_id,
        "anchor": row.anchor,
        "version": row.version,
        "expected_version": row.version - 1,
        "classification": row.classification,
        "note": row.note,
        "reviewed_at": row.reviewed_at,
        "numeric_assumption_allowed": False,
    }


def research(db, company_id, user_id, before=None):
    company = db.get(Company, company_id)
    if not company:
        raise SourceAdapterError("COMPANY_NOT_FOUND", "Company not found.", 404)
    calls = _calls(db, company_id, before) if _supported(company) else []
    doc_ids = [e["document_id"] for c in calls for e in c["editions"]]
    reviews = (
        db.scalars(
            select(TranscriptPassageReview)
            .where(
                TranscriptPassageReview.user_id == user_id,
                TranscriptPassageReview.company_id == company_id,
                TranscriptPassageReview.document_id.in_(doc_ids),
            )
            .order_by(TranscriptPassageReview.id)
        )
        if doc_ids
        else []
    )
    return {
        "available": _supported(company),
        "coverage": COVERAGE if _supported(company) else "No qualified issuer transcript source.",
        "calls": calls,
        "reviews": [_review(r) for r in reviews],
        "comparison": _compare(calls),
        "schedule": _schedule(db.get(TranscriptPollSchedule, (user_id, company_id))),
    }


def review(db, company_id, user_id, request):
    _require(_company(db, company_id))
    segment = next(
        (
            s
            for c in _calls(db, company_id)
            for e in c["editions"]
            if e["document_id"] == request.document_id
            for s in e["segments"]
            if s["anchor"] == request.anchor
        ),
        None,
    )
    if not segment:
        raise SourceAdapterError(
            "TRANSCRIPT_PASSAGE_NOT_FOUND", "The passage does not belong to this issuer and edition.", 404
        )
    if request.classification == "analyst_question" and segment["section"] == "prepared_remarks":
        raise SourceAdapterError(
            "TRANSCRIPT_SPEAKER_MISMATCH",
            "An identified management speaker cannot be reviewed as an analyst question.",
            422,
        )
    prior = db.scalar(
        select(TranscriptPassageReview)
        .where(
            TranscriptPassageReview.user_id == user_id,
            TranscriptPassageReview.document_id == request.document_id,
            TranscriptPassageReview.anchor == request.anchor,
        )
        .order_by(TranscriptPassageReview.version.desc())
        .limit(1)
    )
    version = prior.version if prior else 0
    if (
        prior
        and request.expected_version in (version - 1, version)
        and (prior.classification, prior.note) == (request.classification, request.note)
    ):
        return _review(prior)
    if version != request.expected_version:
        raise SourceAdapterError(
            "TRANSCRIPT_REVIEW_CONFLICT",
            "A newer review exists. Reopen the passage before reviewing it again.",
            409,
        )
    row = TranscriptPassageReview(
        user_id=user_id,
        company_id=company_id,
        document_id=request.document_id,
        anchor=request.anchor,
        version=version + 1,
        classification=request.classification,
        note=request.note,
        reviewed_at=datetime.now(UTC),
    )
    db.add(row)
    db.flush()
    run = start_processing_run(
        db,
        run_type="transcript_passage_review",
        source_type=ADAPTER,
        company_id=company_id,
        metadata={"user_id": user_id, "review_id": row.id, "source_document_id": row.document_id},
        commit=False,
    )
    run.status, run.created_count, run.finished_at = "success", 1, row.reviewed_at
    db.commit()
    return _review(row)


def set_schedule(db, company_id, user_id, request, *, now=None):
    _require(_company(db, company_id))
    row = db.get(TranscriptPollSchedule, (user_id, company_id))
    if not row:
        row = TranscriptPollSchedule(
            user_id=user_id, company_id=company_id, enabled=False, overlap_days=request.overlap_days
        )
        db.add(row)
    if request.enabled and not row.enabled:
        row.next_run_at = now or datetime.now(UTC)
    if not request.enabled:
        row.next_run_at = None
    row.enabled, row.overlap_days = request.enabled, request.overlap_days
    db.commit()
    return _schedule(row)


def poll_next_schedule(db, *, now=None, user_agent=None):
    now = now or datetime.now(UTC)
    row = db.scalar(
        select(TranscriptPollSchedule)
        .where(TranscriptPollSchedule.enabled.is_(True), TranscriptPollSchedule.next_run_at <= now)
        .order_by(TranscriptPollSchedule.next_run_at)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if row is None:
        return False
    owner, company_id, days = row.user_id, row.company_id, row.overlap_days
    # Reserve a retry window before any I/O. A worker killed mid-request leaves a bounded retry.
    reservation = now + timedelta(minutes=15)
    row.next_run_at = reservation
    db.commit()
    request = TranscriptPoll(as_of=now.date(), overlap_days=days, published_before=now)
    try:
        receipt = audited_action(
            db,
            adapter=ADAPTER,
            company_id=company_id,
            user_id=owner,
            action=lambda: poll(db, company_id, request, user_agent=user_agent),
            request_context=request.model_dump(mode="json"),
        )
        run_id = receipt.processing_run_id
    except SourceAdapterError as exc:
        run_id = getattr(exc, "processing_run_id", None)
    row = db.scalar(
        select(TranscriptPollSchedule)
        .where(TranscriptPollSchedule.user_id == owner, TranscriptPollSchedule.company_id == company_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row and row.enabled and row.next_run_at and row.next_run_at.replace(tzinfo=UTC) == reservation:
        row.last_run_id, row.next_run_at = run_id, now + timedelta(days=1)
    db.commit()
    return True
