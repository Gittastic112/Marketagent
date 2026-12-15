"use client";
import {useState} from "react";
import {getMemo,type Snapshot,type MemoFile} from "@/lib/api/cases";
import {failure,type EditProps} from "./case-form";
import {Comparison} from "./portfolio-panel";
import {ForecastResult} from "./forecast-panel";

export function Basis({data}:{data:Snapshot}){
  const quote=data.quote as {price:string;currency:string;as_of:string}|null;
  const refs=data.references as number[]|undefined;
  return <>
    {!!refs?.length&&<p>Frozen revisions · {refs.map(n=>"#"+n).join(", ")}</p>}
    {!!data.earlier&&<p>Amends #{Number(data.earlier)} · Basis changes · {(data.changed as string[]).join(", ")||"None"}</p>}
    {quote&&<p>Reference close · {quote.price} {quote.currency} · {quote.as_of}</p>}
    {(data.unknowns as string[]|undefined)?.map((v,i)=><p key={i}>Gap · {v}</p>)}
    {!!data.reversal&&<p>Would change my view · {String(data.reversal)}</p>}
  </>;
}

export function Memo({item}:Pick<EditProps,"item">){
  const decisions=item.history.filter(d=>d.kind==="decision");
  const [open,setOpen]=useState<MemoFile>();
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const current=decisions.at(-1);
  if(!current)return null;
  async function load(revision:number,download=false){
    setBusy(true);setError("");setOpen(undefined);
    try{
      const file=await getMemo(item.id,revision);
      setOpen(file);
      if(download){
        const a=document.createElement("a");
        a.href=URL.createObjectURL(new Blob([JSON.stringify(file,null,2)],{type:"application/json"}));
        a.download="private-case-"+item.id+"-"+revision+".json";
        a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
      }
    }catch(e){setError(failure(e))}
    finally{setBusy(false)}
  }
  return <details><summary>Reopen a decision · {decisions.length} saved</summary>
    <p>Private JSON includes your notes and holdings. Source text and restricted citation details are excluded.</p>
    <div className="button-row">{decisions.map(d=>
      <button type="button" key={d.revision} disabled={busy} onClick={()=>void load(d.revision)}>Open #{d.revision} · {d.choice}</button>)}</div>
    {busy&&<p role="status">Checking access…</p>}
    {error&&<p role="alert">{error}</p>}
    {open&&<>
      <div className="case-grid">{[open.decision,current].map((d,i)=><section key={i}>
        <h3>{i?"Latest decision":"Selected decision"} #{d.revision} · {d.choice}</h3>
        <p>{d.reason}</p><Basis data={d}/>
      </section>)}</div>
      <p>Changed since this decision · {open.changed_since.join(", ")||"No basis changes detected"}</p>
      {Object.entries(open.current_checks).map(([key,c])=><p key={key}>{c.key} · {c.status}{!c.exportable&&" · Withheld from export"}</p>)}
      {open.attached.map(r=><details key={r.revision}><summary>Original {r.kind} #{r.revision}</summary>
        {r.kind==="forecast"&&r.paths!=null&&<ForecastResult data={r}/>}
        {r.kind==="allocation"&&<Comparison data={r}/>}
        {r.kind==="claim"&&<p>{String(r.thesis)} · {String(r.metric)} · Target {String(r.target)} {String(r.unit)}</p>}
        <pre>{JSON.stringify(r,null,2)}</pre></details>)}
      <button type="button" disabled={busy} onClick={()=>void load(open.decision.revision,true)}>Download private JSON</button>
    </>}
  </details>;
}
