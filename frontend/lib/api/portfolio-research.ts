import type {components} from "./generated/adapters.ts";
import type {Portfolio} from "./portfolio.ts";
import type {ResearchRun} from "./research-lab.ts";
import {fetchApi, postApi} from "./transport.ts";

type Schemas = components["schemas"];
export type PortfolioResearchInputs = Schemas["PortfolioResearchInputs"];
export type PortfolioHistoryRun = Schemas["PortfolioHistoryRunRequest"];

export const getResearchPortfolios = () => fetchApi<Portfolio[]>("/portfolios");

export function getPortfolioResearchInputs(id:number, start:string, end:string, knownAt:string) {
  const query = new URLSearchParams({start_date:start,end_date:end,known_at:knownAt});
  return fetchApi<PortfolioResearchInputs>(`/portfolios/${id}/research-inputs?${query}`);
}

export function savePortfolioHistoryRun(id:number, request:PortfolioHistoryRun) {
  return postApi<ResearchRun>(`/api/research-lab/portfolio-history/${id}/runs`, request);
}
