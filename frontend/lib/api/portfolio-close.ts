import { fetchApi, postApi } from "./transport.ts";

export type BenchmarkSeries = {
  company_id:number; ticker:string; currency:string; name:string; primary_exchange:string|null;
  provider_name:string; provider_symbol:string|null; first:string; last:string; mock:boolean; observations:number;
};
export const benchmarkSeries = (id:number,ticker:string) =>
  fetchApi<{series:BenchmarkSeries[];truncated:boolean}>("/portfolios/"+id+"/benchmark-series?ticker="+encodeURIComponent(ticker));

export type PriceConflict = {
  count:number; spread:string; position_spread:string; first_seen:string; same_display_price:boolean;
  quotes:{
    price_id:number; price:string; status:string; provider:string; price_type:string;
    source:string|null; run_id:number|null; mock:boolean; source_time:string|null;
    observed:string; ingested:string; available:string;
  }[];
};
export type SessionLine = {
  conflict?:PriceConflict;
  company_id:number;ticker:string;currency:string;status:string;value:number|null;quantity:string;
  price_id:number|null;price:string|null;source?:string|null;as_of?:string;session_close:string|null;provider:string|null;
  source_time:string|null;observed:string|null;ingested?:string;lag_days:number|null;price_type?:string;fx_id:number|null;
  model_id:number|null;claim_id:number|null;modeled_effect:number|null;exclusion:string|null;
};
export type SessionClose = {
  replay_cutoff?:string|null;
  session:string;cutoff:string;mock:boolean;status:string;currency:string;total:number|null;original_total:number|null;
  fingerprint:string;blockers:string[];lines:SessionLine[];cash:number|null;market:number|null;opening_date:string|null;
  history:{id:number;reason:string;total:number;status:string;created:string;supersedes:number|null;sources:number[]}[];
  waterfall:Record<string,number>|null;gaps:string[];saved_id:number|null;
  flows:{id:number;date:string;kind:string;currency:string;amount:number;ticker:string;quantity:string;fees:string}[];
  benchmark:{
    listing?:{company_id:number|null;provider:string;symbol:string|null;currency:string;effective:string;
      selected_at:string;retrospective:boolean};
    marks?:{date:string;status:string;price_id:number|null;price:string|null;source?:string|null;
      source_time?:string|null;observed?:string|null;price_type?:string;adjustment:string|null;mock?:boolean}[];
    ticker:string|null;basis:string;return_pct:number|null;portfolio_pct:number|null;difference_pp:number|null;reason:string};
  scenario:{covered_pct:number|null;covered:number;uncovered:number|null;effect:number|null};
};
export function closeHref(id:number, session:string, basis:string, cutoff?:string) {
  const params=new URLSearchParams({tab:"close",session,basis});
  // The service supplies a whole UTC minute. Keep the form value independent of the laptop time zone.
  if(cutoff) params.set("cutoff",new Date(cutoff).toISOString().slice(0,16));
  return "/portfolio/"+id+"?"+params.toString();
}
export const saveClose = (id:number,report:SessionClose,reason:string) => postApi<{id:number}>(
  "/portfolios/"+id+"/close",{session:report.session,cutoff:report.cutoff,basis:report.benchmark.basis,
    fingerprint:report.fingerprint,reason});

export function closeSource(url?:string|null) {
  if (!url) return null;
  try {
    const source=new URL(url);
    return source.protocol==="https:" && !source.username && !source.password ? source.href : null;
  } catch { return null; }
}
