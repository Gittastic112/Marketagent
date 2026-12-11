import { fetchApi, postApi } from "./transport.ts";
import type { components } from "./generated/adapters.ts";

export type IdentityJob = components["schemas"]["SourceJobRead"];
export type JobSummary = components["schemas"]["SourceJobSummary"];
const root = "/api/data-adapters/jobs";
export const listIdentityJobs = () => fetchApi<JobSummary[]>(root);
export const getSourceWorkerStatus = () => fetchApi<components["schemas"]["SourceWorkerStatus"]>(`${root}/worker-status`);
export const getIdentityJob = (id: number) => fetchApi<IdentityJob>(`${root}/${id}`);
export const submitIdentityJob = (symbol: string, mic: string, key: string) => postApi<IdentityJob>(`${root}/openfigi`, {
  idempotency_key: key, request: { id_type: "TICKER", id_value: symbol, ...(mic && { mic_code: mic }) },
});
export const cancelIdentityJob = (id: number) => postApi<IdentityJob>(`${root}/${id}/cancel`, {});
