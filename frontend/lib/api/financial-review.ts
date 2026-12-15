import { fetchApi, postApi } from "./transport.ts";
import type { FinancialExtractionCandidate } from "./financials.ts";

export type CandidateIndex = Pick<FinancialExtractionCandidate,
  "id" | "company_id" | "fiscal_year" | "review_status" | "updated_at">;
export const candidateIndexPath = (id: number) => `/api/companies/${id}/financial-statements/extracted/index`;
export const loadCandidateIndex = (id: number) => fetchApi<CandidateIndex[]>(candidateIndexPath(id));
export function loadCandidatePage(company: number, entries: CandidateIndex[]) {
  const query = new URLSearchParams();
  if (!entries.length || entries.length > 12) throw new Error("Select a page of up to 12 candidates.");
  for (const {id} of entries) query.append("candidate_id", String(id));
  return fetchApi<FinancialExtractionCandidate[]>(
    `/api/companies/${company}/financial-statements/extracted?${query}`);
}

export type CandidateCheck = {
  id: number; updated_at: string; eligible: boolean; historical: boolean; reason: string;
  kind: "statement" | "component" | "amendment" | "conflict" | "duplicate" | "related" | "incomplete";
  comparisons: {candidate_id: number; document_id: number; href: string; value: number | null; unit: string | null; review_status: string | null}[];
};
type FilingSource = {accession: string; form: string; filed: string; end: string; url: string};
export type SourceChecks = {
  filings: null | {
    latest: FilingSource; previous: FilingSource; unchanged: number; held: string[];
    changes: {basis: "annual" | "revision"; metric: string; concept: string; unit: string;
      previous: number; latest: number; delta: number; previous_end: string; latest_end: string}[];
  };
  company_id: number; fingerprint: string; checked_at: string; items: CandidateCheck[]; matched_count: number; exception_count: number; claim_type: "Calculation";
};
const reviewBatchUrl = (companyId: number) => `/api/companies/${companyId}/financial-statements/review-batch`;
export const checkCandidateSources = (companyId: number) => fetchApi<SourceChecks>(reviewBatchUrl(companyId));
export function confirmCandidateSources(companyId: number, fingerprint: string, candidateIds: number[]) {
  return postApi<FinancialExtractionCandidate[]>(reviewBatchUrl(companyId), {fingerprint, candidate_ids: candidateIds});
}

export type BatchPreview = {
  company_id: number; fingerprint: string; candidate_ids: number[]; checked_at: string; expires_at: string;
  remaining_matches: number; exception_counts: Record<string, number>; action: "review_without_promotion";
  samples: {candidate_id: number; href: string; metric: string | null; value: number | null; unit: string | null; fiscal_year: number | null}[];
};

export function previewCandidateSources(companyId: number, fingerprint: string, candidateIds: number[]) {
  return postApi<BatchPreview>(reviewBatchUrl(companyId) + "/preview", {fingerprint, candidate_ids: candidateIds});
}
