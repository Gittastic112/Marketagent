import {fetchApi,postApi} from "./transport.ts";
import type {EvaluationRun} from "./evaluation.ts";

export type AiEvaluationCase = {
  case_id:string; origin:string; category:string; expected:string; actual:string; passed:boolean;
  explanation:string; input_sha256?:string|null; output_sha256?:string|null;
};
export type AiEvaluationSuite = {
  suite_version:string; prompt_version:string; suite_sha256:string; case_counts:Record<string,number>; limitations:string[];
};
export type AiEvaluationReport = {
  suite_version:string; prompt_version:string; suite_sha256:string; report_sha256:string;
  counts:{total:number;passed:number;failed:number;by_origin:Record<string,{total:number;passed:number;failed:number}>}; cases:AiEvaluationCase[]; limitations:string[];
};
export type AiEvaluationRun = {
  id:number; run_name:string; evaluation_type:string; status:string;
  created_at:string; completed_at:string|null; report_json:AiEvaluationReport|null;
};
export const getBriefEvaluationSuite = () => fetchApi<AiEvaluationSuite>("/evaluations/ai/brief-source");
export const getEvaluationHistory = () => fetchApi<(EvaluationRun | AiEvaluationRun)[]>("/evaluations/runs");
export const runBriefEvaluation = (suite:string) => postApi<AiEvaluationRun>("/evaluations/ai/brief-source/runs",{expected_suite_sha256:suite});
