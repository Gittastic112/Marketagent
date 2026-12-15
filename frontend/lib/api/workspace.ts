import { fetchApi, postApi } from "./transport.ts";

export type Citation = {
  key:string; group?:number; metric?:string;period?:string;unit?:string; title:string; type:string; document:string; published:string|null; observed:string;
  claim:string; certainty:string; review:string; locator:string; href:string|null; available:boolean;
  missing:string[]; exportable:boolean; page:number|null; fingerprint:string; excerpt?:string;
  change?:{prior:string; title:string; status:string};
};
export type InputRow = {
  field:string; unit:string; old_unit:string|null; current:unknown; previous:unknown; changed:boolean;
};
export type Version = {id:number; model:number; scenario:string; saved:string};
export type Model = Version & {previous:number|null; stale:boolean; missing:string[]; rows:InputRow[]};
export type Basis = {
  company_id:number; ticker:string; on:string; model:Model|null;
  portfolio:{id:number;positions:{quantity:string;currency:string;date:string}[]}|null;
};
export type SavedRef = {id:number;on:string;saved:string;next_test:string;
  changes:{reason:string;key:string|null}[]};
export type Workspace = Basis & {
  preferred_source?:string|null;
  evidence:Citation[]; truncated:boolean; versions:Version[]; notes:SavedRef[]; display_key:string; inputs:string;
  assumptions:{id:number;description:string;note:number}[];
};
export type Judgment = {choice:"keep"|"revise";assumption:string;judgment:string;implication:string;next_test:string};
export type Note = Basis & Judgment & {
  id?:number; saved?:string; citations:Citation[]; fingerprint:string; exportable:boolean;
};
export type Context = {on:string; version:number|null; portfolio_id:number|null};
export type Draft = Context & Judgment & {source:string;contrary:string|null};
type Confirm = Draft & {fingerprint:string;request_id:string};
export type Trial = Context & {request_id:string;consent:true;mode:string;task:string;outcome:string;
  elapsed_ms:number;first_issue_ms?:number|null;interruptions?:number;repeated_decisions?:number;defect:string;misses:number;inputs:string};
export type Study = {
  personal_days:number; days_left:number;untried:string[];
  by_mode:Record<string,{attempts:number;completed:number;blocked:number;misses:number;
    first_issue_count:number;interruptions:number;repeated_decisions:number}>;
  sessions:(Omit<Trial,"request_id"> & {id:number;saved:string})[];
};

export const contextOf = (w:Workspace):Context=>({on:w.on,version:w.model?.id??null,portfolio_id:w.portfolio?.id??null});
export const getSource = (company:number,key:string,on?:string)=>fetchApi<Citation>(
  "/workspace/"+company+"/source/"+encodeURIComponent(key)+(on?"?on="+encodeURIComponent(on):""));
export const previewNote = (company:number,data:Draft)=>postApi<Note>("/workspace/"+company+"/preview",data);
export const saveNote = (company:number,data:Confirm)=>postApi<Note>("/workspace/"+company+"/notes",data);
export const readNote = (company:number,id:number)=>fetchApi<Note>("/workspace/"+company+"/notes/"+id);
export const exportNote = (company:number,id:number)=>fetchApi<{csv:string}>("/workspace/"+company+"/notes/"+id+"/csv");
export const loadStudy = ()=>fetchApi<Study>("/workspace/sessions");
export const recordTrial = (company:number,data:Trial)=>postApi<Study>("/workspace/"+company+"/sessions",data);
