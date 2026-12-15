import type { FinancialExtractionCandidate, SourceFactRevision } from "./financials.ts";
import { fetchApi } from "./transport.ts";
import type { components } from "./generated/adapters.ts";

type FinancialPeriodHistory = components["schemas"]["FinancialPeriodHistoryPage"];
export function getFilingPeriodHistory(companyId: number, publicOn: string, recordedAsOf: string, beforeId?: number) {
  const query = new URLSearchParams({ limit: "25" });
  if (publicOn) query.set("public_on", publicOn);
  if (recordedAsOf) query.set("recorded_as_of", recordedAsOf);
  if (beforeId) query.set("before_id", String(beforeId));
  return fetchApi<FinancialPeriodHistory>(`/api/companies/${companyId}/financial-period-history?${query}`);
}

export type HistoryCursor = {as_of: string; before_id?: number; before_end?: string};
type HistoryPage = {
  items: SourceFactRevision[];
  candidates: FinancialExtractionCandidate[];
  total: number;
  as_of: string;
  next_before_id: number | null;
  next_before_end: string | null;
};

export async function getReviewedHistory(companyId: number, cursor?: HistoryCursor): Promise<HistoryPage> {
  const query = new URLSearchParams();
  if (cursor) query.set("as_of", cursor.as_of);
  if (cursor?.before_id && cursor.before_end) {
    query.set("before_id", String(cursor.before_id));
    query.set("before_end", cursor.before_end);
  }
  const result = await fetchApi<HistoryPage>(`/companies/${companyId}/source-facts/history?${query}`);
  if (result.items.some(row => row.company_id !== companyId) ||
      result.candidates.some(row => row.company_id !== companyId) ||
      (cursor && result.as_of !== cursor.as_of)) throw new Error("The requested history changed. Restart history.");
  return result;
}
