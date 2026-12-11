from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.models import Company, FinancialExtractionCandidate, RawDocument
from app.services.sec_xbrl_extractor import extract_xbrl_candidates
from test_sec_xbrl_extractor import mock_http_get


spec = spec_from_file_location("companyfacts_replay", Path(__file__).resolve().parents[1] /
                               "scripts/replay_financial_companyfacts.py")
command = module_from_spec(spec)
spec.loader.exec_module(command)


def test_replay_uses_scratch_and_rejects_changed_payload(db, monkeypatch):
    company = Company(name="Mock Data company", ticker="MOCK", market="US", currency="USD", cik="320193")
    db.add(company)
    db.commit()
    extract_xbrl_candidates(db, company.id, http_get=mock_http_get)
    candidates = db.scalars(select(FinancialExtractionCandidate).order_by(FinancialExtractionCandidate.id)).all()
    candidates[0].review_status = "rejected"
    db.commit()
    monkeypatch.setattr("app.services.sec_xbrl_extractor._download_company_facts",
                        lambda *a, **k: pytest.fail("Stored-evidence replay attempted external access"))
    result = command.replay(db, company.ticker)
    assert result["first_created"] == len(candidates) == result["repeat_duplicates"]
    assert result["repeat_created"] == 0
    assert db.scalars(select(FinancialExtractionCandidate.id).order_by(FinancialExtractionCandidate.id)).all() == [
        row.id for row in candidates]
    db.refresh(candidates[0])
    assert candidates[0].review_status == "rejected"
    doc = db.scalars(select(RawDocument)).one()
    metadata = doc.raw_payload_json
    doc.raw_payload_json = {**metadata, "companyfacts": {**metadata["companyfacts"], "entityName": "Changed after storage"}}
    db.commit()
    with pytest.raises(command.ReplayError, match="digest"):
        command.replay(db, company.ticker)


def test_as_of_replay_selects_only_originals_available_by_the_new_york_close_of_day(db):
    company = Company(name="Mock Data company", ticker="MOCK", market="US", currency="USD", cik="320193")
    db.add(company)
    db.commit()
    extract_xbrl_candidates(db, company.id, http_get=mock_http_get)
    original = db.scalars(select(RawDocument)).one()
    # 23:59:59 Friday New York is already Saturday UTC.
    friday = datetime(2024, 12, 7, 4, 59, 59, tzinfo=UTC)
    saturday = datetime(2024, 12, 7, 5, 0, tzinfo=UTC)
    original.created_at = original.ingested_at = friday
    original.raw_payload_json = {**original.raw_payload_json, "retrieved_at": friday.isoformat()}
    for i, (created, ingested, retrieved) in enumerate([
        (saturday, friday, friday.isoformat()), (friday, saturday, friday.isoformat()),
        (friday, friday, "2024-12-07T00:00:00-05:00"), (friday, friday, None),
        (friday, friday, "2024-12-06T12:00:00"), (friday, friday, "invalid"),
        (friday, friday, "2024-12-06T08:00:00-05:00"),
    ]):
        db.add(RawDocument(company_id=company.id, source_id=original.source_id, document_type=original.document_type,
                           title="Mock Data", url=original.url, content_hash=f"mock-{i}",
                           created_at=created, ingested_at=ingested,
                           raw_payload_json={**original.raw_payload_json, "retrieved_at": retrieved}))
    db.commit()
    result = command.replay(db, company.ticker, as_of=date(2024, 12, 6))
    assert result["retained_document_id"] == original.id
    assert result["repeat_created"] == 0
    with pytest.raises(command.ReplayError, match="No retained"):
        command.replay(db, company.ticker, as_of=date(2024, 12, 5))
    original.created_at = original.ingested_at = datetime(2022, 10, 31, tzinfo=UTC)
    original.raw_payload_json = {**original.raw_payload_json, "retrieved_at": original.created_at.isoformat()}
    db.commit()
    with pytest.raises(command.ReplayError, match="filing or period"):
        command.replay(db, company.ticker, as_of=date(2022, 10, 31))
