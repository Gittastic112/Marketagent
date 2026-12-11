import { fetchApi, postApi, putApi } from "./transport.ts";
import type { components } from "./generated/adapters.ts";

type Schemas = components["schemas"];
export type TranscriptResearch = Schemas["TranscriptResearchRead"];

function path(companyId: number) {
  return `/api/companies/${companyId}/source-adapters/transcript-research`;
}

export function getTranscriptResearch(companyId: number, before: string) {
  const query = before ? "?" + new URLSearchParams({published_before:before}) : "";
  return fetchApi<TranscriptResearch>(path(companyId) + query);
}

export function collectTranscriptEditions(companyId: number, request: Schemas["TranscriptPoll"]) {
  return postApi<Schemas["SourceAdapterResult"]>(path(companyId), request);
}

export function reviewTranscriptSegment(companyId: number, request: Schemas["TranscriptReviewInput"]) {
  return postApi<Schemas["TranscriptReviewRead"]>(path(companyId) + "/reviews", request);
}

export function scheduleTranscriptPoll(companyId: number, request: Schemas["TranscriptScheduleInput"]) {
  return putApi<Schemas["TranscriptScheduleRead"]>(path(companyId) + "/schedule", request);
}
