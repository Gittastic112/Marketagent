/** Public-source queue. Provider calls run in the local worker, not a page request. */
import { fetchApi, postApi } from "./transport.ts";
import type { FredRevisionReview } from "./operations.ts";

export type FilingPassageSearch = {
  version: string; scope: string; status: "candidates_found" | "no_match" | "not_available";
  documents_requested: number; documents_scanned: number; truncated: boolean;
  passages: Array<{document_id: number; href: string; publication_date: string; metric_labels: string[]; quote: string;
    annual_range?: { metric: string; lower: number; upper: number; unit: string; target_year: number;
      condition: string | null; approximate: boolean; claim_type: "Source Summary" } | null;
    start: number; end: number; cleaned_text_sha256: string; review_status: "needs_review"}>;
};

export type ValuationRefreshRun = {
  id: number;
  company_id: number | null;
  status: string;
  started_at: string;
  finished_at: string | null;
  scheduled_for: string | null;
  retry_of?: number | null;
  retry_steps?: string[];
  automatic_retries?: number;
  automatic_retry_at?: string | null;
  automatic_retry_steps?: string[];
  recovered_attempts?: {company_id: number | null; name: string; error_code: string; run_id: number | null}[];
  steps: Array<{ name: string; status: string; company_id?: number; run_id?: number; warnings?: string[];
    fetched_count?: number; created_count?: number; skipped_duplicate_count?: number; completed_text_count?: number;
    guidance_passages?: FilingPassageSearch; revision_review?: FredRevisionReview | null }>;
  warnings: string[];
  draft_ids: number[];
};

export type ValuationRefreshStatus = {
  enabled: boolean;
  timezone: string;
  local_time: string;
  next_scheduled_at: string | null;
  schedule_gaps?: string[];
  latest_run: ValuationRefreshRun | null;
  policy: string;
  runtime_requirement: string;
};

export function fetchValuationRefreshStatus(companyId: number) {
  return fetchApi<ValuationRefreshStatus>(`/companies/${companyId}/valuation-source-refresh`);
}

export function queueValuationSourceRefresh(companyId: number, retryRunId?: number) {
  const query = retryRunId == null ? "" : `?retry_run_id=${retryRunId}`;
  return postApi<ValuationRefreshRun>(`/companies/${companyId}/valuation-source-refresh${query}`, {});
}

export function fetchValuationRefreshRun(runId: number) {
  return fetchApi<ValuationRefreshRun>(`/valuation-source-refresh/${runId}`);
}

export function cancelValuationSourceRefresh(runId: number) {
  return postApi<ValuationRefreshRun>(`/valuation-source-refresh/${runId}/cancel`, {});
}
