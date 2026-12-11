from datetime import UTC, date, datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import pytest

from sqlalchemy import func, select

from app.models import Company, FinancialExtractionCandidate, Source, SourceFactRevision
from app.services.sec_xbrl_extractor import _payload_snapshot

script = Path(__file__).resolve().parents[1] / "scripts/export_financial_review_labels.py"
spec = spec_from_file_location("export_financial_review_labels", script)
module = module_from_spec(spec)
spec.loader.exec_module(module)
export_review_labels = module.export_review_labels


def setup_rows(db):
    company = Company(ticker="AAPL", name="Mock Data Apple", cik="0000320193", currency="USD")
    db.add_all([company, Source(name="Mock Data", source_type="test")])
    db.flush()
    return company


def record(db, company, status, *, amount=100, accession="0000320193-25-000001",
           updated=1, amended=False, extra_observation=False):
    observation = {"start":"2023-10-01", "end":"2024-09-30", "form":"10-K/A" if amended else "10-K",
                   "filed":"2025-01-03" if amended else "2025-01-02", "accn":accession, "val":amount}
    series = [observation, {**observation, "val":amount+1}] if extra_observation else [observation]
    data = {"cik":320193, "facts":{"us-gaap":{"Revenues":{"units":{"USD":series}}}}}
    doc, digest, url = _payload_snapshot(db, company, data)
    locator = {"type":"xbrl_fact", "namespace":"us-gaap", "concept":"Revenues","unit":"USD",
               "start":observation["start"], "end":observation["end"], "form":observation["form"],
               "filed":observation["filed"], "accession":accession, "payload_sha256":digest,
               "source_url":url, "fact_value":amount}
    item = FinancialExtractionCandidate(company_id=company.id, raw_document_id=doc.id, metric_code="revenue",
        reported_label="Private note must never be exported", value=amount, unit="USD", fiscal_year=2024,
        period_type="annual", source_text="private-text-token", source_locator_json=locator,
        extraction_method="sec_xbrl_v3", review_status=status, updated_at=datetime(2025,2,updated,tzinfo=UTC))
    db.add(item)
    db.flush()
    return item


def test_public_decisions_deduplicate_and_preserve_amendment_without_private_data(db):
    company = setup_rows(db)
    first = record(db, company, "promoted")
    db.add(SourceFactRevision(company_id=company.id, raw_document_id=first.raw_document_id,
        financial_candidate_id=first.id, fact_key="revenue", value=100, unit="USD", period_type="annual",
        effective_at=date(2024,9,30), observed_at=datetime(2025,2,1,tzinfo=UTC), revision_number=1,claim_type="Fact"))
    record(db, company, "reviewed", updated=2)
    record(db, company, "rejected", accession="0000320193-25-000002",amended=True)
    record(db, company, "needs_review")
    db.commit()
    report = export_review_labels(db, ["AAPL"])
    assert report == export_review_labels(db, ["AAPL","AAPL"])
    assert not db.new and not db.dirty and not db.deleted
    assert report["counts"]["emitted"] == 2
    assert report["counts"]["unreviewed"] == report["counts"]["duplicate"] == 1
    yes, no = report["labels"]
    assert yes["decision"] == "accepted_as_extracted" and yes["accepted_metric"] == "revenue"
    assert yes["original_value"] == yes["accepted_value"] == 100
    assert no["decision"] == "rejected_proposal" and no["accepted_metric"] is None
    assert no["original_value"] == 100 and no["accepted_value"] is None
    assert yes["issuer_period_group"] == no["issuer_period_group"] and yes["accession"] != no["accession"]
    assert "private-text-token" not in str(report) and "Private note" not in str(report)


def test_override_is_a_labeled_choice_and_inconsistent_sources_are_excluded(db):
    company = setup_rows(db)
    item = record(db, company, "reviewed")
    item.source_locator_json = {**item.source_locator_json,"claim_type":"User Assumption","value_override":{
        "original_recorded":True,"original_value":100,"original_unit":"USD","history":[{
             "before_value":100,"before_unit":"USD","after_value":95,"after_unit":"USD",
             "at":"2025-02-01T00:00:00+00:00","user_id":"PRIVATE-OWNER"}]}}
    item.value = 95
    invalid = record(db, company,"reviewed", accession="0000320193-25-000003")
    invalid.source_locator_json = {**invalid.source_locator_json,"payload_sha256":"f"*64}
    record(db, company,"promoted",accession="0000320193-25-000004")  # No matching promotion revision.
    record(db, company,"reviewed",accession="0000320193-25-000005",extra_observation=True)
    db.commit()
    report = export_review_labels(db, ["AAPL"])
    assert len(report["labels"]) == 1 and report["counts"]["unverified"] == 3
    row, = report["labels"]
    assert (row["original_value"],row["accepted_value"],row["decision"]) == (100,95,"override_recorded")
    assert row["review_value_claim"] == "User Assumption" and row["accepted_metric"] is None
    assert "PRIVATE-OWNER" not in str(report)


def test_unverified_decisions_and_conflicting_repeat_excluded(db):
    company = setup_rows(db)
    record(db,company,"reviewed")
    record(db,company,"rejected")
    legacy = record(db,company,"overridden", accession="0000320193-25-000002")
    legacy.value=27
    nonpublic = record(db,company,"reviewed",accession="0000320193-25-000003")
    nonpublic.extraction_method="manual_upload"
    db.commit()
    report=export_review_labels(db,["AAPL"])
    assert report["labels"] == []
    assert report["counts"]["conflicting"] == 2 and report["counts"]["unverified"] == 1
    assert report["counts"]["outside_native_scope"] == 1


def test_changed_retained_amount_and_issuer_scope(db):
    company = setup_rows(db)
    record(db, company, "reviewed", amount=100)
    record(db, company, "reviewed", amount=101)
    db.commit()
    db.autoflush = True
    pending = Source(name="Private uncommitted source", source_type="manual")
    db.add(pending)
    report = export_review_labels(db, ["AAPL", "NVDA"])
    assert [r["original_value"] for r in report["labels"]] == [100, 101]
    assert len({r["payload_sha256"] for r in report["labels"]}) == 2
    assert report["unmatched_tickers"] == ["NVDA"]
    assert pending in db.new and pending.id is None
    assert db.connection().scalar(select(func.count()).select_from(Source).where(Source.name == pending.name)) == 0
    with pytest.raises(ValueError):
        export_review_labels(db, ["UNSCOPED"])
