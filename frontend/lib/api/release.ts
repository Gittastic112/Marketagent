import {ApiError} from "./contract.ts";
import {fetchApi} from "./transport.ts";

export const release="laptop-20261215.1";
export const migration="ak11workspace";
type Worker={role:string;last_seen:string|null;release:string|null;status:string};
export type RuntimeJob={id:number;company_id:number|null;source:string;state:string;deadline:string;last_success:string|null;
  remaining:number;lease:string|null;retry:string[];failed:number;next_attempt?:string|null};
export type RevisionHolds={total:number;pending:number;rows:{
  id:number;series:string;finished:string;pending:number;unavailable:number;evidence_state:string;later_success:string|null
}[]};
export type ReleaseProbe={recovery?:RevisionHolds;ready:boolean;schema:boolean;checked_at:string;release:string;head:string;workers:Worker[];
  support_id:string|null;elapsed_ms:number;saved:{model:number;company:number}|null;jobs:RuntimeJob[];brief_schedule:string};
export type ReleaseResult={state:string;duration:number;payload:ReleaseProbe|null;support:string;saved:boolean};

export async function checkRelease():Promise<ReleaseResult>{
  const start=performance.now();
  const elapsed=()=>Math.round(performance.now()-start);
  let support=crypto.randomUUID().toString();
  try {
    const report=await fetchApi<ReleaseProbe>("/operations/release");
    if(report?.support_id && /^[a-f0-9-]{36}$/i.test(report.support_id))support=report.support_id;
    if(report?.release!==release||report?.head!==migration||!Array.isArray(report.workers)){
      return {state:"Release mismatch",duration:elapsed(),payload:null,support,saved:false};
    }
    let saved=false;
    if(report.saved){
      const item=await fetchApi<{id:number;company_id:number}>("/valuation-models/"+report.saved.model);
      saved=item.id===report.saved.model&&item.company_id===report.saved.company;
    }
    const compatible=["daily-brief","valuation-source"].every(role=>report.workers.some(w=>
      w.role===role&&w.release===release&&w.status==="current"));
    const state=!report.schema?"Schema blocked":!saved?"Saved item unavailable":
      !compatible||!report.ready?"Worker check required":"Signed-in checks passed";
    return {state,duration:elapsed(),payload:report,support,saved};
  } catch(error) {
    const status=error instanceof ApiError?error.status:0;
    const state=status===401||status===403?"Sign in again":status===404?"Route or item unavailable":"API unavailable";
    return {state,duration:elapsed(),payload:null,support,saved:false};
  }
}

export function diagnostic(result:ReleaseResult) {
  const p=result.payload;
  return {format:1,release,migration,state:result.state,support:result.support,duration_ms:result.duration,
    checked_at:p?.checked_at??null,saved_read:result.saved,schema:p?.schema??false,
    workers:p?.workers.map(w=>({role:w.role==="daily-brief"?"daily-brief":"valuation-source",
      compatible:w.release===release,recent:w.status==="current"}))??[],
    pending_revisions:Number.isSafeInteger(p?.recovery?.pending)?p?.recovery?.pending:null,
    waiting_retries:p?.jobs.filter(j=>j.state==="waiting_retry").length??null,
    incomplete_jobs:p?.jobs.filter(j=>!["completed","cancelled","stale","no_data"].includes(j.state)).length??null};
}

export const recoveryGroups = `companies company_research_lists dcf_assumption_sets dcf_outputs document_assets
financial_extraction_candidates financial_metrics financial_statement_periods portfolio_cash_balances
portfolio_holdings portfolios portfolio_snapshots portfolio_transactions raw_documents thesis_assumptions
thesis_notes valuation_models`.split(/\s+/);
const phases=["preflight","writers_stopped","api_replaced","frontend_replaced","workers_started","verified"];

export function parseRecovery(input:unknown) {
  if(!input||typeof input!=="object")throw Error();
  const report=input as Record<string,unknown>;
  const {state,groups,seconds,through}=report;
  const steps=report.steps??[];
  const issues=report.unexpected??[];
  if(typeof state!=="string"||!["candidate","interrupted","blocked","verified"].includes(state)||
    !Array.isArray(steps)||steps.some((step,i)=>step!==phases[i])||!Array.isArray(issues)||
    !groups||typeof groups!=="object"||Array.isArray(groups))throw Error();
  // Only keep known domain names and numbers. Raw diagnostic fields never reach the export.
  const records=Object.entries(groups).map(([label,row]):[string,number,boolean]=>{
    if(!recoveryGroups.includes(label)||!row||!Number.isSafeInteger(row.rows)||row.rows<0||typeof row.match!=="boolean")throw Error();
    return [label,row.rows,row.match];
  });
  const stageOnly=!records.length&&steps.length>0&&steps.length<phases.length&&
    state===(steps.length===1?"candidate":"interrupted");
  if(!stageOnly&&records.length!==recoveryGroups.length)throw Error();
  const elapsed=typeof seconds==="number"&&Number.isFinite(seconds)&&seconds>=0&&seconds<86400?seconds:null;
  const date=typeof through==="string"&&Number.isFinite(Date.parse(through))?new Date(through).toISOString():null;
  const blocked=issues.length>0||records.some(row=>!row[2])||
    (state==="verified"&&(steps.length!==phases.length||!date||elapsed===null));
  return {state:blocked?"blocked":state,groups:records,seconds:elapsed,through:date,
    steps:phases.slice(0,steps.length),issues:issues.length};
}
