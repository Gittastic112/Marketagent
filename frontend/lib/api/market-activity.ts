import {postApi} from "./transport.ts";

export type MarketActivity = {
  as_of: string;
  groups: {
    market: string; currency: string; dates: string[]; stale: boolean;
    covered: number; eligible: number; advances: number; declines: number; unchanged: number;
    volume_covered: number; share_volume: number | null; turnover_proxy: number | null;
    evidence: {
      ticker: string; company_id: number; provider: string; price_ids: number[]; prices: number[];
      observed_at: string; volume: number | null; volume_timestamp: string | null;
    }[];
  }[];
};

export type ActivityPreview = {
  as_of: string; source: string; put_call_ratio: number | null; relative_volume: number | null;
  net_breadth_pct: number | null; spread_bps: number | null;
};

export function previewActivity(payload: Record<string, string | number>) {
  return postApi<ActivityPreview>("/market-regime/activity/preview", payload);
}
