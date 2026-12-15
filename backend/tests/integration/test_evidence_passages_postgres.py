from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import Company, RawDocument, Source
from app.schemas.evidence_passages import PassageFilters
from app.services.evidence_passages import lexical_scores, read_passage, search_passages
from test_ingestion_postgres import pg_engine


def test_real_postgres_lexical_ranking_scope_and_passage_level_negation(pg_engine):
    with Session(pg_engine) as db:
        company = Company(ticker="FTR", name="Mock Data retrieval issuer")
        source = Source(name="Mock Data retrieval filing", source_type="mock")
        db.add_all([company, source]); db.flush()
        body = "Pipeline volumes increased.\n\nVolumes slowed during the outage."
        doc = RawDocument(company_id=company.id, source_id=source.id, title="Test filing", raw_text=body,
                          document_type="filing", content_hash="mock-edition", published_at=datetime.now(UTC))
        db.add(doc); db.commit()
        filters = PassageFilters(company_id=company.id, source_version="mock-edition")
        for query in ("volume increased", 'volume -outage', '"pipeline volumes"'):
            result = search_passages(db, query, user_id="test-owner", filters=filters, limit=5)
            assert result.ranking_method == "postgres_english_lexical_v1"
            assert [hit.quote for hit in result.results] == ["Pipeline volumes increased."]
            assert result.results[0].rank == lexical_scores(db, query, [result.results[0].quote])[0]
            assert read_passage(db, user_id="test-owner", passage_id=result.results[0].passage_id).quote == result.results[0].quote


def test_postgres_document_prefilter_preserves_visible_words_across_inline_markup(pg_engine):
    with Session(pg_engine) as db:
        source = Source(name="Mock Data actual markup", source_type="mock")
        db.add(source); db.flush()
        doc = RawDocument(source_id=source.id, title="Exhibit", raw_text="<p>Our oper<b>ating</b> profit rose.</p>",
            document_type="filing", content_hash="mock-html-edition")
        db.add(doc); db.commit()
        filters = PassageFilters(record_id=doc.id)
        result = search_passages(db, "operating profit", user_id="test-owner", filters=filters, limit=5)
        assert [hit.quote for hit in result.results] == ["Our operating profit rose."]


def test_unseen_dated_questions_exact_equivalent_and_no_evidence(pg_engine):
    """Mock Data. Independent from both the retained 44 questions and the training labels."""
    from datetime import timedelta
    now=datetime.now(UTC)
    with Session(pg_engine) as db:
        source=Source(name="Mock Data strict dated questions",source_type="mock")
        db.add(source)
        db.flush()
        def add(key,body,publication):
            doc=RawDocument(source_id=source.id,title=key,raw_text=body,document_type="filing",content_hash=key,
                published_at=publication,ingested_at=now,created_at=now)
            db.add(doc)
            db.flush()
            return doc
        first=add("mock-visible","Capital expenditures expanded in Rotterdam.\n\nShare repurchases slowed in June.",now)
        later=add("mock-later","Capital expenditures accelerated in Oslo.",now+timedelta(days=1))
        db.commit()
        cases=[("capital expenditures Rotterdam",0),("capital spending Rotterdam",0),
               ("share buybacks June",1),("forestry concessions",None),("capital spending Oslo",None)]
        filters=PassageFilters(known_at=now)
        for query,expected in cases:
            reports=[search_passages(db,query,user_id="test-owner",filters=filters,limit=3,related=related)
                     for related in [False,True]]
            if expected is None:
                assert all(not r.results for r in reports)
                continue
            hit=reports[1].results[0]
            assert hit.record_id==first.id and hit.quote==first.raw_text.split("\n\n")[expected]
            assert first.raw_text[hit.start_char:hit.end_char]==hit.quote
            if reports[0].results:
                assert reports[0].results[0].passage_id==hit.passage_id
            else:
                assert reports[1].ranking_method=="local_phrase_equivalent_v1"
            assert all(item.record_id!=later.id for r in reports for item in r.results)
