import {fetchApi,postApi} from "./transport.ts";
import type {Citation, Model} from "./workspace.ts";

export type Listing={id:number;name:string;ticker:string;market:string;primary_exchange:string|null;currency:string|null};
export type Idea={reopen?:string;id:string;question:string;revision:number;company_id:number|null;portfolio_id:number|null;
  observed_on:string;listing:Listing|null;ownership:string;evidence_state:string;choice:string;
  due:string|null;due_now:boolean;next_test:string|null;reason:string|null};
export type Catalog={items:Idea[];today:string;companies:Listing[];portfolios:{id:number;name:string}[]};
export type Snapshot=Record<string,unknown>&{kind:string;question?:string;choice?:string;reason?:string;
  next_test?:string;due?:string;gaps?:string;alternative?:string;citations?:(Citation&{side:string;edition:string})[];
  model?:Model|null;cutoff?:string};
export type Entry=Snapshot&{revision:number;recorded:string};
export type Capital={book:number;currency:string;as_of?:string;total?:string;cash?:string;hold:string|null;
  lines:{company_id:number;ticker:string;market_value_base:number}[];
  policy:{name:string;effective:string;horizon:number|null;benchmark:string|null;minimum_cash:number|null;max_weight:number|null}|null};
export type CaseCheck={watch:number;claim:number;scope:string;end:string;direction:string;threshold:number;status:string;
  observations:{key:string;claim:string;edition:string;published:string;observed:string;value:string;state:string}[];
  blocked:string[];changed:{key:string}[];attention:boolean;coverage:{mode:string;last_success:string|null;latest:string|null;stale:boolean};
  external_event?:{status:string};checked_on:string;next_check:string};
type Actual={key:string;published:string;value:string;claim:string};
export type Scores={count:number;better:number;inside:number;intervals:number;rows:{
  metric:string;unit:string;target:number;claim:number;end?:string;horizon?:number;hold?:string;first?:Actual;latest?:Actual;
  absolute_error?:number;baseline_error?:number;covered?:boolean;error?:number}[]};
export type CaseFile=Idea&{scores:Scores;checks:CaseCheck[];capital:Capital|null;claim_changes:{revision:number;keys:string[]}[];history:Entry[];current:{listing:Listing|null;portfolio:{name:string;base_currency:string}|null}};
export type Action=Record<string,unknown>&{kind:string};
export type Receipt={details:Snapshot;fingerprint:string};
export const createIdea=(data:Record<string,unknown>)=>postApi<CaseFile>("/cases",data);
export const previewEdit=(item:Idea,action:Action)=>postApi<Receipt>("/cases/"+item.id+"/preview",{revision:item.revision,action});
export const saveEdit=(item:Idea,action:Action,fingerprint:string,request_id:string)=>
  postApi<CaseFile>("/cases/"+item.id+"/confirm",{revision:item.revision,action,fingerprint,request_id});

export type ReviewRow={id:number;metric:string;year:number|null;unit:string|null;value:string|null;missing:string[];
  status:string;claims:number[];versions:number[];reason:string;changes:string[];kind:string;consequence:string;
  previous:{id:number;decision:string;reason:string;sequence:number}|null};
export const getCaseReview=(id:string)=>fetchApi<{rows:ReviewRow[];counts:Record<string,number>;policy:string}>("/cases/"+id+"/financials");

export const getCasePrice=(key:string)=>fetchApi<{price_id?:number;price?:string;status:string;ticker?:string;currency?:string;as_of?:string}>("/cases/"+key+"/price");

export type MemoFile={case_id:string;decision:Entry;attached:Entry[];changed_since:string[];
  current_checks:Record<string,{key:string;status:string;exportable:boolean}>};
export const getMemo=(key:string,revision:number)=>fetchApi<MemoFile>("/cases/"+key+"/decisions/"+revision+"/export");
