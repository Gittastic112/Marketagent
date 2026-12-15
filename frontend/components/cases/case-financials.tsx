import {useState,useCallback} from "react";
import {getCaseReview} from "@/lib/api/cases";
import {checkCandidateSources,confirmCandidateSources,previewCandidateSources,type BatchPreview} from "@/lib/api/financial-review";
import {SourceDrawer} from "@/components/research/source-drawer";
import {ReviewModelInputs} from "@/components/valuation/input-review";
import {useLatestResource} from "@/lib/use-latest-resource";
import type {EditProps} from "./case-form";

function Review({item,desk}:EditProps){
  const {id,company_id:company}=item;
  const result=useLatestResource(useCallback(()=>getCaseReview(id),[id]));
  const [filter,setFilter]=useState("action");
  const [batch,setBatch]=useState<BatchPreview>();
  const [error,setError]=useState("");
  const [pending,setPending]=useState(false);
  const [count,setCount]=useState(10);
  if(result.status==="loading")return <p role="status">Checking disclosures and prior decisions…</p>;
  if(!result.data||!company)return <p role="alert">Review unavailable. <button onClick={()=>void result.reload().catch(()=>{})}>Retry</button></p>;
  const {rows,counts}=result.data;
  const shown=rows.filter(r=>filter==="all"||filter===r.status||
    filter==="action"&&!["checked","history","batch"].includes(r.status));
  const ids=rows.filter(r=>r.status==="batch").map(r=>r.id).sort((a,b)=>a-b);
  async function review(){
    if(!company||pending)return;
    setError("");setPending(true);
    try{
      if(batch){
        await confirmCandidateSources(company,batch.fingerprint,batch.candidate_ids);
        setBatch(undefined);await result.reload();
      }else{
        const checks=await checkCandidateSources(company);
        const ready=checks.items.filter(x=>x.eligible&&ids.includes(x.id)).map(x=>x.id).sort((a,b)=>a-b);
        if(ready.length!==ids.length)throw new Error();
        const proof=await previewCandidateSources(company,checks.fingerprint,ids);
        if(proof.action!=="review_without_promotion"||proof.company_id!==company||proof.candidate_ids.join()!==ids.join())throw new Error();
        setBatch(proof);
      }
    }catch{setError("Review could not be verified. Reload the current receipts before retrying.");setBatch(undefined)}
    finally{setPending(false)}
  }
  return <>
    <p>{rows.length} stored figures · {shown.length} in this view · {counts.checked??0} checked on the same basis · {ids.length} eligible for review</p>
    <label>Review filter <select value={filter} onChange={e=>{setFilter(e.target.value);setCount(10)}}>
      <option value="action">Exceptions and open questions</option>
      {Object.entries(counts).map(([k,v])=><option key={k} value={k}>{k} ({v})</option>)}
      <option value="all">All figures</option></select></label>
    {ids.length>0&&<div className="case-preview">
      {batch&&<><p>Review {ids.length} exact matches, without promoting a value. Expires {batch.expires_at}.</p>
        <details><summary>All selected figures</summary>{rows.filter(r=>ids.includes(r.id)).map(r=>
          <p key={r.id}>#{r.id} · {r.metric} {r.year} · {r.value??"Missing"} {r.unit}</p>)}</details></>}
      <button className="secondary-button" disabled={pending} onClick={review}>{batch?"Confirm review only":"Preview matched figures"}</button>
    </div>}
    {error&&<p role="alert">{error} <button onClick={()=>void result.reload().catch(()=>{})}>Reload</button></p>}
    {!shown.length&&<p>No figures in this view.</p>}
    {shown.slice(0,count).map(r=><article key={r.id}>
      <strong>{r.metric} · {r.year??"Unknown period"} · {r.value??"Missing"} {r.unit}</strong>
      <p>{r.status} · {r.changes.join(", ")||r.reason} · {r.consequence}</p>
      {r.previous&&<p>Prior receipt #{r.previous.id} · {r.previous.decision} · {r.previous.reason}</p>}
      {r.missing.length>0&&<p>Missing basis · {r.missing.join(", ")}</p>}
      {!!r.claims.length&&<p>Claims · {r.claims.join(", ")}</p>}
      {!!r.versions.length&&<p>Model versions · {r.versions.join(", ")}</p>}
      <SourceDrawer company={company} source={"fact."+r.id}/>
      {" "}<a target="_blank" rel="noreferrer" href={"/companies/"+company+"/fundamentals#candidate-"+r.id}>Review exact row #{r.id}</a>
    </article>)}
    {shown.length>count&&<button className="secondary-button" onClick={()=>setCount(count+10)}>Show more figures</button>}
    {desk?.model&&<><h3>Separate balance comparison</h3>
      <p>Inspect the alternative cash definitions before considering a new model version.</p>
      <ReviewModelInputs model={desk.model.model} version={desk.model.id}/></>}
  </>;
}

export function Financials(props:EditProps){
  const [open,setOpen]=useState(false);
  return <details onToggle={e=>setOpen(e.currentTarget.open)}><summary>Financial review · exceptions first</summary>
    {open&&<Review {...props}/>}</details>;
}
