import type { EventEvidenceReference, FinancialExtractionCandidate } from "@/lib/api";

const financialMetricLabels: Record<string, string> = {
  net_income: "Net income",
  pre_tax_income: "Profit before tax",
  tax_expense: "Tax expense",
  equity_method_income_after_tax: "After-tax income from equity-method investments",
  net_income_parent: "Profit attributable to parent shareholders",
  net_income_nci: "Profit attributable to minority shareholders",
  borrowings_carrying_value: "Notes and commercial-paper borrowings, excluding leases",
  long_term_debt_principal: "Long-term notes principal (face amount)",
  noncontrolling_interests_book: "Noncontrolling interests, book amount",
  redeemable_noncontrolling_interests_book: "Redeemable noncontrolling interests, included in total book amount",
  operating_assets_liabilities_cash_flow: "Reported asset/liability changes, cash-flow effect (broader than operating working capital)",
  depreciation_property_equipment: "Property/equipment depreciation only",
  purchases_ppe_and_intangibles: "Combined property/equipment and intangible cash purchases",
  unvested_equity_awards_shares: "Fiscal year-end unvested equity award quantity",
};

export function financialMetricLabel(metric: string): string {
  const fallback = metric.replaceAll("_", " ");
  return financialMetricLabels[metric] ?? fallback.charAt(0).toUpperCase() + fallback.slice(1);
}

export function financialEvidenceClaimType(candidate: FinancialExtractionCandidate): string {
  if (candidate.review_status === "overridden" || candidate.source_locator_json?.claim_type === "User Assumption"
    || record(candidate.source_locator_json?.value_override)) return "User Assumption";
  const claim = candidate.source_locator_json?.claim_type;
  if (claim === "Calculation") return "Calculation";
  if (claim === "Fact" && ["reviewed", "promoted"].includes(candidate.review_status)) return "Fact";
  return "Source Summary";
}

export function financialOverrideNotice(candidate: FinancialExtractionCandidate): string | null {
  const origin = record(candidate.source_locator_json?.value_override);
  if (!origin) return candidate.review_status === "overridden" ? "Manual override. Original extracted value was not recorded." : null;
  const value = finiteNumber(origin.original_value);
  const unit = typeof origin.original_unit === "string" ? origin.original_unit : "";
  return value === null ? "Manual override. Original extracted value was not recorded." :
    `Manual override. Original extraction: ${value} ${unit}. Approval preserves its User Assumption classification.`;
}

export function financialIdentityFormula(formula: string): string {
  return formula.replace(/\b[a-z][a-z0-9_]*\b/g, financialMetricLabel);
}

export type PdfEvidenceBox = {
  x0: number;
  top: number;
  x1: number;
  bottom: number;
  label: string;
};

export type PdfEvidenceGeometry = {
  pageNumber: number;
  pageWidth: number;
  pageHeight: number;
  boxes: PdfEvidenceBox[];
};

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
}

function finiteNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export function continuedTableReviews(value: unknown) {
  if (!Array.isArray(value)) return [];
  return value.flatMap(raw => {
    const entry = record(raw);
    if (!entry || (entry.status !== "linked" && entry.status !== "withheld")
      || typeof entry.page !== "number" || !Number.isSafeInteger(entry.page) || entry.page < 1) return [];
    const previous = finiteNumber(entry.previous_page);
    return [{
      status: entry.status, page: entry.page,
      previousPage: previous === entry.page - 1 && previous > 0 ? previous : null,
      title: typeof entry.statement_title === "string" ? entry.statement_title : null,
      scope: typeof entry.statement_scope === "string" ? entry.statement_scope : null,
      reason: typeof entry.reason === "string" ? entry.reason.replaceAll("_", " ") : null,
      unit: [entry.currency, entry.scale].filter(v => typeof v === "string").join(" "),
      headers: Array.isArray(entry.period_headers) ? entry.period_headers.filter((v): v is string => typeof v === "string") : [],
    }];
  });
}

function parseBox(
  locator: Record<string, unknown>,
  pageNumber: number,
  pageWidth: number,
  pageHeight: number,
  label: string,
  boxField: "bounding_box" | "cell_bbox" = "bounding_box",
): PdfEvidenceBox | null {
  const locatorPage = finiteNumber(locator.page);
  const coordinateSystem = locator.coordinate_system;
  const box = record(locator[boxField]);
  if (
    locatorPage !== pageNumber
    || (coordinateSystem !== "pdfplumber_top_left_points" && coordinateSystem !== "top_left_pdf_points")
    || !box
  ) {
    return null;
  }
  const x0 = finiteNumber(box.x0);
  const top = finiteNumber(box.top);
  const x1 = finiteNumber(box.x1);
  const bottom = finiteNumber(box.bottom);
  if (
    x0 === null || top === null || x1 === null || bottom === null
    || x0 < 0 || top < 0 || x1 > pageWidth || bottom > pageHeight
    || x1 <= x0 || bottom <= top
  ) {
    return null;
  }
  return { x0, top, x1, bottom, label };
}

function singlePdfEvidenceGeometry(
  locator: Record<string, unknown> | null,
  pageNumber: number | null,
  label: string,
): PdfEvidenceGeometry | null {
  if (!locator || !pageNumber || pageNumber < 1) return null;
  const pageWidth = finiteNumber(locator.page_width);
  const pageHeight = finiteNumber(locator.page_height);
  if (pageWidth === null || pageHeight === null || pageWidth <= 0 || pageHeight <= 0) {
    return null;
  }
  const box = parseBox(locator, pageNumber, pageWidth, pageHeight, label);
  return box ? { pageNumber, pageWidth, pageHeight, boxes: [box] } : null;
}

export function financialEvidenceGeometry(
  candidate: FinancialExtractionCandidate,
): PdfEvidenceGeometry | null {
  const locator = record(candidate.source_locator_json);
  const pageNumber = candidate.source_page;
  if (!locator || !pageNumber || pageNumber < 1) return null;

  const componentRecords = Array.isArray(locator.components)
    ? locator.components.map(record).filter((item): item is Record<string, unknown> => item !== null)
    : [];
  const dimensionSource = finiteNumber(locator.page_width) && finiteNumber(locator.page_height)
    ? locator
    : componentRecords.find((item) => finiteNumber(item.page_width) && finiteNumber(item.page_height));
  if (!dimensionSource) return null;
  const pageWidth = finiteNumber(dimensionSource.page_width);
  const pageHeight = finiteNumber(dimensionSource.page_height);
  if (pageWidth === null || pageHeight === null || pageWidth <= 0 || pageHeight <= 0) return null;

  const isTableCell = locator.type === "pdf_table_cell";
  const rootBox = parseBox(
    locator, pageNumber, pageWidth, pageHeight,
    isTableCell ? "Reported cell" : "Reported row",
    isTableCell ? "cell_bbox" : "bounding_box",
  );
  const componentBoxes = componentRecords
    .map((component, index) => parseBox(
      component,
      pageNumber,
      pageWidth,
      pageHeight,
      `Component ${index + 1}`,
      component.type === "pdf_table_cell" ? "cell_bbox" : "bounding_box",
    ))
    .filter((box): box is PdfEvidenceBox => box !== null);
  const boxes = componentBoxes.length > 0 ? componentBoxes : rootBox ? [rootBox] : [];
  return boxes.length > 0 ? { pageNumber, pageWidth, pageHeight, boxes } : null;
}

export function financialEvidenceLocatorLabel(candidate: FinancialExtractionCandidate): string {
  const location = [
    candidate.source_table_name,
    candidate.source_cell_reference ? `cell ${candidate.source_cell_reference}` : null,
    candidate.source_page ? `page ${candidate.source_page}` : null,
    candidate.source_line_number ? `line ${candidate.source_line_number}` : null,
  ].filter(Boolean);

  if (location.length > 0) {
    return location.join(" / ");
  }

  const locatorType = candidate.source_locator_json?.type;
  if (locatorType === "xbrl_fact") {
    const concept = candidate.source_locator_json?.concept;
    const namespace = candidate.source_locator_json?.namespace;
    return typeof concept === "string" ? `XBRL ${typeof namespace === "string" ? namespace : "us-gaap"}:${concept}` : "XBRL fact";
  }

  return candidate.source_section || "Source location unavailable";
}

export function financialEvidenceHref(candidate: FinancialExtractionCandidate): string {
  if (financialEvidenceGeometry(candidate)) {
    return `/documents/${candidate.raw_document_id}/financial-evidence?candidate_id=${candidate.id}`;
  }
  const locatorType = candidate.source_locator_json?.type;
  if (typeof locatorType === "string" && locatorType.startsWith("pdf_")) {
    const page = candidate.source_page && candidate.source_page > 0 ? `#page=${candidate.source_page}` : "";
    return `/api/backend/api/raw-documents/${candidate.raw_document_id}/asset/content${page}`;
  }
  return `/documents/${candidate.raw_document_id}/sections?candidate_id=${candidate.id}`;
}

export function eventEvidenceGeometry(
  reference: EventEvidenceReference,
): PdfEvidenceGeometry | null {
  if (reference.locator_type !== "pdf_region" || reference.pdf_region_status !== "valid") {
    return null;
  }
  return singlePdfEvidenceGeometry(
    record(reference.bounding_box_json),
    reference.source_page,
    "Event evidence region",
  );
}

export function eventEvidenceHref(reference: EventEvidenceReference): string {
  if (eventEvidenceGeometry(reference)) {
    return `/documents/${reference.raw_document_id}/event-evidence?evidence_reference=${reference.id}`;
  }
  if (reference.locator_type === "pdf_region") {
    const page = reference.source_page && reference.source_page > 0 ? `#page=${reference.source_page}` : "";
    return `/api/backend/api/raw-documents/${reference.raw_document_id}/asset/content${page}`;
  }
  return `/documents/${reference.raw_document_id}/sections?evidence_reference=${reference.id}`;
}
