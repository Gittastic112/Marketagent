import type { DcfAssumptionSet, DiagnosticWarning } from "./valuation";
import { fetchApi, postApi } from "./transport.ts";

export type PerShareBridge = {
  drivers:{field:string;revision_id:number;change:number}[]; total:number; interaction:number;
  wacc_start:number|null; wacc_terminal:number|null; tax_rate:number|null;
};
export type ValuationPreview = {
  bridge?:PerShareBridge|null;
  financial_scenario?: import("./dated-inputs.ts").FinancialScenarioComparison | null;
  model_id: number; base_assumption_set_id: number | null; base_assumption_set_updated_at: string | null;
  valuation_date: string | null; preview_hash: string; ready: boolean; missing_fields: string[];
  changes: { field: string; previous: unknown; proposed: unknown }[];
  previous_output: Record<string, number | null> | null; proposed_output: Record<string, number | null> | null;
  diagnostics: DiagnosticWarning[]; currency: string | null; limitations: string[];
};
export type ValuationVersionReceipt = {
  bridge?:PerShareBridge|null;
  financial_scenario?: import("./dated-inputs.ts").FinancialScenarioComparison | null;
  draft_id?: number | null; sources?: import("./first-valuation.ts").DraftBinding[] | null;
  assumption_set_id: number; previous_assumption_set_id: number | null; valuation_date: string | null;
  reason: string | null; saved_at: string; preview_hash: string | null;
};
export const previewValuationVersion = (modelId: number, payload: Record<string, unknown>) =>
  postApi<ValuationPreview>(`/valuation-models/${modelId}/assumptions/preview`, payload);
export const saveReviewedValuationVersion = (modelId: number, payload: Record<string, unknown>) =>
  postApi<DcfAssumptionSet>(`/valuation-models/${modelId}/assumptions`, payload);

export type FinancialImpact = {
  model_id: number; assumption_set_id: number | null; as_of: string; currency: string | null;
  status: string; notes: string[]; saved: number | null; proposed: number | null; per_share_change: number | null;
  inputs: {field: string; saved: number; proposed: number; revision_id: number; href: string; end: string;
    published: string; claim_type: string}[];
};

export type InputReview = {
  open_count:number;
  comparisons:{scope:string; saved:number|null; amount:number|null; prior:number|null;
    difference:number|null; movement:number|null; fact_ids:string[]; prior_ids:string[]; missing:string[]}[];
  model_id:number; company_id:number; base_id:number; updated_at:string; as_of:string; currency:string;
  fields:{field:string; saved:number|null; proposed:number|null; eligible:boolean; reason:string; href:string|null;
    revision_id:number|null; end:string|null; published:string|null; claim_type:string|null}[];
  proof:{document_id:number; context_id:string; entity:string; accession:string; instant:string;
    url:string; href:string; sha256:string; concept:string; policy:string; fact_id:string; amount:number; unit:string}|null;
  facts:{concept:string; instant:string; amount:number; unit:string; fact_id:string}[];
  debt:{policy:string;included:string[];excluded:string[];missing:string[]; amount:number|null;operating_leases:number|null;residual:number|null;reason:string};
  trade:{policy:string;included:string[];opening:number|null;closing:number|null;opening_date:string|null;closing_date:string|null;
    change:number|null;cash_effect:number|null;reason:string};
  checklist:{year:number;metric:string;status:string;action:string;href:string|null}[];
  truncated:boolean;
};
export const getInputReview = (model:number) => fetchApi<InputReview>("/valuation-models/"+model+"/input-review");
