import hashlib
import json
from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session
from app.models import Company, FinancialExtractionCandidate, ProcessingRun, RawDocument, Source
from app.services.sec_xbrl_extractor import extract_xbrl_candidates, select_annual_facts
from app.services.valuation_source_refresh import _source_step

def mock_http_get(*args, **kwargs):
    class MockResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "cik": 320193,
                "entityName": "Apple Inc.",
                "facts": {
                    "us-gaap": {
                        "Revenues": {
                            "label": "Revenues",
                            "units": {
                                "EUR": [
                                    {"end": "2023-09-30", "val": 999, "fy": 2023, "form": "10-K", "frame": "CY2023"}
                                ],
                                "USD": [
                                    {
                                        "start": "2021-09-26", "end": "2022-09-24",
                                        "val": 394328000000, "fy": 2022, "fp": "FY", "form": "10-K",
                                        "filed": "2022-10-28", "accn": "0000320193-22-000108", "frame": None,
                                    },
                                    {
                                        "start": "2021-09-26", "end": "2022-09-24",
                                        "val": 394328000000, "fy": 2023, "fp": "FY", "form": "10-K",
                                        "filed": "2023-11-03", "accn": "0000320193-23-000106", "frame": "CY2022",
                                    },
                                    {
                                        "start": "2022-09-25", "end": "2023-09-30",
                                        "val": 383285000000, "fy": 2023, "fp": "FY", "form": "10-K",
                                        "filed": "2023-11-03", "accn": "0000320193-23-000106", "frame": "CY2023",
                                    },
                                ]
                            }
                        },
                        "NetIncomeLoss": {
                            "label": "Net Income (Loss)",
                            "units": {
                                "USD": [
                                    {
                                        "start": "2022-09-25", "end": "2023-09-30",
                                        "val": 96995000000, "fy": 2023, "fp": "FY", "form": "10-K",
                                        "filed": "2023-11-03", "accn": "0000320193-23-000106", "frame": "CY2023",
                                    }
                                ]
                            }
                        }
                    }
                }
            }

    return MockResponse()


def test_duplicate_observations_pin_the_fetched_snapshot_even_without_new_candidates(db_session):
    company = Company(name="Mock Data issuer", ticker="AAPL", cik="320193", market="US")
    db_session.add(company)
    db_session.commit()
    first = extract_xbrl_candidates(db_session, company.id, http_get=mock_http_get)
    assert first["created_count"] > 0

    def revised_metadata(*args, **kwargs):
        response = mock_http_get()
        payload = {**response.json(), "entityName": "Mock Data revised issuer description"}
        response.json = lambda: payload
        return response

    second = extract_xbrl_candidates(db_session, company.id, http_get=revised_metadata)
    assert second["created_count"] == 0
    assert second["skipped_existing_count"] == second["fetched_count"] == first["fetched_count"]
    assert second["raw_document_id"] != first["raw_document_id"]
    stored = db_session.get(RawDocument, second["raw_document_id"])
    payload = revised_metadata().json()
    digest = hashlib.sha256(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    assert second["payload_sha256"] == stored.raw_payload_json["payload_sha256"] == digest
    assert second["source_url"] == stored.url
    assert stored.raw_payload_json["companyfacts"] == payload
    assert not db_session.query(FinancialExtractionCandidate).filter_by(raw_document_id=stored.id).count()
    parent = ProcessingRun(run_type="valuation_source_refresh", source_type="public_sources", status="running",
                           started_at=datetime.now(UTC), metadata_json={"user_id": "fixture-owner"})
    db_session.add(parent)
    db_session.flush()
    step = _source_step(db_session, parent, "SEC annual facts",
        lambda: extract_xbrl_candidates(db_session, company.id, http_get=revised_metadata),
        run_type="sec_xbrl_extraction", company_id=company.id, metadata={"provider": "SEC companyfacts"})
    receipt = db_session.get(ProcessingRun, step["run_id"]).metadata_json
    for key in ("companyfacts_receipt_version", "raw_document_id", "payload_sha256", "source_url"):
        assert receipt[key] == second[key]


def test_extract_xbrl_candidates(db_session: Session):
    # Setup company
    company = Company(
        name="Apple Inc.",
        ticker="AAPL",
        cik="320193",
        market="US"
    )
    db_session.add(company)
    db_session.commit()

    # Run extractor
    result = extract_xbrl_candidates(
        db=db_session,
        company_id=company.id,
        http_get=mock_http_get,
        user_agent="Tester test@example.com"
    )

    # AAPL 2023 Rev, 2022 Rev, 2023 NetIncome -> 3 candidates
    assert result["created_count"] == 3
    assert result["selected_fiscal_years"] == [2022, 2023]
    # Gaps must be reported for each year, not hidden by aggregate coverage.
    assert len(result["warnings"]) == 1
    assert result["missing_core_metrics_by_year"] == {
        "2022": ["cash", "debt", "diluted_shares", "ebit", "net_income"],
        "2023": ["cash", "debt", "diluted_shares", "ebit"],
    }
    assert "Missing critical metrics by fiscal year" in result["warnings"][0]

    candidates = db_session.query(FinancialExtractionCandidate).filter_by(company_id=company.id).all()
    assert len(candidates) == 3

    rev_2023 = next((c for c in candidates if c.metric_code == "revenue" and c.fiscal_year == 2023), None)
    assert rev_2023 is not None
    assert rev_2023.value == 383285000000
    assert rev_2023.extraction_method == "sec_xbrl_v3"
    assert rev_2023.source_row_label == "Revenues"
    assert rev_2023.source_column_label == "FY2023"
    assert rev_2023.source_locator_json["type"] == "xbrl_fact"
    assert rev_2023.source_locator_json["concept"] == "Revenues"
    assert rev_2023.source_locator_json["fiscal_year"] == 2023
    assert rev_2023.source_locator_json["end"] == "2023-09-30"
    assert rev_2023.source_locator_json["accession"] == "0000320193-23-000106"
    assert rev_2023.source_locator_json["payload_sha256"]
    assert rev_2023.source_locator_json["source_url"].endswith("CIK0000320193.json")

    fallback_doc = db_session.query(RawDocument).filter_by(
        company_id=company.id,
        document_type="xbrl_facts",
    ).one()
    assert fallback_doc.url == rev_2023.source_locator_json["source_url"]
    assert fallback_doc.content_hash.startswith("sec-companyfacts:")
    assert fallback_doc.raw_payload_json["payload_sha256"] == rev_2023.source_locator_json["payload_sha256"]
    assert fallback_doc.raw_payload_json["companyfacts"]["entityName"] == "Apple Inc."

    net_inc_2023 = next((c for c in candidates if c.metric_code == "net_income" and c.fiscal_year == 2023), None)
    assert net_inc_2023 is not None
    assert net_inc_2023.value == 96995000000


def test_extract_xbrl_fallback_document_uses_sec_source_not_first_source(db_session: Session):
    unrelated_source = Source(name="Manual Research", source_type="manual", reliability_score=50)
    company = Company(
        name="Apple Inc.",
        ticker="AAPL",
        cik="320193",
        market="US"
    )
    db_session.add_all([unrelated_source, company])
    db_session.commit()

    result = extract_xbrl_candidates(
        db=db_session,
        company_id=company.id,
        http_get=mock_http_get,
        user_agent="Tester test@example.com"
    )

    assert result["created_count"] == 3
    fallback_doc = db_session.query(RawDocument).filter_by(
        company_id=company.id,
        document_type="xbrl_facts",
    ).one()
    assert fallback_doc.source_id != unrelated_source.id
    assert fallback_doc.source.name == "SEC EDGAR"
    assert fallback_doc.source.source_type == "sec"

def test_extract_xbrl_endpoint_success(client, db_session: Session, monkeypatch):
    company = Company(
        name="Apple Inc.",
        ticker="AAPL",
        cik="320193",
        market="US"
    )
    db_session.add(company)
    db_session.commit()

    # Mock the http fetcher
    monkeypatch.setattr("app.services.sec_xbrl_extractor._download_company_facts", lambda *args: mock_http_get().json())

    response = client.post(f"/api/companies/{company.id}/extract-xbrl")
    assert response.status_code == 201

    data = response.json()
    assert data["meta"]["status"] == "success"
    assert data["data"]["created_count"] == 3
    assert data["data"]["selected_fiscal_years"] == [2022, 2023]
    assert data["data"]["missing_core_metrics_by_year"]["2022"]
    assert len(data["meta"]["warnings"]) == 1
    assert "Missing critical metrics by fiscal year" in data["meta"]["warnings"][0]
    run = db_session.query(ProcessingRun).filter_by(
        company_id=company.id,
        run_type="sec_xbrl_extraction",
    ).one()
    assert run.status == "success"
    assert run.fetched_count == 3
    assert run.created_count == 3
    assert run.metadata_json["missing_core_metrics_by_year"]["2022"]

def test_extract_xbrl_endpoint_missing_cik(client, db_session: Session):
    company = Company(
        name="No CIK Inc.",
        ticker="NOCIK",
        market="US"
    )
    db_session.add(company)
    db_session.commit()

    response = client.post(f"/api/companies/{company.id}/extract-xbrl")
    assert response.status_code == 400
    assert response.json()["detail"] == "Company has no CIK configured"
    run = db_session.query(ProcessingRun).filter_by(
        company_id=company.id,
        run_type="sec_xbrl_extraction",
    ).one()
    assert run.status == "failed"


def test_refresh_keeps_reviewed_evidence_and_creates_revised_candidate(db_session):
    company = Company(name="Apple", ticker="AAPL", cik="320193", market="US", currency="USD")
    db_session.add(company)
    db_session.commit()
    extract_xbrl_candidates(db_session, company.id, http_get=mock_http_get)
    original = db_session.query(FinancialExtractionCandidate).filter_by(
        company_id=company.id, metric_code="revenue", fiscal_year=2023,
    ).one()
    from app.services.financial_extraction import override_candidate_value
    override_candidate_value(db_session, original.id, 95, "USD")
    locator = original.source_locator_json.copy()
    assert extract_xbrl_candidates(db_session, company.id, http_get=mock_http_get)["created_count"] == 0

    def revised(*args, **kwargs):
        response = mock_http_get()
        data = response.json()
        observation = data["facts"]["us-gaap"]["Revenues"]["units"]["USD"][-1]
        observation.update(val=400000000000, filed="2024-11-01", accn="amended-source")
        response.json = lambda: data
        return response

    result = extract_xbrl_candidates(db_session, company.id, http_get=revised)
    assert result["created_count"] == 1
    db_session.refresh(original)
    assert original.value == 95
    assert original.review_status == "overridden"
    assert original.source_locator_json == locator
    assert extract_xbrl_candidates(db_session, company.id, http_get=revised)["created_count"] == 0


def test_expanded_annual_concepts_do_not_label_long_term_debt_as_total():
    observation = dict(start="2024-01-01", end="2024-12-31", val=20, form="10-K", fp="FY", filed="2025-02-01")
    concepts = {
        concept: {"units": {"USD": [observation]}}
        for concept in ("DepreciationDepletionAndAmortization", "PaymentsOfDividendsCommonStock",
            "PaymentsForRepurchaseOfCommonStock", "StockholdersEquity", "LongTermDebt",
            "IncomeTaxExpenseBenefit", "AssetsCurrent", "OperatingLeaseLiabilityCurrent")
    }
    selected = select_annual_facts(concepts, "USD")
    assert {metric for metric, _ in selected} == {
        "depreciation", "dividends", "buybacks", "book_equity", "long_term_debt_total",
        "tax_expense", "current_assets", "operating_lease_current",
    }
    assert ("debt", 2024) not in selected
    assert select_annual_facts(concepts, "INR") == {}
    observation["val"] = float("nan")
    assert select_annual_facts(concepts, "USD") == {}


def test_wrong_issuer_is_rejected_before_writing(db_session):
    company = Company(name="Different issuer", ticker="WRONG", cik="1234", market="US")
    db_session.add(company)
    db_session.commit()
    with pytest.raises(ValueError, match="different issuer"):
        extract_xbrl_candidates(db_session, company.id, http_get=mock_http_get)
    assert db_session.query(FinancialExtractionCandidate).count() == 0


def test_two_share_classes_keep_separate_source_documents_for_the_same_issuer(db_session):
    first = Company(name="Issuer class one", ticker="ONE", market="US", currency="USD", cik="320193")
    second = Company(name="Issuer class two", ticker="TWO", market="US", currency="USD",
        regulatory_id="320193", regulatory_id_type="CIK")
    db_session.add_all([first, second])
    db_session.commit()
    for company in (first, second):
        assert extract_xbrl_candidates(db_session, company.id, http_get=mock_http_get)["created_count"] == 3
    documents = db_session.query(RawDocument).all()
    assert len(documents) == 2
    assert documents[0].content_hash != documents[1].content_hash
    assert {document.company_id for document in documents} == {first.id, second.id}


def test_financial_component_import_retains_originals_and_never_supplies_composite_inputs(db_session):
    from app.services.valuation_source_inputs import sec_draft_inputs
    company = Company(name="Mock Data component issuer", ticker="CMP", cik="320193", currency="USD")
    db_session.add(company)
    db_session.commit()
    extract_xbrl_candidates(db_session, company.id, http_get=mock_http_get)
    previous_inputs = sec_draft_inputs(db_session, company)
    instant = {"end": "2024-12-31", "filed": "2025-02-05", "form": "10-K", "fp": "FY",
               "val": 0, "accn": "0000320193-25-000001"}
    annual = {**instant, "start": "2024-01-01", "val": 15}
    reported = {
        "AccountsReceivableNetCurrent": instant, "AccountsPayableCurrent": instant, "InventoryNet": instant,
        "AmortizationOfIntangibleAssets": annual, "ShareBasedCompensation": annual,
    }

    def with_components(*args, **kwargs):
        response = mock_http_get()
        payload = response.json()
        for concept, observation in reported.items():
            payload["facts"]["us-gaap"][concept] = {"units": {"USD": [observation]}}
        response.json = lambda: payload
        return response

    assert extract_xbrl_candidates(db_session, company.id, http_get=with_components)["created_count"] == 5
    candidates = db_session.query(FinancialExtractionCandidate).filter_by(company_id=company.id, fiscal_year=2024)
    by_code = {candidate.metric_code: candidate for candidate in candidates}
    balances = {"accounts_receivable_trade_net", "accounts_payable_current", "inventory_net"}
    expenses = {"intangible_amortization", "share_compensation_expense"}
    assert by_code.keys() == balances | expenses
    for code, candidate in by_code.items():
        locator = candidate.source_locator_json
        assert locator["payload_sha256"] == candidate.raw_document.raw_payload_json["payload_sha256"]
        assert locator["accession"] == instant["accn"]
        assert candidate.review_status == "needs_review"
        assert candidate.unit == "USD"
        if code in balances:
            assert locator["instant"] == instant["end"] and candidate.value == 0
        else:
            assert locator["start"] == annual["start"] and candidate.value == 15
    assert sec_draft_inputs(db_session, company) == previous_inputs
    assert extract_xbrl_candidates(db_session, company.id, http_get=with_components)["created_count"] == 0

    original = by_code["intangible_amortization"]
    original.review_status = "reviewed"
    db_session.commit()
    reported["AmortizationOfIntangibleAssets"] = {
        **annual, "filed": "2025-03-10", "accn": "0000320193-25-000002", "form": "10-K/A"}
    assert extract_xbrl_candidates(db_session, company.id, http_get=with_components)["created_count"] == 1
    revised = candidates.filter_by(metric_code="intangible_amortization", review_status="needs_review").one()
    assert revised.raw_document_id != original.raw_document_id
    assert revised.source_locator_json["form"] == "10-K/A"
    assert original.source_locator_json["form"] == "10-K" and original.review_status == "reviewed"
    assert extract_xbrl_candidates(db_session, company.id, http_get=with_components)["created_count"] == 0


@pytest.mark.parametrize(("concept", "unit", "changes"), [
    ("AccountsPayableCurrent", "USD", {"start": "2024-01-01"}),
    ("InventoryNet", "shares", {}),
    ("ShareBasedCompensation", "USD", {}),
    ("AmortizationOfIntangibleAssets", "USD", {"start": "2024-04-01"}),
    ("AmortizationOfIntangibleAssets", "USD", {"start": "2024-01-01", "form": "10-Q"}),
    ("AccountsReceivableNetCurrent", "USD", {"filed": "2024-12-01"}),
    ("InventoryNet", "USD", {"accn": ""}),
])
def test_financial_components_require_matching_period_unit_and_filing(concept, unit, changes):
    observation = {"end": "2024-12-31", "val": 20, "form": "10-K", "fp": "FY",
                   "filed": "2025-02-01", "accn": "0000320193-25-000001", **changes}
    assert not select_annual_facts({concept: {"units": {unit: [observation]}}}, "USD")


def test_annual_filing_balance_components_require_corroborated_year_end_in_that_accession():
    period = {"start": "2024-01-01", "end": "2024-12-31", "val": 20, "form": "10-K", "fp": "FY",
              "filed": "2025-02-01", "accn": "0000320193-25-000001"}
    end_balance = {key: value for key, value in period.items() if key != "start"}
    incorrect_date = {**end_balance, "end": "2024-08-26", "val": 90}
    other_filing = {**end_balance, "accn": "0000320193-25-000002", "filed": "2025-03-01", "val": 95}
    facts = {"Revenues": {"units": {"USD": [period]}},
             "InventoryNet": {"units": {"USD": [incorrect_date, other_filing, end_balance]}}}
    warnings = []
    selected = select_annual_facts(facts, "USD", warnings=warnings)
    assert selected[("inventory_net", 2024)]["observation"] == end_balance
    assert any("2 balance observations" in message for message in warnings)


def test_conflicting_components_in_one_filing_are_held_until_unambiguous_amendment():
    original = {"start": "2023-12-31", "end": "2025-01-04", "val": 20, "form": "10-K", "fp": "FY",
                "filed": "2025-02-01", "accn": "0000320193-25-000001"}
    conflicting = {**original, "val": 30}
    observations = [original, conflicting]
    facts = {"ShareBasedCompensation": {"units": {"USD": observations}}}
    warnings = []
    assert not select_annual_facts(facts, "USD", warnings=warnings)
    assert any("conflicting observations" in message for message in warnings)
    observations.reverse()
    assert not select_annual_facts(facts, "USD")
    amendment = {**conflicting, "form": "10-K/A", "filed": "2025-03-01", "accn": "0000320193-25-000002"}
    observations.insert(0, amendment)
    assert select_annual_facts(facts, "USD")[("share_compensation_expense", 2025)]["observation"] == amendment


def test_component_year_does_not_evict_an_existing_statement_year_at_the_import_limit():
    original = {"start": "2023-01-01", "end": "2023-12-31", "val": 10,
                "form": "10-K", "fp": "FY", "filed": "2024-02-01", "accn": "0000320193-24-000001"}
    new = {**original, "start": "2024-01-01", "end": "2024-12-31", "filed": "2025-02-01",
           "accn": "0000320193-25-000001"}
    facts = {"Revenues": {"units": {"USD": [original]}}, "ShareBasedCompensation": {"units": {"USD": [new]}}}
    assert set(select_annual_facts(facts, "USD", max_years=1)) == {("revenue", 2023)}
    assert set(select_annual_facts(facts, "USD", max_years=2)) == {
        ("revenue", 2023), ("share_compensation_expense", 2024)}
