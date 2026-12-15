import { postApi } from "./transport.ts";

export type RelevanceDecision={rating:string|null;rated_at:string|null};
export type RankingComparison={
  id:number;cutoff:string;expires:string;remaining:number;
  items:(RelevanceDecision & {id:number;title:string;ticker:string;href:string;judged:boolean})[];
};
export type AttentionEvaluation={
  assisted?:number;sparse?:number;corrections?:Record<string,{changed:number;reviewed:number}>;
  comparisons?:RankingComparison[];invalidated?:number;useful?:number;not_useful?:number;
  needed?:{days:number;events:number;useful:number;not_useful:number};
  days:number;judged:number;incomplete:number;missing:number;protected_misses:number;reason:string;
  trained:boolean;can_enable:boolean;fitting_count:number;cutoff:string;feature_version:string;
  averages:Record<string,number|null>; bounds:Record<string,{lower:number|null;upper:number|null;mean:number}|null>;
  current_miss_ids?:number[];miss_ids:number[];
};
export type DisplayReceipt={id:number;review_id:number|null;sample:number[];comparisons:RankingComparison[]};
export const recordRelevance=(payload:Record<string,unknown>)=>postApi<DisplayReceipt>("/daily-brief/relevance",payload);
