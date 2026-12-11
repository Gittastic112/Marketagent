import { fetchApi, patchApi, postApi, putApi } from "./transport.ts";
import type { components } from "./generated/adapters.ts";

type Schemas = components["schemas"];
export type ResearchList = Schemas["ResearchListRead"];
export type ResearchListPage = Schemas["ResearchListPage"];
const base = "/api/research-lists";

export function researchLists(archived: boolean, offset = 0) {
  return fetchApi<ResearchListPage>(base + "?" + new URLSearchParams({archived: String(archived), offset: String(offset)}));
}

export function readResearchList(id: number) {
  return fetchApi<ResearchList>(base + "/" + id);
}

export function saveResearchList(list: {id: number | null; version: number; name: string; companyIds: number[]}) {
  const payload = {name: list.name, company_ids: list.companyIds};
  return list.id === null
    ? postApi<ResearchList>(base, payload)
    : putApi<ResearchList>(base + "/" + list.id, {...payload, expected_version: list.version});
}

export function archiveResearchList(list: ResearchList, archived: boolean) {
  return patchApi<ResearchList>(base + "/" + list.id + "/archive", {archived, expected_version: list.version});
}
