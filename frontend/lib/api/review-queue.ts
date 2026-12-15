import { fetchApi, postApi } from "./transport.ts";

export type ReviewView = "decisions" | "records";
export type ReviewGroup = {
  group_id: string; kind: string; count: number; members: ReviewQueue["items"];
  severity: "critical" | "review" | "routine"; reasons: string[]; related_versions: number[];
  deferred_until: string | null; deferred_reason: string | null; source_status: string;
};
export type MatchBatch = {
  company_id: number; ticker: string | null; count: number; components: number;
  candidate_ids: number[]; preview_token: string; page: number; group_id: string;
};
export type ReviewQueue = {
  match_batches?: MatchBatch[];
  view?: ReviewView | null; cursor?: string | null; groups?: ReviewGroup[]; group_total?: number | null; policy_version?: string | null;
  activity_version?: number; position?: {group_id: string; page: number} | null;
  critical_count?: number; critical_pages?: number[]; conflict_count?: number;
  gaps?: string[]; source_status?: string | null; skipped_run_ids?: number[];
  captured_at: string; portfolio_id: number | null;
  items: { identity: string; domain: string; record_id: number; company_id: number | null; ticker: string | null;
    title: string; reason: string; state: string; relevant_at: string; href: string; action: string;
    permission_scope: "owned" | "shared_source"; severity_basis: string }[];
  page: number; domain: string | null; domain_counts: Record<string, number>; has_next: boolean;
  counts: Record<string, number>; total: number; returned: number; limit: number; truncated: boolean;
  basis: string; limitations: string[];
};
export const getReviewQueue = () => fetchApi<ReviewQueue>("/review-queue");

export type ReviewContext = {
  cursor: string; view: ReviewView; expected_version: number; state: string | null;
  portfolio_id: number | null; domain: string | null; limit: number; page: number;
};
export function saveReviewActivity(data: ReviewContext & {group_id: string; action: "position" | "defer" | "resume";
  reason?: string; hours?: number}) {
  return postApi<{version:number;group_id:string}>("/review-queue/activity", data);
}
