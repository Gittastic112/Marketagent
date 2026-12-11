"""Mock Data overlap cases plus an independently inspected original-report acceptance."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import Company, FinancialExtractionCandidate, FinancialMetric, RawDocument, Source
from app.providers.extraction.jobs import dependency_version, run_extraction
from app.providers.extraction.pdf import map_pdf_tables
from app.services.source_adapters.workflows import _store_candidates


def page_tables():
    tables, metadata = [], {}
    for page in (1, 2):
        caption = "For the year ended March 31, 2025" + (" (continued)" if page == 2 else "")
        text = f"Consolidated cash flow statement\n{caption}\nAmounts in USD million"
        label = "Net cash flow used in financing activities" if page == 2 else "Net cash flow from operating activities"
        matrix = [["", "Year ended", "Year ended"], ["", "2025", "2024"], [label, "-15", "10"]]
        table = {"page": page, "matrix": matrix, "bbox": [0, 0, 150, 36],
                 "provider_locator": {"table_order": 1},
                 "cells": [[[c * 50, r * 12, (c + 1) * 50, (r + 1) * 12] for c in range(3)] for r in range(3)]}
        tables.append(table)
        metadata[str(page)] = {"width": 200, "height": 300, "text": text}
    return {"scanned_pages": [1, 2], "page_count": 2, "tables": tables, "pages": metadata}


def interpret(data):
    return map_pdf_tables(data, adapter="camelot", period_type="annual")


def test_link_keeps_both_original_headers_and_cell_geometry():
    data = page_tables()
    data["tables"].append({**deepcopy(data["tables"][1]), "matrix": [["Signed by the directors"]]})
    result = interpret(data)
    review, = result["continued_tables"]
    assert review["status"] == "linked" and review["statement_scope"] == "consolidated"
    assert [h["row"] for h in review["header_evidence"]] == [2, 2]
    assert review["period_headers"] == ["2025", "2024"]
    assert (review["previous_table"], review["table"]) == (1, 1)
    candidate = result["candidates"][2]
    assert candidate["source_cell_reference"] == "P2:T1:R3:C2"
    locator = candidate["source_locator_json"]
    assert locator["continuation"] == review and locator["cell_bbox"] == {"x0": 50, "top": 24, "x1": 100, "bottom": 36}
    assert [candidate["value"], candidate["unit"], candidate["period_type"]] == [-15, "USD million", "annual"]
    assert "continuation" not in result["candidates"][0]["source_locator_json"]


@pytest.mark.parametrize(("change", "reason"), [
    ("no_marker", "explicit_continuation_missing"), ("nonadjacent", "previous_page_not_selected"),
    ("multiple_tables", "financial_table_missing_or_ambiguous"), ("missing_columns", "financial_table_missing_or_ambiguous"),
    ("currency", "currency_or_unit_missing_or_changed"), ("scale", "currency_or_unit_missing_or_changed"),
    ("missing_currency", "currency_or_unit_missing_or_changed"), ("extra_currency", "currency_or_unit_missing_or_changed"),
    ("title", "statement_title_or_scope_changed"), ("scope", "statement_title_or_scope_changed"),
    ("entity", "statement_title_or_scope_changed"), ("two_titles", "statement_title_ambiguous"),
    ("date_order", "period_columns_missing_or_changed"), ("duration", "period_columns_missing_or_changed"),
    ("different_caption", "statement_period_changed"), ("accounting_basis", "accounting_basis_changed"),
    ("duplicate_period", "indistinguishable_period_columns"), ("conflicting_value", "overlapping_row_values_conflict"),
    ("partial_conflict", "overlapping_row_values_conflict"), ("unrelated_table", "statement_rows_unrecognized"),
    ("missing_geometry", "original_cell_geometry_missing"),
])
def test_unproved_pairs_keep_independent_cells(change, reason):
    data = page_tables()
    left, right = data["tables"]
    p = data["pages"]["2"]
    text_change = {
        "no_marker": (" (continued)", ""), "currency": ("USD", "CAD"), "scale": ("million", "billion"),
        "missing_currency": ("USD ", ""), "extra_currency": ("USD million", "USD million / EUR million"),
        "title": ("cash flow", "income"), "scope": ("Consolidated", "Standalone"),
        "different_caption": ("March 31", "June 30"),
    }
    if change in text_change:
        p["text"] = p["text"].replace(*text_change[change])
    elif change == "entity":
        p["text"] += "\nConsolidated financial statements of Other Co"
    elif change == "two_titles":
        p["text"] += "\nConsolidated balance sheet"
    elif change == "accounting_basis":
        p["text"] += "\nUnaudited"
    elif change == "multiple_tables":
        data["tables"].append(deepcopy(right))
    elif change == "missing_columns":
        right["matrix"][1] = ["", "", ""]
    elif change == "date_order":
        right["matrix"][1] = ["", "2024", "2025"]
    elif change == "duration":
        right["matrix"][0][1] = "Three months ended"
    elif change == "duplicate_period":
        left["matrix"][1][2] = right["matrix"][1][2] = "2025"
    elif change == "conflicting_value":
        right["matrix"][-1] = [left["matrix"][-1][0], "99", "10"]
    elif change == "partial_conflict":
        right["matrix"][-1] = [left["matrix"][-1][0], "", "99"]
    elif change == "unrelated_table":
        right["matrix"][-1][0] = "Transactions by weekday"
    elif change == "nonadjacent":
        data["pages"]["3"] = data["pages"].pop("2")
        data["scanned_pages"], data["page_count"], right["page"] = [1, 3], 3, 3
    elif change == "missing_geometry":
        right["cells"] = []
    result = interpret(data)
    review, = result["continued_tables"]
    assert (review["status"], review["reason"]) == ("withheld", reason)
    assert "TABLE_CONTINUATION_WITHHELD" in result["warnings"]
    assert all("continuation" not in x["source_locator_json"] for x in result["candidates"])


def test_different_page_selections_reuse_pending_and_preserve_reviewed_original_cells(db):
    source = Source(name="Mock Data public PDF", source_type="manual")
    company = Company(name="Mock Data", ticker="MOCK", local_symbol="MOCK", primary_exchange="NASDAQ", market="US", currency="USD")
    db.add_all([company, source])
    db.flush()
    document = RawDocument(company_id=company.id, source_id=source.id, document_type="annual_report", title="Mock Data", content_hash="mock_source")
    db.add(document)
    db.flush()
    data = page_tables()
    single = {**data, "scanned_pages": [2], "tables": data["tables"][1:]}
    def store(data):
        return _store_candidates(db, company, document, {**interpret(data), "dependency_version": "Mock Data"}, "camelot", "mock-hash")
    ids, dupes = store(single)
    assert len(ids) == 2 and dupes == 0
    pending, reviewed = [db.get(FinancialExtractionCandidate, key) for key in ids]
    reviewed.review_status = "rejected"
    db.flush()
    ids2, dupes = store(data)
    assert len(ids2) == dupes == 2
    assert store(data) == ([], 4)
    assert len(list(db.scalars(select(FinancialExtractionCandidate)))) == 4
    assert reviewed.review_status == "rejected" and "continuation" not in reviewed.source_locator_json
    assert pending.review_status == "needs_review" and pending.source_locator_json["continuation"]["page"] == 2
    assert not list(db.scalars(select(FinancialMetric)))


def test_retained_icici_original_matches_reviewed_continuation():
    receipt = Path(__file__).resolve().parents[3] / "data/reviews/financial-pdf-continuation-20261207.json"
    if not receipt.exists():
        pytest.skip("The mounted checkout does not include the source receipt")
    evidence = json.loads(receipt.read_text())
    original = receipt.parents[2] / evidence["source"]["local_path"]
    if not original.exists() or not dependency_version("camelot"):
        pytest.skip("Genuine check requires the retained official original and the optional Camelot worker")
    content = original.read_bytes()
    assert hashlib.sha256(content).hexdigest() == evidence["source"]["sha256"]
    result = run_extraction("camelot", content, pages=[13, 14], options={"period_type": "annual"})
    assert result["table_count"] == 3
    review, = result["continued_tables"]
    assert (review["previous_page"], review["page"], review["status"]) == (13, 14, "linked")
    actual = {row["source_cell_reference"]: row for row in result["candidates"]}
    for cell in evidence["visually_checked_cells"]:
        row = actual[cell["cell"]]
        assert (row["metric_code"], row["value"], row["unit"], row["fiscal_year"]) == (
            cell["metric"], cell["value"], "INR thousand", cell["fiscal_year"])
        if row["source_page"] == 14:
            assert row["source_locator_json"]["continuation"] == review
        assert row["source_locator_json"]["cell_bbox"] is not None


@pytest.mark.parametrize("heading", ["Standalone cash flow statement", "Separate financial statements",
                                     "Parent company financial statements", "Parent-only financial statements",
                                     "Financial statements of the parent company", "Balance sheet (standalone)"])
def test_preexisting_pdf_entity_heading_is_held_on_its_original_page(heading):
    from types import SimpleNamespace
    from app.services.pdf_statement_scope import permits_group_annual_destination

    original = SimpleNamespace(raw_text=f"[Page 13]\n{heading}\n\n[Page 14]\nConsolidated cash flow statement")
    candidate = SimpleNamespace(source_locator_json={"type": "pdf_table_cell"}, source_section="Cash flow statement",
                                source_page=13, extraction_method="pdf_camelot_adapter_v1", raw_document=original)
    assert not permits_group_annual_destination(candidate)
    candidate.source_page = 14
    assert permits_group_annual_destination(candidate)


def test_original_group_pdf_review_promotion_and_standalone_hold(client, db):
    from app.models import SourceFactRevision

    root = Path(__file__).resolve().parents[3]
    receipt = root / "data/reviews/financial-pdf-continuation-20261207.json"
    if not receipt.is_file() or not dependency_version("camelot"):
        pytest.skip("Requires the retained issuer file and installed bounded Camelot")
    evidence = json.loads(receipt.read_text())["source"]
    original = root / evidence["local_path"]
    if not original.is_file():
        pytest.skip("Retained ICICI original is unavailable in this checkout")
    company = Company(name="ICICI Bank Limited", ticker="ICICIBANK", local_symbol="ICICIBANK", market="IN", primary_exchange="NSE", currency="INR")
    db.add(company)
    db.commit()
    content = original.read_bytes()
    assert hashlib.sha256(content).hexdigest() == evidence["sha256"]
    uploaded = client.post(f"/api/companies/{company.id}/filings/pdf", files={"file": ("ICICIBANK-2026.pdf", content, "application/pdf")},
                           data={"document_type": "annual_report", "source_url": evidence["url"], "page_ranges": "13-14,139-140"})
    assert uploaded.status_code == 201, uploaded.text
    document = uploaded.json()["data"]["raw_document_id"]
    extracted = client.post(f"/api/companies/{company.id}/source-adapters/documents/{document}/extract",
                            json={"adapter": "camelot", "pages": [13, 14, 139, 140]})
    assert extracted.status_code == 200, extracted.text
    rows = list(db.scalars(select(FinancialExtractionCandidate).where(FinancialExtractionCandidate.raw_document_id == document)))
    native = [r for r in rows if r.extraction_method.startswith("pdf_targeted_")]
    assert native and all(r.source_locator_json["reporting_entity_scope"] == ("standalone" if r.source_page <= 14 else "consolidated") for r in native)
    adapter = {r.source_cell_reference: r for r in rows if r.extraction_method == "pdf_camelot_adapter_v1"}
    assert len(adapter) == 16
    assert all(r.source_locator_json["reporting_entity_scope"] == ("standalone" if r.source_page <= 14 else "consolidated") for r in adapter.values())

    def set_status(row, state):
        response = client.patch(f"/api/financial-line-items/{row.id}/review", json={"review_status": state})
        assert response.status_code == 200, response.text
        return response.json()["data"]

    def confirm_end(row, updated):
        response = client.patch(f"/api/financial-line-items/{row.id}/period", json={"period_end": "2026-03-31",
            "source_note": f"Original ICICI financial statements, physical page {row.source_page}. Year ended 31.03.2026 in column 3.",
            "expected_updated_at": updated})
        assert response.status_code == 200, response.text

    promote = f"/api/companies/{company.id}/financial-statements/mark-reviewed"
    for original_row in (adapter["P13:T1:R35:C3"], adapter["P14:T1:R10:C3"], next(r for r in native if r.source_page <= 14 and r.fiscal_year == 2026)):
        confirm_end(original_row, set_status(original_row, "reviewed")["updated_at"])
        held = client.post(promote)
        assert held.status_code == 422 and "consolidat" in held.text.casefold()
        assert list(db.scalars(select(FinancialMetric))) == []
        set_status(original_row, "rejected")

    row = adapter["P140:T1:R8:C3"]
    updated = set_status(row, "reviewed")["updated_at"]
    held = client.post(promote)
    assert held.status_code == 422 and "period-end" in held.text
    assert list(db.scalars(select(SourceFactRevision))) == []
    confirm_end(row, updated)
    success = client.post(promote)
    assert success.status_code == 200 and success.json()["data"]["promoted_count"] == 1, success.text
    metric = db.scalars(select(FinancialMetric)).one()
    revision = db.scalars(select(SourceFactRevision)).one()
    candidate = revision.financial_candidate
    assert metric.metric_name == revision.fact_key == candidate.metric_code == "cash_flow_cash_closing"
    assert metric.value == revision.value == candidate.value == 2649807233 and metric.unit == "INR thousand"
    assert revision.effective_at.isoformat() == "2026-03-31" and revision.raw_document_id == document
    assert candidate.review_status == "promoted" and candidate.source_cell_reference == "P140:T1:R8:C3"
    assert candidate.source_locator_json["payload_sha256"] == evidence["sha256"]
    assert candidate.source_locator_json["cell_bbox"] and candidate.source_locator_json["continuation"]["previous_page"] == 139
    assert client.post(promote).json()["data"]["promoted_count"] == 0
