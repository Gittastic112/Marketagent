from datetime import UTC, date, datetime

import pytest

from app.models import FinancialExtractionCandidate, RawDocument, SourceFactRevision
from app.models.dcf import DcfAssumptionSet
from test_dated_financial_inputs import fact, setup


def assumption(field="starting_revenue", **changes):
    return {"target_field": field, "period_end": "2025-12-31", "value": 9000000, "unit": "USD",
            "basis": "Mock Data scenario at full stated amount", "provenance": "Analyst's Mock Data worksheet",
            "evidence_date": "2026-03-03", **changes}


def compare(client, company, inputs, **options):
    return client.post(f"/companies/{company.id}/dated-inputs/scenario",
                       json={"valuation_date": "2026-11-12", "inputs": inputs, **options})


def test_scenario_uses_exact_period_and_does_not_rewrite_reviewed_facts(client, db):
    company, source = setup(db)
    scope = {"accounting_basis": "us-gaap", "consolidation_scope": "consolidated"}
    # Exercise the reviewed Fact branch with isolated Mock Data filings.
    original = fact(db, company, source, 100, datetime(2026, 2, 1, 12, tzinfo=UTC), "original", **scope)
    fact(db, company, source, 999, datetime(2026, 11, 19, 12, tzinfo=UTC), "future", **scope)
    older = fact(db, company, source, 80, datetime(2025, 2, 1, 12, tzinfo=UTC), "older",
                 start="2024-01-01", end="2024-12-31", **scope)
    older.effective_at = date(2024, 12, 31)
    db.commit()
    watch = [RawDocument, FinancialExtractionCandidate, SourceFactRevision, DcfAssumptionSet]
    counts = [db.query(model).count() for model in watch]
    response = compare(client, company, [assumption(), assumption(period_end="2024-12-31", value=0)])
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["valuation_date"] == data["scenario_as_of"] == "2026-11-12"
    current, prior = data["rows"]
    assert current["historical"]["value"] == 100000000
    assert current["historical"]["claim_type"] == "Fact"
    assert current["historical"]["source_href"].endswith(f"candidate_id={original.financial_candidate_id}")
    assert current["historical"]["publication_date"] == "2026-02-01"
    assert current["scenario"]["value"] == 9000000
    assert current["scenario"]["claim_type"] == "User Assumption"
    assert prior["historical"]["value"] == 80000000
    assert prior["scenario"]["value"] == 0
    assert "999" not in response.text
    assert [db.query(model).count() for model in watch] == counts
    db.refresh(original)
    assert original.value == 100


def test_later_evidence_can_only_be_used_in_explicit_retrospective_scenario(client, db):
    company, source = setup(db)
    fact(db, company, source, 700, datetime(2026, 11, 17, 12, tzinfo=UTC), "future-only",
         accounting_basis="us-gaap", consolidation_scope="consolidated")
    db.commit()
    late = assumption(evidence_date="2026-11-17")
    excluded, = compare(client, company, [late]).json()["data"]["rows"]
    retrospective, = compare(client, company, [late], scenario_as_of="2026-11-17").json()["data"]["rows"]
    assert excluded["historical"] == retrospective["historical"]
    assert all(excluded["historical"][key] is None for key in ["value", "unit", "source_href", "publication_date"])
    assert excluded["scenario"]["status"] == "withheld" and excluded["scenario"]["value"] is None
    assert retrospective["scenario"]["status"] == "conditional"
    assert retrospective["scenario"]["uses_later_evidence"]
    assert retrospective["scenario"]["value"] == 9000000


def test_composite_actual_requires_reviewed_scope_and_all_component_publications(client, db):
    from app.services.first_valuation import _accepted_period_inputs

    company, source = setup(db)
    company.ticker, company.cik = "AAPL", "0000320193"
    approved = _accepted_period_inputs()[("AAPL", "preferred_stock", "2025-09-27")]
    original, adoption = approved["source_locator_json"]["components"]
    revision = fact(db, company, source, 0, datetime(2026, 1, 3, 12, tzinfo=UTC), "charter")
    candidate = db.get(FinancialExtractionCandidate, revision.financial_candidate_id)
    primary = db.get(RawDocument, revision.raw_document_id)
    secondary = RawDocument(company_id=company.id, source_id=source.id, document_type="annual_report",
        id=adoption["document_id"], title="Mock Data adoption", url=adoption["document_url"],
        content_hash=adoption["document_content_hash"],
        published_at=datetime(2026, 11, 20, 12, tzinfo=UTC))
    primary.id = candidate.raw_document_id = revision.raw_document_id = original["document_id"]
    primary.url, primary.content_hash = original["document_url"], original["document_content_hash"]
    db.add(secondary)
    db.flush()
    revision.effective_at = date(2025, 9, 27)
    candidate.metric_code = revision.fact_key = "preferred_stock"
    revision.claim_type = "Calculation"
    candidate.unit = revision.unit = approved["unit"]
    candidate.source_locator_json = dict(approved["source_locator_json"])
    db.commit()
    inputs = [assumption("preferred_stock", period_end="2025-09-27")]
    row, = compare(client, company, inputs).json()["data"]["rows"]
    assert row["historical"]["status"] == "withheld"
    secondary.published_at = datetime(2026, 2, 12, 12, tzinfo=UTC)
    db.commit()
    row, = compare(client, company, inputs).json()["data"]["rows"]
    assert row["historical"]["value"] == 0
    assert row["historical"]["publication_date"] == "2026-02-12"
    assert row["historical"]["claim_type"] == "Calculation"
    company.cik = "9999999999"
    db.commit()
    row, = compare(client, company, inputs).json()["data"]["rows"]
    assert row["historical"]["status"] == "withheld"
    company.cik = "0000320193"
    primary.content_hash = "different-hash"
    db.commit()
    row, = compare(client, company, inputs).json()["data"]["rows"]
    assert row["historical"]["status"] == "withheld"


def test_incompatible_units_unsupported_scope_and_mock_sources_stay_visible(client, db):
    company, source = setup(db)
    fact(db, company, source, 100, datetime(2026, 2, 1, tzinfo=UTC), "mock", claim_type="Mock Data",
         accounting_basis="us-gaap", consolidation_scope="consolidated")
    debt = fact(db, company, source, 21, datetime(2026, 3, 1, tzinfo=UTC), "debt")
    db.get(FinancialExtractionCandidate, debt.financial_candidate_id).metric_code = debt.fact_key = "debt"
    db.commit()
    rows = compare(client, company, [assumption(unit="INR"), assumption("diluted_shares", unit="shares", value=0),
        assumption("debt", value=21), assumption("change_in_nwc", value=-20)]).json()["data"]["rows"]
    assert all(row["historical"]["status"] == "withheld" for row in rows)
    assert [row["scenario"]["status"] for row in rows] == ["withheld", "withheld", "conditional", "conditional"]
    assert rows[-1]["scenario"]["value"] == -20
    rows = compare(client, company, [assumption("diluted_shares", unit="shares", value=5)]).json()["data"]["rows"]
    assert rows[0]["scenario"]["unit"] == "shares"
    company.currency = None
    db.commit()
    assert compare(client, company, [assumption()]).json()["data"]["rows"][0]["scenario"]["value"] is None


def test_missing_or_changed_legacy_review_cannot_supply_a_composite(monkeypatch, tmp_path):
    from app.services import first_valuation

    assert len(first_valuation._accepted_period_inputs()) == 12
    monkeypatch.setattr(first_valuation, "__file__", str(tmp_path / "backend/app/services/first_valuation.py"))
    assert first_valuation._accepted_period_inputs() == {}
    directory = tmp_path / "data/reviews"
    directory.mkdir(parents=True)
    (directory / "financial-five-input-review-20261112.json").write_text('{"decision_id":"M05-FIVE-INPUTS-20261112"}')
    assert first_valuation._accepted_period_inputs() == {}


@pytest.mark.parametrize("fields,options", [
    ([], {}), ([assumption(), assumption()], {}), ([assumption(value=True)], {}),
    ([assumption(basis=" ")], {}), ([assumption(evidence_date=None)], {}), ([assumption(evidence_date=0)], {}),
    ([assumption(provenance="")], {}), ([assumption(period_end="2026-11-13")], {}),
    ([assumption()], {"scenario_as_of": "2026-11-11"}), ([assumption(target_field="wacc")], {})])
def test_invalid_scenario_inputs_are_rejected(client, db, fields, options):
    company, _ = setup(db)
    assert compare(client, company, fields, **options).status_code == 422
