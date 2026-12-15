"""Retrieve immutable source text and bind every passage to the exact edition and offsets."""

from datetime import UTC, datetime, time
from hashlib import sha256
from itertools import batched
import json
import re

from fastapi import HTTPException
from sqlalchemy import case, or_, select, text
from sqlalchemy.orm import Session

from app.models.brief_source import BriefSource
from app.models.raw_document import RawDocument
from app.schemas.evidence_passages import PassageFilters, PassageHit, PassageSearchRead
from app.services.evidence_html import visible_html
from app.services.passage_similarity import local_matches, query_terms


PASSAGE_CHARS = 800
BLANK_LINE = re.compile(r"\r?\n[ \t]*(?:\r?\n)+")
PASSAGE_ID = re.compile(r"(document|brief_source)\.([1-9][0-9]{0,9})\.([a-f0-9]{64})\.([a-f0-9]{64})\.(0|[1-9][0-9]{0,11})\.([1-9][0-9]{0,11})")
ORDINARY_WORD_QUERY = re.compile(r"[A-Za-z0-9]+(?:\s+[A-Za-z0-9]+)*")


def _sha(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _source_rows(db: Session, kind: str, user_id: str, filters: PassageFilters, lexical_query: str | None):
    if kind == "brief_source":
        model = BriefSource
        body, version, dated = model.content_text, model.source_sha256, model.as_of_date
        observed = model.created_at
        stmt = select(model.id, model.company_id, model.title, body, version, dated, observed, model.source_url, model.extraction_json)
        stmt = stmt.where(model.user_id == user_id, model.archived_at.is_(None))
        if filters.date_from:
            stmt = stmt.where(dated >= filters.date_from)
        if filters.date_to:
            stmt = stmt.where(dated <= filters.date_to)
        if filters.known_at:
            stmt = stmt.where(or_(dated.is_(None), dated <= _utc(filters.known_at).date()))
        if filters.published_before:
            # A supplier's as-of date is not proof of publication at any time.
            return
    else:
        model = RawDocument
        body, version, dated = model.raw_text, model.content_hash, model.published_at
        observed = case((model.ingested_at >= model.created_at, model.ingested_at), else_=model.created_at)
        # Only private PDF imports currently have verified page spans in their extracted text.
        stmt = select(model.id, model.company_id, model.title, body, version, dated, observed, model.url)
        if filters.date_from:
            stmt = stmt.where(dated >= datetime.combine(filters.date_from, time.min, UTC))
        if filters.date_to:
            stmt = stmt.where(dated <= datetime.combine(filters.date_to, time.max, UTC))
        if filters.known_at:
            stmt = stmt.where(or_(dated.is_(None), dated <= _utc(filters.known_at)))
        if filters.published_before:
            stmt = stmt.where(dated <= _utc(filters.published_before))

    if filters.company_id:
        stmt = stmt.where(model.company_id == filters.company_id)
    if filters.record_id:
        stmt = stmt.where(model.id == filters.record_id)
    if filters.source_version:
        stmt = stmt.where(version == filters.source_version)
    if filters.known_at:
        stmt = stmt.where(observed <= _utc(filters.known_at))
    stmt = stmt.where(body.is_not(None), body != "")
    if lexical_query:
        if db.get_bind().dialect.name == "postgresql":
            # Only simple positive terms are safe to prefilter at document level.
            # A negated word elsewhere in the document cannot exclude a passage.
            if ORDINARY_WORD_QUERY.fullmatch(lexical_query) and kind == "document":
                stmt = stmt.where(text(
                    "(ltrim(substr(raw_documents.raw_text, 1, 32768), E' \\t\\r\\n') LIKE '<%' OR "
                    "to_tsvector('english', coalesce(raw_documents.title, '') || ' ' || coalesce(raw_documents.raw_text, '')) "
                    "@@ websearch_to_tsquery('english', :candidate_query))"
                )).params(candidate_query=lexical_query)
    yield from db.execute(stmt.order_by(model.id).execution_options(yield_per=8))


def _spans(body: str, lo: int, hi: int):
    def chunks(left, right):
        while left < right:
            while left < right and body[left].isspace():
                left += 1
            if left >= right:
                break
            end = min(left + PASSAGE_CHARS, right)
            if end < right:
                # Use the latter half of the window so a single leading space cannot create a tiny chunk.
                breaks = list(re.finditer(r"\s+", body[left + PASSAGE_CHARS // 2:end + 1]))
                if breaks:
                    end = left + PASSAGE_CHARS // 2 + breaks[-1].start()
            while end > left and body[end - 1].isspace():
                end -= 1
            yield left, end
            left = end

    cursor = lo
    for gap in BLANK_LINE.finditer(body, lo, hi):
        yield from chunks(cursor, gap.start())
        cursor = gap.end()
    yield from chunks(cursor, hi)


def _page_ranges(body, digest, metadata):
    spans = metadata.get("page_spans") if isinstance(metadata, dict) and metadata.get("text_sha256") == digest else None
    if isinstance(spans, list) and spans:
        cursor = 0
        output = []
        for span in spans:
            if not isinstance(span, dict):
                break
            page, start, end = (span.get(k) for k in ("page", "start_char", "end_char"))
            if not all(type(n) is int for n in (page, start, end)) or not (page > 0 and cursor <= start < end <= len(body)):
                break
            if start > cursor:
                output.append((cursor, start, None))
            output.append((start, end, page))
            cursor = end
        else:
            if cursor < len(body):
                output.append((cursor, len(body), None))
            return output
    return [(0, len(body), None)]


def iter_passages(db: Session, *, user_id: str, filters: PassageFilters, lexical_query: str | None = None):
    kinds = [filters.source_kind] if filters.source_kind else ["document", "brief_source"]
    for kind in kinds:
        if filters.page and kind != "brief_source":
            continue
        for row in _source_rows(db, kind, user_id, filters, lexical_query):
            record_id, company, title, original, version, dated, observed, url = row[:8]
            html = visible_html(original) if kind == "document" else None
            body = html.body if html is not None else original
            original_digest = _sha(original)
            text_digest = _sha(body) if html is not None else original_digest
            version_digest = _sha(version)
            published = _utc(dated).date() if isinstance(dated, datetime) else dated
            source_href = f"/documents/{record_id}/sections" if kind == "document" else f"/daily-brief/sources/{record_id}"
            for left, right, page in _page_ranges(body, text_digest, row[8] if kind == "brief_source" else None):
                if filters.page and page != filters.page:
                    continue
                for start, end in _spans(body, left, right):
                    pid = f"{kind}.{record_id}.{version_digest}.{text_digest}.{start}.{end}"
                    a, b = html.original_span(start, end) if html is not None else (start, end)
                    yield PassageHit(passage_id=pid, source_kind=kind, record_id=record_id, company_id=company, title=title,
                        source_version=version, source_date=published, observed_at=_utc(observed), source_url=url,
                        published_at=_utc(dated) if isinstance(dated, datetime) else None,
                        scope="shared" if kind == "document" else "private", quote=body[start:end],
                        start_char=start, end_char=end, page=page, text_sha256=text_digest,
                        text_basis="html_visible_text_v1" if html is not None else "stored_text",
                        source_text_sha256=original_digest, original_start_char=a, original_end_char=b,
                        original_span_sha256=_sha(original[a:b]),
                        href=f"/search?passage={pid}", source_href=source_href)


def lexical_scores(db: Session, query: str, texts: list[str]) -> dict[int, float]:
    """Score only matching input indices, using the stored-evidence PostgreSQL scorer."""
    if not texts:
        return {}
    if db.get_bind().dialect.name != "postgresql":
        return {index: 1.0 for index, body in enumerate(texts) if query.lower() in body.lower()}
    rows = db.execute(text("""
        WITH passages AS (
            SELECT ordinality - 1 AS idx, to_tsvector('english', body) AS words
            FROM jsonb_array_elements_text(CAST(:passages AS jsonb)) WITH ORDINALITY AS p(body, ordinality)
        ), query AS (SELECT websearch_to_tsquery('english', :query) AS terms)
        SELECT idx, ts_rank_cd(words, terms) AS score FROM passages, query WHERE words @@ terms
    """), {"query": query, "passages": json.dumps(texts, ensure_ascii=False)})
    return {index: float(score) for index, score in rows}


def search_passages(db: Session, query: str, *, user_id: str, filters: PassageFilters, limit: int, related: bool = False):
    query = query.strip()
    if len(query) < 2:
        raise HTTPException(422, "Enter at least two non-space characters.")
    ranked = []
    for batch in batched(iter_passages(db, user_id=user_id, filters=filters, lexical_query=query), 256):
        scores = lexical_scores(db, query, [item.quote for item in batch])
        for index, rank in scores.items():
            hit = batch[index]
            hit.rank = rank
            ranked.append(hit)
        ranked.sort(key=lambda hit: (-hit.rank, hit.source_kind, hit.record_id, hit.start_char))
        del ranked[limit:]
    if related and not ranked and query_terms(query):
        # Controlled phrase equivalents only. Keep scope, edition and all other qualifiers.
        for phrase, alternative in (("capital spending","capital expenditures"),("share buybacks","share repurchases"),
                                    ("r and d","research and development"),("top line","revenue")):
            translated = re.sub(r"\b"+phrase+r"\b",alternative,query,flags=re.I)
            if translated != query:
                match = search_passages(db,translated,user_id=user_id,filters=filters,limit=limit,related=False)
                if match.results:
                    return PassageSearchRead(ranking_method="local_phrase_equivalent_v1",results=match.results)
    if related and not ranked and (terms := query_terms(query)):
        candidate_query = " OR ".join(re.findall(r"[A-Za-z0-9]+", query))
        passages = iter_passages(db, user_id=user_id, filters=filters, lexical_query=candidate_query)
        return local_matches(passages, terms, limit)
    method = "postgres_english_lexical_v1" if db.get_bind().dialect.name == "postgresql" else "sqlite_literal_substring_v1"
    return PassageSearchRead(ranking_method=method, results=ranked)


def read_passage(db: Session, *, user_id: str, passage_id: str) -> PassageHit:
    parsed = PASSAGE_ID.fullmatch(passage_id)
    if parsed:
        kind, record, _, _, _, _ = parsed.groups()
        if int(record) <= 2147483647:
            selection = PassageFilters(source_kind=kind, record_id=int(record))
            for item in iter_passages(db, user_id=user_id, filters=selection):
                if item.passage_id == passage_id:
                    return item
    raise HTTPException(404, "Passage unavailable for this version or session.")
