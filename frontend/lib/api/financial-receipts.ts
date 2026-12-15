import { fetchApi, postApi } from "./transport.ts";

export type EvidenceFact = {
  id: number; document_id: number; metric: string; year: number | null; statement: string;
  fields: Record<string,unknown>; value: string | null; reported_unit: string | null;
  normalized: string | null; decimals: number | string | null; missing: string[];
  form: string | null; filed: string | null; accession: string | null; key: string | null; href: string;
  review_status: string; source_hash: string | null; locator_hash: string;
};
export type Receipt = {
  id: number; supersedes_id: number | null; sequence:number; created_at:string; decision:string;
  reason:string; reviewer:string; policy:string; fact:EvidenceFact; replacement_id:number | null;
};
export interface EvidenceItem extends EvidenceFact {
  next_review:"history" | "batch" | "inspect" | "recheck" | "checked" | "open";
  changes:string[];
  status:string; kind:string; fingerprint:string; related_versions:number[]; reason:string; history:Receipt[];
  comparisons:{candidate_id:number; status:string; differences:string[]}[];
  source_revision:{revision:number; observed_at:string; superseded_at:string | null} | null;
}
export type EvidenceReport = {
  policy:string; checked_at:string; company_id:number; counts:Record<string,number>; items:EvidenceItem[];
  checks:{code:string; formula:string; year:number|null; accession:string|null; contributors:number[];
    missing:string[]; duplicates:string[]; actual:string|null; expected:string|null; residual:string|null;
    tolerance:string|null; unit:string|null; status:string}[];
};
const url = (id:number) => "/api/companies/"+id+"/financial-statements/evidence-review";
export const loadEvidenceReport = (id:number) => fetchApi<EvidenceReport>(url(id));
export const recordEvidenceDecision = (id:number, data:{
  decision:"retain"|"propose"|"unresolved"|"reopen"; reason:string; candidate_id:number;
  fingerprint:string; replacement_id?:number;
}) => postApi<Receipt>(url(id),data);
