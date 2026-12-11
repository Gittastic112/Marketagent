import { fetchApi } from "./transport.ts";

export type ValuationMemoEdition = { ai_output_id: number; assumption_set_id: number; generated_at: string; is_mock: boolean };
type ValuationMemoHistory = { editions: ValuationMemoEdition[]; next_before_id: number | null };

export function fetchValuationMemoHistory(valuationId: number, scenario: string, beforeId?: number) {
  const suffix = beforeId === undefined ? "" : `?before_id=${beforeId}`;
  return fetchApi<ValuationMemoHistory>(`/valuation/${valuationId}/scenarios/${encodeURIComponent(scenario)}/ai/memo/history${suffix}`);
}
