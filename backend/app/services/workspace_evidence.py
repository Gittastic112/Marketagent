"""Dated local evidence. Never infer a review, a publication date or permission to redistribute."""
from datetime import UTC, date, datetime
from urllib.parse import urlsplit

from sqlalchemy import func, select

from app.models import BriefSource, DocumentAsset, FinancialExtractionCandidate as Candidate, RawDocument, Source
from app.services.fact_comparison import compare, digest, fact

MAX_FACTS = 500
MAX_DOCUMENTS = 100


def utc(value):
    return (value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)) if value else None


def cutoff(day):
    now = datetime.now(UTC)
    if day > now.date():
        raise ValueError("Choose today or an earlier research date.")
    return min(datetime.combine(day, datetime.max.time(), tzinfo=UTC), now)


def _date(value):
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _public_sec(doc):
    try:
        parts = urlsplit(doc.url or "")
        return (parts.scheme == "https" and parts.hostname in {"www.sec.gov", "data.sec.gov"}
                and doc.source_type in {"sec", "research_adapter"}
                and doc.document_type in {"sec_filing_metadata", "xbrl_facts"})
    except ValueError:
        return False


def _documents(company_id, end):
    return (select(RawDocument.id, RawDocument.title, RawDocument.document_type, RawDocument.url,
                   RawDocument.published_at, RawDocument.ingested_at, RawDocument.content_hash,
                   Source.source_type, Source.active, DocumentAsset.sha256, DocumentAsset.created_at.label("asset_at"))
            .join(Source, Source.id == RawDocument.source_id)
            .outerjoin(DocumentAsset, DocumentAsset.raw_document_id == RawDocument.id)
            .where(RawDocument.company_id == company_id, RawDocument.ingested_at <= end,
                   RawDocument.created_at <= end, (RawDocument.published_at <= end) | RawDocument.published_at.is_(None)))


def _card(doc, end, row=None):
    info = fact(row) if row else {}
    filed = _date(info.get("filed"))
    published = filed or utc(doc.published_at)
    if (filed and filed > end.date()) or (not published and end.date() < datetime.now(UTC).date()):
        return None
    if doc.asset_at and utc(doc.asset_at) > end:
        return None
    observed = max(utc(doc.ingested_at), utc(row.created_at) if row else utc(doc.ingested_at))
    locator = row.source_locator_json if row and isinstance(row.source_locator_json, dict) else {}
    mock = ("mock data" in doc.title.lower() or locator.get("claim_type") == "Mock Data"
            or bool(row and row.extraction_method == "mock"))
    key = f"fact.{row.id}" if row else f"document.{doc.id}"
    page = row.source_page if row else None
    place = "financial-evidence" if page else "sections"
    link = f"/documents/{doc.id}/{place}" + (f"?candidate_id={row.id}" if row else "")
    label = (f"{row.metric_code.replace('_', ' ')} · {row.fiscal_year or 'Period unknown'} · "
             f"{info['value'] or 'Unavailable'} {row.unit or 'unit unknown'}") if row else doc.title
    fields = info.get("fields", {})
    position = [fields.get("namespace"), fields.get("concept"), info.get("accession"),
                fields.get("instant") or fields.get("end"), row.source_section if row else None,
                row.source_cell_reference if row else None, f"Page {page}" if page else None,
                f"Line {row.source_line_number}" if row and row.source_line_number else None]
    return dict(key=key, metric=row.metric_code if row else None, unit=row.unit if row else None,
                period=row.period_type if row else None, title=label, document=doc.title, type=doc.document_type,
                published=published.isoformat() if published else None, observed=observed.isoformat(),
                claim="Mock Data" if mock else "Source Summary",
                certainty=row.confidence_label if row else "Unverified", review=row.review_status if row else "Unreviewed",
                page=page, locator=" · ".join(str(s)[:160] for s in position if s) or f"Document #{doc.id}",
                href=link, available=bool(doc.active), missing=info.get("missing", []),
                # Exports include metadata and reported figures only, never a quoted passage or uploaded file.
                exportable=bool(row and doc.active and _public_sec(doc) and not doc.sha256),
                fingerprint=digest(doc.content_hash, doc.sha256, doc.title, doc.document_type, doc.source_type,
                                   doc.url, utc(doc.published_at), observed, info, locator, position, mock,
                                   row.source_text if row else None, row.confidence_label if row else None,
                                   row.review_status if row else None, page, doc.active))


def _private(row):
    return dict(key=f"private.{row.id}", title=row.title, document=row.title, type="Private "+row.source_kind,
                published=row.as_of_date.isoformat() if row.as_of_date else None, observed=utc(row.created_at).isoformat(),
                claim="Mock Data" if "mock data" in row.title.lower() else "Source Summary",
                certainty="Unverified", review="Private upload", page=None, locator=f"Private source #{row.id}",
                href=None, available=True, missing=[], exportable=False,
                fingerprint=digest(row.source_sha256, row.lifecycle_version, row.title, row.as_of_date, row.source_kind))


def _private_query(user, company_id, end):
    query = select(BriefSource).where(BriefSource.user_id == user, BriefSource.company_id == company_id,
        BriefSource.archived_at.is_(None), BriefSource.created_at <= end,
        (BriefSource.as_of_date <= end.date()) | BriefSource.as_of_date.is_(None))
    if end.date() < datetime.now(UTC).date():
        query = query.where(BriefSource.as_of_date.is_not(None))
    return query


def _facts(company_id, end):
    return (_documents(company_id, end).add_columns(Candidate)
            .join(Candidate, Candidate.raw_document_id == RawDocument.id)
            .where(Candidate.company_id == company_id, Candidate.created_at <= end, Candidate.updated_at <= end))


def evidence_list(db, user, company_id, end):
    facts = db.execute(_facts(company_id, end).order_by(
        RawDocument.ingested_at.desc(), Candidate.id.desc()).limit(MAX_FACTS + 1)).all()
    documents = db.execute(_documents(company_id, end).order_by(
        RawDocument.ingested_at.desc(), RawDocument.id.desc()).limit(MAX_DOCUMENTS + 1)).all()
    uploads = db.scalars(_private_query(user, company_id, end).order_by(
        BriefSource.id.desc()).limit(MAX_DOCUMENTS + 1)).all()
    items, previous = [], {}
    for doc in reversed(facts[:MAX_FACTS]):
        row = doc[-1]
        card = _card(doc, end, row)
        if not card:
            continue
        group = (row.metric_code, row.fiscal_year, row.period_type, row.unit)
        current = fact(row)
        if row.fiscal_year and group in previous:
            prior, old = previous[group]
            if old["value"] != current["value"]:
                comparison = compare(old, current)
                aligned = old["key"] and old["key"] == current["key"]
                card["change"] = dict(prior=prior["key"], title=prior["title"],
                    status=comparison["status"] if aligned else "Check comparability")
        previous[group] = (card, current)
        items.append(card)
    items.extend(card for doc in documents[:MAX_DOCUMENTS] if (card := _card(doc, end)))
    items.extend(_private(row) for row in uploads[:MAX_DOCUMENTS])
    items.sort(key=lambda item: (bool(item.get("change")), item["observed"], item["key"]), reverse=True)
    return items, len(facts) > MAX_FACTS or max(len(documents), len(uploads)) > MAX_DOCUMENTS


def source_detail(db, user, company_id, day, key, *, lock=False):
    end = cutoff(day)
    kind, number = key.split(".")
    number = int(number)
    if number > 2147483647:
        raise LookupError
    if kind == "private":
        query = _private_query(user, company_id, end).where(BriefSource.id == number)
        row = db.scalar(query.with_for_update() if lock else query)
        if row:
            return dict(_private(row), excerpt=row.content_text[:1200])
    else:
        query = (_facts(company_id, end).where(Candidate.id == number) if kind == "fact" else
                 _documents(company_id, end).where(RawDocument.id == number))
        if lock:
            query = query.with_for_update(of=[RawDocument, Source] + ([Candidate] if kind == "fact" else []))
        doc = db.execute(query).first()
        if doc:
            row = doc[-1] if kind == "fact" else None
            card = _card(doc, end, row)
            if card:
                text = row.source_text if row else db.scalar(select(func.substr(RawDocument.raw_text, 1, 1200))
                                                            .where(RawDocument.id == number))
                return dict(card, excerpt=(text or "")[:1200] if card["available"] else "")
    raise LookupError
