"use client";

import {useRef,useState,type ReactNode} from "react";
import {ApiError} from "@/lib/api/contract";
import {previewEdit,saveEdit,type Action,type CaseFile,type Receipt,type Snapshot} from "@/lib/api/cases";
import {SourceDrawer} from "@/components/research/source-drawer";
import type {Workspace} from "@/lib/api/workspace";

export type EditProps={item:CaseFile;desk:Workspace|null;onSave:(saved:CaseFile)=>void};
export const text=(f:FormData,k:string)=>String(f.get(k)??"").trim()||null;
export const number=(f:FormData,k:string)=>text(f,k)===null?null:Number(text(f,k));
export const failure=(e:unknown)=>e instanceof ApiError&&e.status>=400&&e.status<500?
  e.status===409?"This preview changed. Reload the case before trying again.":e.message:"Connection unavailable. Your entries are here. Retry to check whether the save succeeded.";

export function Field({name,label,optional=false,type="text",value,min,max,step="any"}:{
  name:string;label:string;optional?:boolean;type?:string;value?:string|number;min?:string|number;max?:string|number;step?:string}){
  return <label className="field">{label}<input name={name} defaultValue={value} type={type} min={min} max={max}
    required={!optional} maxLength={1800} step={type==="number"?step:undefined}/></label>;
}
export function Select({name,label,options,optional=false,value=""}:{name:string;label:string;
  options:[string,string][];optional?:boolean;value?:string}){
  return <label className="field">{label}<select name={name} required={!optional} defaultValue={value}>
    <option value="">{optional?"None selected":"Choose…"}</option>
    {options.map(([key,title])=><option key={key} value={key}>{title}</option>)}</select></label>;
}
export function Sources({desk,name,label,optional=false,facts=false,onPick}:{onPick?:(key:string)=>void;desk:Workspace|null;name:string;label:string;optional?:boolean;facts?:boolean}){
  const [key,setKey]=useState("");
  const rows=desk?.evidence.filter(c=>c.available&&(!facts||c.key.startsWith("fact.")))??[];
  return <div><label className="field">{label}<select name={name} required={!optional} value={key} onChange={e=>{setKey(e.target.value);onPick?.(e.target.value)}}>
    <option value="">{rows.length?"Choose a source…":"No eligible source"}</option>
    {rows.map(c=><option key={c.key} value={c.key}>{c.title} · {c.published?.slice(0,10)??"Undated"} · {c.key}</option>)}
  </select></label>
  {key&&desk&&<SourceDrawer company={desk.company_id} source={key} on={desk.on} expected={rows.find(c=>c.key===key)?.fingerprint}/>}</div>;
}

export function Details({data,company}:{data:Snapshot;company:number|null}){
  return <>
    {data.choice&&<h3>{data.choice} · {data.question}</h3>}
    {data.reason&&<p>{data.reason}</p>}
    {data.next_test&&<p>Next test · {data.next_test} · {data.due}</p>}
    {data.choice&&<><p>Known gaps · {data.gaps??"None recorded"} · Alternative · {data.alternative??"Unspecified"}</p>
      <p>{data.model?"Model version "+data.model.id:"No model"} · {data.cutoff} UTC</p>
      {!data.citations?.length&&<p>No supporting or contrary evidence attached.</p>}</>}
    {data.citations?.map(c=><div key={c.key}><strong>{c.side}</strong> · {c.claim} · {c.title} · {c.locator} · {c.published??"Undated"} · observed {c.observed} {c.group&&" · group "+c.group}
      {company&&<SourceDrawer company={company} source={c.key} expected={c.fingerprint}/>}</div>)}
    <details><summary>Exact inputs and references</summary><pre>{JSON.stringify(data,null,2)}</pre></details>
  </>;
}

export function CaseForm({item,onSave,children,build,label,render}:Pick<EditProps,"item"|"onSave">&{
  children:ReactNode;build:(data:FormData)=>Action;label:string;render?:(data:Snapshot)=>ReactNode}){
  const [pending,setPending]=useState<{action:Action;proof:Receipt;request:string}>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const anchor=useRef<HTMLDivElement>(null);
  return <form method="post" className="case-form" onChange={()=>{setPending(undefined);setError("")}} onSubmit={async e=>{
    e.preventDefault();
    if(busy)return;
    const form=e.currentTarget;
    const data=new FormData(form);
    setBusy(true);setError("");
    try{
      if(pending){
        const saved=await saveEdit(item,pending.action,pending.proof.fingerprint,pending.request);
        setPending(undefined);onSave(saved);
      }else{
        const action=build(data);
        const proof=await previewEdit(item,action);
        setPending({action,proof,request:crypto.randomUUID()});
        requestAnimationFrame(()=>anchor.current?.focus());
      }
    }catch(exc){setError(failure(exc));if(exc instanceof ApiError&&exc.status===409)setPending(undefined)}
    finally{setBusy(false)}
  }}>
    <fieldset disabled={busy}>{children}</fieldset>
    {pending&&<div ref={anchor} tabIndex={-1} className="case-preview"><strong>Review before saving</strong>
      {render?.(pending.proof.details)}
      <Details data={pending.proof.details} company={item.company_id}/></div>}
    {error&&<p role="alert">{error} <a href={"/cases?id="+item.id}>Reload case</a></p>}
    <button className="primary-button" disabled={busy}>{busy?"Checking…":(pending?"Confirm ":"Preview ")+label}</button>
  </form>;
}
