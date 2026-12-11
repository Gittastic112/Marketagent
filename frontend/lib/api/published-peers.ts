import { fetchApiResponse } from "./transport.ts";

export interface PublishedPeerRow {
  symbol: string;
  name: string;
  share_class: string;
  mic: string;
  multiple: number | null;
  reasons: string[];
  earnings: Array<{ value: string; period_start: string; period_end: string; published_on: string; currency: string; url: string; locator: string }>;
  closes: Array<{ value: string; source_time: string; url: string; id?: number }>;
}

export interface PublishedPeerComparisonResult {
  claim_type: "Calculation";
  model_id: number;
  assumption_set_id: number;
  valuation_date: string | null;
  saved_at: string | null;
  status: "held" | "available";
  target: PublishedPeerRow | null;
  peers: PublishedPeerRow[];
  median_pe: number | null;
  eligible_count: number;
  required_count: number;
  period_start: string | null;
  period_end: string | null;
  reasons: string[];
  selection: string;
  reviewed_at: string;
  source_sha256: string;
  input_sha256: string;
}

export function getPublishedPeerComparison(modelId: number, assumptionSetId: number) {
  return fetchApiResponse<PublishedPeerComparisonResult>(
    `/api/valuation/relative/saved-models/${modelId}/published-peers?assumption_set_id=${assumptionSetId}`,
  );
}
