import assert from "node:assert/strict";
import { test } from "node:test";

import type { FinancialExtractionCandidate } from "@/lib/api";
import {
  continuedTableReviews,
  eventEvidenceGeometry,
  eventEvidenceHref,
  financialEvidenceGeometry,
  financialEvidenceClaimType,
  financialEvidenceHref,
  financialEvidenceLocatorLabel,
  financialIdentityFormula,
  financialMetricLabel,
  financialOverrideNotice,
} from "../lib/financial-evidence.ts";
import type { EventEvidenceReference } from "@/lib/api";

test("accounting labels retain the after-tax and parent/minority distinctions", () => {
  assert.equal(financialIdentityFormula("net_income = pre_tax_income - tax_expense + equity_method_income_after_tax"),
    "Net income = Profit before tax - Tax expense + After-tax income from equity-method investments");
  assert.equal(financialMetricLabel("net_income_parent"), "Profit attributable to parent shareholders");
  assert.equal(financialMetricLabel("net_income_nci"), "Profit attributable to minority shareholders");
  assert.equal(financialMetricLabel("unmapped_metric"), "Unmapped metric");
  assert.equal(financialMetricLabel("borrowings_carrying_value"), "Notes and commercial-paper borrowings, excluding leases");
  assert.equal(financialMetricLabel("long_term_debt_principal"), "Long-term notes principal (face amount)");
  assert.equal(financialMetricLabel("noncontrolling_interests_book"), "Noncontrolling interests, book amount");
});

const candidate = {
  source_table_name: null,
  source_cell_reference: null,
  source_page: null,
  source_line_number: null,
  source_section: null,
  source_locator_json: null,
} as FinancialExtractionCandidate;

test("continued statement links require consecutive physical PDF pages", () => {
  const source = {status: "linked", page: 14, previous_page: 13, period_headers: ["March 31, 2026", 2026],
    currency: "INR", scale: "thousand", statement_scope: "standalone"};
  const [review] = continuedTableReviews([source]);
  assert.equal(review.previousPage, 13);
  assert.equal(review.unit, "INR thousand");
  assert.deepEqual(review.headers, ["March 31, 2026"]);
  assert.equal(continuedTableReviews([{ ...source, previous_page: 2 }])[0].previousPage, null);
  assert.deepEqual(continuedTableReviews([{ ...source, page: -1 }]), []);
  const cell = { ...candidate, source_page: 14, source_locator_json: {
    type: "pdf_table_cell", page: 14, coordinate_system: "top_left_pdf_points", page_width: 500, page_height: 600,
    cell_bbox: {x0: 20, top: 30, x1: 40, bottom: 50},
  } };
  assert.equal(financialEvidenceGeometry(cell)?.boxes[0].label, "Reported cell");
  assert.equal(financialEvidenceGeometry({...cell, source_locator_json: {...cell.source_locator_json, coordinate_system: "marker_native_points"}}), null);
});

test("financial evidence separates reviewed facts, calculations, and overrides", () => {
  assert.equal(financialEvidenceClaimType({ ...candidate, review_status: "needs_review", source_locator_json: { claim_type: "Fact" } }), "Source Summary");
  assert.equal(financialEvidenceClaimType({ ...candidate, review_status: "promoted", source_locator_json: { claim_type: "Fact" } }), "Fact");
  assert.equal(financialEvidenceClaimType({ ...candidate, review_status: "promoted", source_locator_json: { claim_type: "Calculation" } }), "Calculation");
  assert.equal(financialEvidenceClaimType({ ...candidate, review_status: "overridden", source_locator_json: { claim_type: "Fact" } }), "User Assumption");
  assert.equal(financialEvidenceClaimType({ ...candidate, review_status: "promoted", source_locator_json: { claim_type: "untrusted" } }), "Source Summary");
  for (const review_status of ["needs_review", "reviewed", "promoted"]) {
    assert.equal(financialEvidenceClaimType({ ...candidate, review_status,
      source_locator_json: { claim_type: "User Assumption", value_override: { original_value: 100 } } }), "User Assumption");
  }
});

test("financialEvidenceLocatorLabel formats spreadsheet coordinates", () => {
  assert.equal(
    financialEvidenceLocatorLabel({
      ...candidate,
      source_table_name: "Data Sheet",
      source_cell_reference: "B3",
      source_line_number: 3,
    }),
    "Data Sheet / cell B3 / line 3",
  );
});

test("override notices retain explicit zero and admit unknown legacy originals", () => {
  assert.match(financialOverrideNotice({ ...candidate, review_status: "promoted",
    source_locator_json: { value_override: { original_value: 0, original_unit: "USD million" } } })!, /Original extraction: 0 USD million/);
  assert.match(financialOverrideNotice({ ...candidate, review_status: "overridden" })!, /not recorded/);
  assert.equal(financialOverrideNotice(candidate), null);
});

test("financialEvidenceLocatorLabel falls back to an XBRL concept", () => {
  assert.equal(
    financialEvidenceLocatorLabel({
      ...candidate,
      source_locator_json: { type: "xbrl_fact", concept: "Revenues" },
    }),
    "XBRL us-gaap:Revenues",
  );
  assert.equal(financialEvidenceLocatorLabel({ ...candidate, source_locator_json: { type: "xbrl_fact", namespace: "goog", concept: "AccruedRevenueShare" } }), "XBRL goog:AccruedRevenueShare");
});

test("financialEvidenceHref links a PDF candidate to its authenticated source page", () => {
  assert.equal(
    financialEvidenceHref({
      ...candidate,
      id: 41,
      raw_document_id: 9,
      source_page: 12,
      source_locator_json: { type: "pdf_table_cell" },
    }),
    "/api/backend/api/raw-documents/9/asset/content#page=12",
  );
});

test("financialEvidenceGeometry validates exact top-left PDF coordinates", () => {
  const located = {
    ...candidate,
    id: 41,
    raw_document_id: 9,
    source_page: 12,
    source_locator_json: {
      type: "pdf_text_row",
      page: 12,
      coordinate_system: "pdfplumber_top_left_points",
      page_width: 600,
      page_height: 800,
      bounding_box: { x0: 50, top: 100, x1: 550, bottom: 120 },
    },
  } as FinancialExtractionCandidate;

  assert.deepEqual(financialEvidenceGeometry(located), {
    pageNumber: 12,
    pageWidth: 600,
    pageHeight: 800,
    boxes: [{ x0: 50, top: 100, x1: 550, bottom: 120, label: "Reported row" }],
  });
  assert.equal(
    financialEvidenceHref(located),
    "/documents/9/financial-evidence?candidate_id=41",
  );
});

test("financialEvidenceGeometry preserves bounded component-sum rows", () => {
  const component = (top: number) => ({
    type: "pdf_text_row",
    page: 12,
    coordinate_system: "pdfplumber_top_left_points",
    page_width: 600,
    page_height: 800,
    bounding_box: { x0: 50, top, x1: 550, bottom: top + 12 },
  });
  const geometry = financialEvidenceGeometry({
    ...candidate,
    id: 42,
    raw_document_id: 9,
    source_page: 12,
    source_locator_json: {
      type: "pdf_reported_component_sum",
      components: [component(200), component(240)],
    },
  } as FinancialExtractionCandidate);

  assert.deepEqual(geometry?.boxes.map((box) => box.label), ["Component 1", "Component 2"]);
});

const tableCandidate = {
  ...candidate,
  id: 43,
  raw_document_id: 9,
  source_page: 1,
  source_locator_json: {
    type: "pdf_table_cell",
    page: 1,
    coordinate_system: "pdfplumber_top_left_points",
    page_width: 612,
    page_height: 792,
    table_bbox: { x0: 72, top: 102, x1: 520, bottom: 298 },
    cell_bbox: { x0: 300, top: 214, x1: 410, bottom: 242 },
  },
} as FinancialExtractionCandidate;

test("financial table evidence uses the reported cell coordinates, not the whole table", () => {
  const original = structuredClone(tableCandidate);
  assert.deepEqual(financialEvidenceGeometry(tableCandidate), {
    pageNumber: 1,
    pageWidth: 612,
    pageHeight: 792,
    boxes: [{ x0: 300, top: 214, x1: 410, bottom: 242, label: "Reported cell" }],
  });
  assert.equal(financialEvidenceHref(tableCandidate), "/documents/9/financial-evidence?candidate_id=43");
  assert.deepEqual(tableCandidate, original);
});

test("invalid table cell geometry keeps the document fallback without substituting the table", () => {
  for (const changed of [
    { cell_bbox: undefined },
    { cell_bbox: { x0: 300, top: 214, x1: 700, bottom: 242 } },
    { cell_bbox: { x0: 410, top: 214, x1: 300, bottom: 242 } },
    { cell_bbox: { x0: 300, top: Number.NaN, x1: 410, bottom: 242 } },
    { page: 2 },
    { coordinate_system: "bottom_left_points" },
    { type: "pdf_text_row" },
  ]) {
    const invalid = { ...tableCandidate, source_locator_json: { ...tableCandidate.source_locator_json, ...changed } } as FinancialExtractionCandidate;
    assert.equal(financialEvidenceGeometry(invalid), null);
    assert.equal(financialEvidenceHref(invalid), "/api/backend/api/raw-documents/9/asset/content#page=1");
  }
});

test("financialEvidenceGeometry rejects untrusted or out-of-bounds geometry", () => {
  assert.equal(financialEvidenceGeometry({
    ...candidate,
    source_page: 1,
    source_locator_json: {
      type: "pdf_text_row",
      page: 1,
      coordinate_system: "bottom_left_points",
      page_width: 600,
      page_height: 800,
      bounding_box: { x0: 50, top: 100, x1: 700, bottom: 120 },
    },
  } as FinancialExtractionCandidate), null);
});

test("financialEvidenceHref keeps non-PDF evidence in the document review view", () => {
  assert.equal(
    financialEvidenceHref({
      ...candidate,
      id: 41,
      raw_document_id: 9,
    }),
    "/documents/9/sections?candidate_id=41",
  );
});

const eventReference: EventEvidenceReference = {
  id: 17,
  event_id: 8,
  raw_document_id: 9,
  created_by_user_id: "test-user",
  locator_type: "pdf_region",
  source_page: 12,
  source_section: null,
  start_char: null,
  end_char: null,
  quote: "Reported event passage",
  bounding_box_json: {
    page: 12,
    coordinate_system: "pdfplumber_top_left_points",
    page_width: 600,
    page_height: 800,
    bounding_box: { x0: 40, top: 90, x1: 560, bottom: 130 },
  },
  source_metadata_json: null,
  confidence_label: "high",
  origin: "manual_review",
  pdf_region_status: "valid",
  created_at: "2026-08-07T00:00:00Z",
};

test("event PDF evidence uses the exact viewer only for trusted geometry", () => {
  assert.deepEqual(eventEvidenceGeometry(eventReference), {
    pageNumber: 12,
    pageWidth: 600,
    pageHeight: 800,
    boxes: [{ x0: 40, top: 90, x1: 560, bottom: 130, label: "Event evidence region" }],
  });
  assert.equal(
    eventEvidenceHref(eventReference),
    "/documents/9/event-evidence?evidence_reference=17",
  );
});

test("event PDF evidence falls back to the source page for invalid geometry", () => {
  const invalid = {
    ...eventReference,
    bounding_box_json: {
      ...eventReference.bounding_box_json,
      coordinate_system: "bottom_left_points",
    },
  } as EventEvidenceReference;

  assert.equal(eventEvidenceGeometry(invalid), null);
  assert.equal(
    eventEvidenceHref(invalid),
    "/api/backend/api/raw-documents/9/asset/content#page=12",
  );
});

test("event PDF evidence requires backend asset validation", () => {
  const invalid = { ...eventReference, pdf_region_status: "invalid" } as EventEvidenceReference;

  assert.equal(eventEvidenceGeometry(invalid), null);
  assert.equal(
    eventEvidenceHref(invalid),
    "/api/backend/api/raw-documents/9/asset/content#page=12",
  );
});
