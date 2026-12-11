import { fetchApi } from "./transport.ts";
import type { components } from "./generated/adapters.ts";

export type MarketEvidence = components["schemas"]["MarketEvidenceRead"];

export function getMarketEvidence(mic: string, ticker: string, start: string, end: string, knownOn: string) {
  const query = new URLSearchParams({mic, ticker, start_date:start, end_date:end, known_on:knownOn});
  return fetchApi<MarketEvidence>(`/api/data-adapters/market-evidence?${query}`);
}
