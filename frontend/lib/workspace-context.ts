import {researchReturn} from "./research-return.ts";

export type Destination = {company_id:number; on?:string; version?:number; portfolio_id?:number;
  source?:string; return_to?:string; note?:number; filter?:string};

export const isSource=(s:string)=>/^(fact|document|private)\.[1-9]\d{0,9}$/.test(s);
export const isDay=(s:string)=>/^\d{4}-\d{2}-\d{2}$/.test(s)&&
  Number.isFinite(Date.parse(s))&&new Date(s).toISOString().slice(0,10)===s;
export const validId=(v:unknown)=>/^[1-9]\d{0,9}$/.test(String(v))&&Number(v)<=2147483647;

// Construct a new allowlisted URL. Never serialize a draft or a server response.
export function workspaceUrl(input:Destination){
  const query=new URLSearchParams();
  for(const key of ["company_id","version","portfolio_id","note"] as const) {
    if(validId(input[key]))query.set(key,String(input[key]));
  }
  if(input.on&&isDay(input.on))query.set("on",input.on);
  if(input.source&&isSource(input.source))query.set("source",input.source);
  if(input.filter&&["changes","facts","documents","private","all"].includes(input.filter))query.set("filter",input.filter);
  const back=researchReturn(input.return_to);
  if(back)query.set("return_to",back);
  return "/research/workspace?"+query;
}

export function valueText(value:unknown,full:boolean){
  if(value==null||value==="")return "Missing";
  if(typeof value==="number"){
    if(!Number.isFinite(value))return "Unavailable";
    const short=new Intl.NumberFormat("en-US",{maximumFractionDigits:4}).format(value);
    return full?String(value):Number(short.replaceAll(",",""))!==value?"≈ "+short:short;
  }
  return typeof value==="object"?JSON.stringify(value):String(value);
}

export function evidenceTime(s:string|null){
  if(!s)return "Unknown";
  if(isDay(s))return s;
  return Number.isFinite(Date.parse(s))?new Date(s).toISOString().slice(0,16).replace("T"," ")+" UTC":"Unknown";
}

type Timing = {mode:string;task:string;inputs:string;elapsed_ms:number;misses:number;outcome:string};
export function comparableTasks(results:Timing[]){
  const groups=new Map<string,Timing[]>();
  for(const result of results){
    const key=[result.task,result.mode,result.inputs].join("-");
    const group=groups.get(key)??[];
    group.push(result);
    groups.set(key,group);
  }
  return Array.from(groups.entries()).flatMap(([key,items])=>{
    if(items.length<2)return [];
    const times=items.filter(r=>r.outcome==="completed").map(r=>r.elapsed_ms).sort((a,b)=>a-b);
    const mid=Math.floor(times.length/2);
    return [{key,task:items[0].task,mode:items[0].mode,inputs:items[0].inputs,total:items.length,completed:times.length,
      median:times.length?(times[mid]+times[Math.floor((times.length-1)/2)])/2000:null,
      misses:items.reduce((n,r)=>n+r.misses,0)}];
  });
}
