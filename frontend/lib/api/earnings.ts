import { fetchApi, postApi } from "./transport.ts";

export type FilingReceipt = {
  id:number; run_id:number|null; form:string; kind:string; url:string; filed:string; release:string|null;
  accepted:string|null; seen:string; accession:string; digest:string; part:string; period:string|null;
  figures:Record<string,number>; issue:string|null; missing?:string[]; withdrawn:boolean;
  reprocessed_from?:number; reprocessed_by?:number; same_fields_as?:number;
};
export type EarningsChange = {
  period:string; figures:Record<string,number>; status:string; changes:Record<string,number>; ids:number[]; withdrawn:boolean;
};
export type Claim = {action:string;reason:string;rule:{
  metric:string;threshold:number;direction:string;window:number;requirement:string;expires:string;
}};
export type EarningsDraft = {
  id:number;cutoff:string;events:EarningsChange[];unread:string[];unresolved:number[];
  coverage:{state:string;reason:string;expected:string|null};verdict:{verdict:string;reason:string};
};
export type EarningsHolding = {
  automation:{mode:"off"|"draft"|"check"|"check_and_draft";version:number;enabled:boolean;can_enable:boolean;
    next_at:string|null;state:"manual"|"paused"|"pending"|"retry"|"planned";due:boolean;retry:boolean};
  id:number;ticker:string;holdings:{id:number;name:string}[];
  coverage:{state:string;reason:string;sources:string;expected:string|null;last_valid:string|null;next_check:string|null;
    last_attempt:string|null;lag_days:number;permitted:boolean;run_id:number|null;stale:boolean;retryable:boolean};
  drafts:(EarningsDraft & {repeats?:EarningsDraft[]})[];
  timeline:FilingReceipt[];events:EarningsChange[];unread:string[];last_read:string|null;
  unresolved:number[];claim:Claim|null;history:(Claim & {created_at:string})[];version:number;calendar_version:number;
  fingerprint:string;draft_id:number|null;verdict:{verdict:string;reason:string;driver?:string;
    passages:{period:string;actual:number;side:string;ids:number[]}[]};
};
export type EarningsReport = {companies:EarningsHolding[];as_of:string;scheduled:boolean};

export const recordEarnings = (id:number,payload:Record<string,unknown>) =>
  postApi<{id:number;action:string}>("/daily-brief/earnings/"+id,payload);

export function receiptUrl(value:string) {
  return /^https:\/\/www\.sec\.gov\/Archives\/edgar\/data\/\d+\/\d{18}\/[A-Za-z0-9_.-]+\.html?$/i.test(value) ? value : null;
}

export function receiptHistory(receipt:Pick<FilingReceipt,"reprocessed_from"|"reprocessed_by">) {
  if (receipt.reprocessed_by) return "Earlier extraction · see receipt #"+receipt.reprocessed_by+" for the updated reading.";
  if (receipt.reprocessed_from) return "Reprocessed from receipt #"+receipt.reprocessed_from+" · same source file.";
  return null;
}

export const readHeldCoverage=(book:number)=>fetchApi<EarningsReport>("/daily-brief/earnings?portfolio_id="+book);
