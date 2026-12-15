"""Independent period and disclosure axes on retained Mock Data filing inputs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (Company, FinancialExtractionCandidate, FinancialMetric, FinancialPeriodRevision,
                        FinancialStatementPeriod, SourceFactRevision, User)
from app.schemas.source_adapters import SecFactsAdapterRequest
from app.services.financial_extraction import override_candidate_value, promote_reviewed_candidates, update_candidate_review_status
from app.services.reviewed_financial_periods import period_history
from app.services.source_adapters import workflows
from app.services.source_preservation import has_document_dependents
from fixtures.sec_period_sources import make_filing_sources
from test_ingestion_postgres import pg_engine


@pytest.fixture
def issuer(pg_engine):
    with Session(pg_engine) as db:
        company = Company(ticker="PERIOD", name="Mock Data period issuer", market="US", currency="USD", cik="0000000999")
        db.add(company)
        db.flush()
        annual = FinancialStatementPeriod(company_id=company.id, period_type="annual", year=2024,
                                         report_date=date(2024, 12, 31), currency="USD")
        db.add(annual)
        db.flush()
        db.add(FinancialMetric(period_id=annual.id, metric_name="net_income", value=999, unit="USD"))
        db.commit()
        return company.id


def extract(db, monkeypatch, issuer, kind, sources):
    metadata, xhtml, facts = sources
    monkeypatch.setattr(workflows, "fetch_period_filing", lambda *a, **k: metadata)
    monkeypatch.setattr(workflows, "fetch_sec_filing_text", lambda *a, **k: xhtml)
    monkeypatch.setattr(workflows, "fetch_company_facts", lambda *a, **k: facts)
    starts = {"quarterly": "2024-04-01", "ytd": "2024-01-01", "transition": "2024-01-01", "instant": None}
    request = SecFactsAdapterRequest(as_of=date(2024, 10, 1), filing_period={
        "accession": metadata["accession"], "period_type": kind, "start": starts[kind], "end": metadata["report_end"],
    })
    result = workflows.extract_sec_facts(db, issuer, request, user_agent="Mock Data tests@example.invalid")
    db.commit()
    assert len(result.candidate_ids) == 1
    candidate = db.get(FinancialExtractionCandidate, result.candidate_ids[0])
    candidate.source_locator_json = {**candidate.source_locator_json, "claim_type": "Mock Data"}
    db.commit()
    return candidate


def test_distinct_periods_and_amendments_survive_concurrent_promotion(pg_engine, monkeypatch, issuer):
    original = make_filing_sources()
    with Session(pg_engine) as db:
        for period in ("quarterly", "ytd", "instant"):
            candidate = extract(db, monkeypatch, issuer, period, original)
            update_candidate_review_status(db, candidate.id, "reviewed", candidate.updated_at)
    gate = Barrier(2)

    def promote():
        with Session(pg_engine) as db:
            gate.wait(timeout=10)
            return promote_reviewed_candidates(db, issuer, user_id="mock-a")

    with ThreadPoolExecutor(max_workers=2) as pool:
        checks = [pool.submit(promote) for _ in range(2)]
        assert sorted(job.result(timeout=30) for job in checks) == [0, 3]
    with Session(pg_engine) as db:
        first = period_history(db, issuer, "mock-b").items
        rows = {row.period_type: row for row in first}
        assert {kind: row.value for kind, row in rows.items()} == {"quarterly": 125, "ytd": 250, "instant": 50}
        assert rows["quarterly"].duration_days == 91 and rows["ytd"].duration_days == 182
        assert rows["instant"].start is None and rows["instant"].duration_days is None
        assert {row.revision_number for row in first} == {1}
        assert all(row.claim_type == "Mock Data" and row.end == date(2024, 6, 30) for row in first)
        assert all(has_document_dependents(db, doc) for doc in (first[0].raw_document_id,
                   first[0].filing_document_id, first[0].companyfacts_document_id))
        original_time = max(row.recorded_at for row in first)
        amended = make_filing_sources(accession="0000000999-24-000002", form="10-Q/A", filed="2024-09-03", value=137)
        update_candidate_review_status(db, extract(db, monkeypatch, issuer, "quarterly", amended).id, "reviewed")
        assert promote_reviewed_candidates(db, issuer, user_id="mock-a") == 1
        transition = make_filing_sources(accession="0000000999-24-000003", form="10-KT", filed="2024-09-15",
                                         fiscal_period="FY", value=145)
        update_candidate_review_status(db, extract(db, monkeypatch, issuer, "transition", transition).id, "reviewed")
        assert promote_reviewed_candidates(db, issuer, user_id="mock-a") == 1
        ordered = period_history(db, issuer, "mock-b").items
        assert ordered[0].period_type == "transition" and ordered[0].fiscal_quarter is None
        assert [(r.form, r.value, r.revision_number) for r in ordered if r.period_type == "quarterly"] == [
            ("10-Q/A", 137, 2), ("10-Q", 125, 1)]
        assert [row.id for row in period_history(db, issuer, "mock-b", public_on=date(2024, 9, 2)).items] == [r.id for r in first]
        assert [row.id for row in period_history(db, issuer, "mock-b", recorded_as_of=original_time).items] == [r.id for r in first]
        assert period_history(db, issuer, "mock-b", recorded_as_of=original_time - timedelta(days=1)).items == []
        page = period_history(db, issuer, "mock-b", limit=2)
        rest = period_history(db, issuer, "mock-b", before_id=page.next_before_id)
        assert [r.id for r in page.items + rest.items] == [r.id for r in ordered] and rest.next_before_id is None
        assert db.scalars(select(FinancialMetric.value)).all() == [999]
        assert db.scalar(select(func.count()).select_from(SourceFactRevision)) == 0


def test_private_override_and_mismatched_source_are_never_public_facts(pg_engine, monkeypatch, issuer):
    with Session(pg_engine) as db:
        db.add(User(id="mock-a", email="mock-a@example.invalid"))
        db.flush()
        item = extract(db, monkeypatch, issuer, "quarterly", make_filing_sources())
        override_candidate_value(db, item.id, 101, "USD", item.updated_at, user_id="mock-a")
        with pytest.raises(HTTPException) as wrong_owner:
            promote_reviewed_candidates(db, issuer, user_id="mock-b")
        assert wrong_owner.value.status_code == 403
        db.rollback()
        assert promote_reviewed_candidates(db, issuer, user_id="mock-a") == 1
        assert period_history(db, issuer, "mock-b").items == []
        own = period_history(db, issuer, "mock-a").items[0]
        assert own.value == 101 and own.claim_type == "User Assumption"
        item = extract(db, monkeypatch, issuer, "ytd", make_filing_sources())
        item.source_locator_json = {**item.source_locator_json, "filing_document_id": own.raw_document_id}
        db.commit()
        update_candidate_review_status(db, item.id, "reviewed")
        with pytest.raises(HTTPException) as changed:
            promote_reviewed_candidates(db, issuer, user_id="mock-a")
        assert changed.value.status_code == 422
        assert db.scalar(select(func.count()).select_from(FinancialPeriodRevision)) == 1


def test_changed_value_in_same_accession_cannot_overwrite_promoted_history(pg_engine, monkeypatch, issuer):
    with Session(pg_engine) as db:
        for value in (125, 144):
            candidate = extract(db, monkeypatch, issuer, "quarterly", make_filing_sources(value=value))
            update_candidate_review_status(db, candidate.id, "reviewed")
            if value == 125:
                assert promote_reviewed_candidates(db, issuer, user_id="mock-a") == 1
            else:
                with pytest.raises(HTTPException) as conflict:
                    promote_reviewed_candidates(db, issuer, user_id="mock-a")
                assert conflict.value.status_code == 409
        assert [r.value for r in period_history(db, issuer, "mock-a").items] == [125]
