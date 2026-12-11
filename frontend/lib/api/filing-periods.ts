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
