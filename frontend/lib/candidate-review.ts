import type { FinancialExtractionCandidate } from "./api/financials.ts";
import type { CandidateIndex, CandidateCheck, SourceChecks } from "./api/financial-review.ts";

export function verifyCandidateDetails(company: number, index: CandidateIndex[], rows: FinancialExtractionCandidate[]) {
  if (!Array.isArray(rows) || rows.length !== index.length || index.some((item, i) =>
    item.company_id !== company || rows[i]?.company_id !== company || item.id !== rows[i].id ||
    item.review_status !== rows[i].review_status || item.updated_at !== rows[i].updated_at ||
    item.fiscal_year !== rows[i].fiscal_year || typeof rows[i].source_text !== "string")) {
    throw new Error("Financial evidence changed. Reload candidates to review the current version.");
  }
  return rows;
}

export function checkedCandidates(rows: CandidateIndex[], report: SourceChecks | null) {
  if (!Array.isArray(report?.items)) return null;
  const checks = new Map(report.items.map(item => [item.id, item]));
  const pending = rows.filter(row => row.review_status === "needs_review");
  if (!report || pending.length !== checks.size || pending.some(row =>
    row.company_id !== report.company_id || checks.get(row.id)?.updated_at !== row.updated_at)) return null;
  return checks;
}

export function inReviewGroup(item: CandidateCheck | undefined, group: string) {
  if (group === "all") return true;
  if (!item) return false;
  if (group === "matches") return item.eligible;
  if (group === "exceptions") return !item.eligible;
  if (group === "history") return item.historical;
  if (group === "recent") return !item.historical;
  return item.kind === group;
}


// Anchor pagination to a candidate identity. Filters may change the row's position.
export function candidatePage<T extends {id: number}>(rows: T[], anchor: number | null) {
  const size = 12;
  const index = anchor === null ? 0 : Math.max(0, rows.findIndex(row => row.id === anchor));
  const start = Math.floor(index / size) * size;
  return {rows: rows.slice(start, start + size), start,
    previous: rows[start - size]?.id ?? null, next: rows[start + size]?.id ?? null};
}
