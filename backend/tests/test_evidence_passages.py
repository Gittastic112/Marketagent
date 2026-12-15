from datetime import UTC, date, datetime
from hashlib import sha256

from app.api.dependencies import get_current_user
from app.main import app
from app.models import Company, RawDocument, Source, User
from app.models.brief_source import BriefSource
from conftest import TEST_USER_ID


PATH = "/search/evidence/passages"
DAY = datetime(2024, 5, 8, 16, tzinfo=UTC)


def corpus(db):
    def digest(s):
        return sha256(s.encode()).hexdigest()
    one = Company(ticker="MA11A", name="Mock Data A")
    two = Company(ticker="MA11B", name="Mock Data B")
    provider = Source(name="Mock Data passages", source_type="mock")
    db.add_all([one, two, provider, User(id="other", email="other@example.invalid")])
    db.flush()
    body = "😀 USD and INR are different currencies.\n\nOperating margin contracted by two points.\n\nA second operating margin reference."
    originals = []
    for company, edition, observed, day in [
        (one, "a-first", DAY, DAY), (one, "a-revision", DAY.replace(day=12), DAY.replace(day=10)),
        (two, "b-original", DAY, DAY), (one, "undated", DAY, None),
    ]:
        row = RawDocument(company_id=company.id, source_id=provider.id, document_type="filing",
            title="Mock Data filing", raw_text=body, content_hash=edition,
            published_at=day, ingested_at=observed, created_at=observed)
        db.add(row)
        originals.append(row)
    private = []
    first, last = "A private operating margin comparison.", "The operating margin follow-up used reported values."
    pdf_body = first + "\n\n" + last
    for owner in [TEST_USER_ID, "other"]:
        row = BriefSource(user_id=owner, company_id=one.id, title="Mock Data private PDF", source_kind="pdf",
            as_of_date=date(2024, 5, 8), identity_hash=digest(owner), source_sha256=digest("PDF object"),
            content_text=pdf_body, extraction_json={"text_sha256": digest(pdf_body), "page_count": 7,
                "selected_pages": [2, 7], "page_spans": [{"page": 2, "start_char": 0, "end_char": len(first)},
                    {"page": 7, "start_char": len(first) + 2, "end_char": len(pdf_body)}]}, created_at=DAY)
        db.add(row)
        private.append(row)
    db.commit()
    return one.id, originals, private, body


def search(client, **params):
    result = client.get(PATH, params={"q": "operating margin", **params})
    assert result.status_code == 200, result.text
    data = result.json()["data"]
    assert data["ranking_method"] == "sqlite_literal_substring_v1"
    return data["results"]


def test_exact_quotes_offsets_and_edition_filters_before_ranking(db, client):
    company, rows, _, body = corpus(db)
    all_hits = search(client, company_id=company, source_kind="document", date_from="2024-05-08", date_to="2024-05-08")
    assert len(all_hits) == 2 and {h["record_id"] for h in all_hits} == {rows[0].id}
    all_hits = search(client, known_at="2024-05-09T23:59:59Z", company_id=company, source_kind="document")
    assert {h["source_version"] for h in all_hits} == {"a-first", "undated"}
    assert search(client, source_version="a-revision", known_at="2024-05-11T00:00:00Z") == []
    assert len(search(client, source_version="a-revision", known_at="2024-05-12T17:00:00Z")) == 2
    assert search(client, source_version="a-first", company_id=rows[2].company_id) == []
    for hit in search(client, source_version="a-first"):
        assert body[hit["start_char"]:hit["end_char"]] == hit["quote"]
        assert hit["text_sha256"] == sha256(body.encode()).hexdigest()
        result = client.get(PATH + "/" + hit["passage_id"]).json()["data"]
        assert result == {**hit, "rank": None}
        assert result["source_href"].endswith(f"/{rows[0].id}/sections")
        prefix, end = hit["passage_id"].rsplit(".", 1)
        assert client.get(PATH + "/" + prefix + "." + str(int(end) - 1)).status_code == 404
    assert client.get(PATH, params={"q": "margin", "known_at": "2024-06-01"}).status_code == 422
    assert client.get(PATH, params={"q": "margin", "date_from": "2024-06-01", "date_to": "2024-05-01"}).status_code == 422


def test_owner_scope_applies_to_rank_and_direct_reopen_archived_sources(db, client):
    _, _, private, _ = corpus(db)
    hits = search(client, source_kind="brief_source", page=7)
    assert len(hits) == 1 and hits[0]["record_id"] == private[0].id and hits[0]["page"] == 7
    assert hits[0]["quote"].startswith("The operating margin") and hits[0]["scope"] == "private"
    link = PATH + "/" + hits[0]["passage_id"]
    assert search(client, source_kind="brief_source", record_id=private[1].id) == []
    app.dependency_overrides[get_current_user] = lambda: {"id": "other"}
    assert client.get(link).status_code == 404
    hit = search(client, source_kind="brief_source", page=7)[0]
    assert hit["record_id"] == private[1].id
    private[1].archived_at = DAY
    db.commit()
    assert search(client, source_kind="brief_source") == []
    assert client.get(PATH + "/" + hit["passage_id"]).status_code == 404
    app.dependency_overrides.pop(get_current_user)
    assert client.get(link).status_code == 401
    assert client.get(PATH, params={"q": "margin"}).status_code == 401


def test_long_blocks_are_bounded_and_mismatched_page_evidence_is_withheld(db, client):
    _, rows, private, _ = corpus(db)
    rows[0].raw_text = "working capital " * 150 + "preserved conclusion."
    private[0].extraction_json = {**private[0].extraction_json, "text_sha256": "0" * 64}
    db.commit()
    hits = search(client, q="working capital", source_version=rows[0].content_hash)
    assert len(hits) >= 3 and all(len(hit["quote"]) <= 800 for hit in hits)
    assert all(rows[0].raw_text[h["start_char"]:h["end_char"]] == h["quote"] for h in hits)
    assert search(client, page=7, source_kind="brief_source") == []
    assert search(client, source_kind="brief_source")[0]["page"] is None
    assert search(client, q="%%") == []


def test_markup_entities_hidden_xbrl_and_source_offsets(db, client):
    _, rows, _, _ = corpus(db)
    raw = ("<DOCUMENT>\n<FILENAME>markup-only\n<TEXT><HTML>\n<head><title>chromeword</title></head><body>"
           "<!--phantomword--><ix:hidden>unreported</ix:hidden><style>.technicolor {}</style>"
           "<div style='display: none'> invisible </div>\n"
           "<p style='font-size:10pt'>Caf&#233; <b>oper</b>ating&#32;margin &amp; cash.</p>"
           "</body></html></TEXT></DOCUMENT>")
    rows[0].raw_text = raw
    rows[0].url = "https://example.invalid/filing.htm"
    db.commit()
    for term in ("font-size", "chromeword", "technicolor", "invisible", "unreported", "phantomword", "markup-only"):
        assert search(client, q=term, source_version="a-first") == []
    hit = search(client, q="operating", source_version="a-first")[0]
    assert hit["quote"] == "Café operating margin & cash."
    assert hit["text_basis"] == "html_visible_text_v1" and hit["source_url"] == rows[0].url
    assert hit["source_text_sha256"] == sha256(raw.encode()).hexdigest()
    original = raw[hit["original_start_char"]:hit["original_end_char"]]
    assert original == "Caf&#233; <b>oper</b>ating&#32;margin &amp; cash."
    assert hit["original_span_sha256"] == sha256(original.encode()).hexdigest()
    assert hit["quote"] == client.get(PATH + "/" + hit["passage_id"]).json()["data"]["quote"]
    assert not search(client, source_version="a-first", published_before="2024-05-08T15:59:59Z")
    assert len(search(client, source_version="a-first", published_before="2024-05-08T16:00:00Z")) == 1
    assert not search(client, source_kind="brief_source", published_before="2026-12-07T12:00:00Z")


def test_related_search_is_explicit_and_never_relaxes_private_scope_or_negations(db, client):
    company, _, private, _ = corpus(db)
    query = "why did operating margin contract?"
    options = {"company_id": company, "source_kind": "document", "source_version": "a-first"}
    assert search(client, q=query, **options) == []
    response = client.get(PATH, params={"q": query, **options, "related": True}).json()["data"]
    assert response["ranking_method"] == "local_tfidf_fallback_v1"
    assert response["results"][0]["quote"] == "Operating margin contracted by two points."
    for guarded in ('"why did operating margin contract?"', "operating margin -contracted",
                    "operating margin 2029", "not operating margin", "operating margin OR assets"):
        assert client.get(PATH, params={"q": guarded, **options, "related": True}).json()["data"]["results"] == []
    # Exact matches retain their original ranking, even if fallback is enabled.
    assert search(client, related=True, **options) == search(client, **options)
    for args in ({"record_id": private[1].id}, {"known_at": "2024-05-06T00:00:00Z"},
                 {"source_version": "elsewhere"}, {"published_before": "2025-01-01T00:00:00Z"}):
        data = client.get(PATH, params={"q": "why private margin comparison?", "related": True,
                                      "source_kind": "brief_source", **args}).json()["data"]
        assert data["results"] == []


def test_related_search_abstains_when_scope_exceeds_limit(db, client, monkeypatch):
    corpus(db)
    from app.services import passage_similarity
    monkeypatch.setattr(passage_similarity, "MAX_PASSAGES", 1)
    result = client.get(PATH, params={"q": "why did operating margin contract?", "related": True}).json()["data"]
    assert result["results"] == [] and result["ranking_method"] == "related_scope_too_large"


def test_related_search_requires_subject_and_numbers_and_honors_page(db, client):
    _, _, private, _ = corpus(db)
    params = {"source_kind": "brief_source", "related": True, "record_id": private[0].id}
    for query in ("absent operating margin comparison", "private operating margin 2034", "private operating margin 98"):
        assert client.get(PATH, params={**params, "q": query}).json()["data"]["results"] == []
    query = {"q": "why private operating margin changed?", **params}
    result = client.get(PATH, params=query).json()["data"]["results"]
    assert len(result) == 1
    assert result[0]["scope"] == "private"
    assert client.get(PATH, params={**query, "page": 99}).json()["data"]["results"] == []


def test_experimental_semantic_support_never_ignores_numbers_or_missing_topics():
    from app.services.passage_similarity import has_query_support
    assert has_query_support("quarterly aircraft deliveries 2024", "Quarterly aircraft deliveries in 2024")
    assert not has_query_support("quarterly aircraft deliveries 2025", "Quarterly aircraft deliveries in 2024")
    assert not has_query_support("aircraft maintenance costs for 2024", "Equipment maintenance costs in 2024")
    assert not has_query_support("aircraft or maintenance costs", "Aircraft maintenance costs fell")
    assert not has_query_support("quarterly aircraft deliveries", "Quarterly sales increased")
