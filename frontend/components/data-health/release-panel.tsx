"use client";

import Link from "next/link";
import {useEffect,useRef,useState} from "react";
import {checkRelease,diagnostic,parseRecovery,migration,release,type ReleaseResult,type RuntimeJob} from "@/lib/api/release";
import {queueValuationSourceRefresh} from "@/lib/api/valuation-refresh";

const time=(date?:string|null)=>date?new Date(date).toLocaleString():"Unknown";
const words=(name:string)=>name.replaceAll("_"," ");

export function ReleasePanel(){
  const [result,setResult]=useState<ReleaseResult|null>(null);
  const [last,setLast]=useState<string|null>(null);
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [drill,setDrill]=useState<ReturnType<typeof parseRecovery>|null>(null);
  const revision=useRef(0);
  async function check(){
    const nonce=++revision.current;
    setBusy(true);setResult(null);setMessage("");
    const next=await checkRelease();
    if(revision.current!==nonce)return;
    setResult(next);setBusy(false);
    try{
      if(next.state==="Signed-in checks passed") sessionStorage.setItem("release-check-"+release,next.payload!.checked_at);
      setLast(sessionStorage.getItem("release-check-"+release));
    }catch{if(next.state==="Signed-in checks passed")setLast(next.payload!.checked_at);}
  }
  useEffect(()=>{void check();return()=>{revision.current++;};},[]);
  async function retry(job:RuntimeJob){
    if(!job.company_id||!job.retry.length||busy)return;
    setBusy(true);
    try{
      const run=await queueValuationSourceRefresh(job.company_id,job.id);
      setMessage("Retry queued as run #"+run.id+". Recheck to follow progress.");
    }catch{setMessage("Retry unavailable. Recheck the latest source run.");}
    finally{setBusy(false);}
  }
  function save(){
    if(!result)return;
    const uri=URL.createObjectURL(new Blob([JSON.stringify({...diagnostic(result),drill},null,2)],{type:"application/json"}));
    const link=document.createElement("a");
    link.href=uri;link.download="release-check.json";link.click();setTimeout(()=>URL.revokeObjectURL(uri),1000);
  }
  async function readDrill(file?:File){
    setDrill(null);
    if(!file)return;
    try{
      if(file.size>65536)throw Error();
      setDrill(parseRecovery(JSON.parse(await file.text())));
      setMessage("");
    }catch{setMessage("Unsupported recovery report. Select a redacted operator report.");}
  }
  const p=result?.payload;
  return <section className="health-summary-section space-y-3" aria-label="Release checks">
    <div className="flex items-center justify-between gap-4">
      <h2 className="text-lg font-semibold">Release checks</h2>
      <button className="secondary-button" disabled={busy} onClick={check}>Recheck connection</button>
    </div>
    <p role="status">{result?.state??"Checking signed-in route…"} {result && "· "+result.duration+" ms"} · Last good in this tab {time(last)}</p>
    <div className="grid grid-cols-3 gap-4 text-sm">
      <p>Frontend · {release}</p><p>API · {p?.release??"Unavailable"}</p>
      <p>Database · {p?.schema?migration:"Unverified"}</p>
      {["valuation-source","daily-brief"].map(role=>{
        const worker=p?.workers.find(w=>w.role===role);
        return <p key={role}>{role} · {worker?words(worker.status):"Unavailable"} · {time(worker?.last_seen)}</p>;
      })}
      <p>Saved item · {result?.saved&&p?.saved?<Link className="underline" href={"/companies/"+p.saved.company+"/valuation/"+p.saved.model}>Open checked model</Link>:"Unverified"}</p>
    </div>
    {result && <p className="text-sm">Support ID · {result.support} · Daily Brief schedule {p?words(p.brief_schedule):"unknown"}</p>}
    {result && result.state!=="Signed-in checks passed" && <p className="basis-note">Check sign-in, the active local services and migration compatibility. Keep the original database and last compatible images. Recheck before switching.</p>}
    {p?.recovery && <details open={p.recovery.total>0} className="rounded-lg border p-3">
      <summary className="cursor-pointer">Historical NFCI review · {p.recovery.pending} pending across {p.recovery.total} {p.recovery.total===1?"run":"runs"}</summary>
      {p.recovery.total>10 && <p>Showing the ten most recent affected runs.</p>}
      {p.recovery.rows.map(row=><div key={row.id} className="space-y-1 pt-2 text-sm">
        <p><Link className="underline" href={"/data-health?run="+row.id+"#run-"+row.id}>Inspect run #{row.id}</Link>
          {" "}· {time(row.finished)} · {row.pending} pending</p>
        <p>{row.unavailable>0 ? row.unavailable+" lack verifiable row details. Compare the original dated receipt with the archived vintage. A new fetch cannot reconstruct that receipt." :
          "Compare each recorded value and observation date with the reviewed vintage."}</p>
        <p>{row.later_success ? "A later request for this series succeeded "+time(row.later_success)+". The earlier review stays open." :
          "No later successful request found in this scope."}</p>
      </div>)}
      {!p.recovery.total && <p>No open NFCI revisions identified in the accessible receipts.</p>}
    </details>}
    {p && <details>
      <summary className="cursor-pointer">Source deadlines and recovery · {p.jobs.length} recent jobs</summary>
      {!p.jobs.length && <p>No owned source jobs in this window.</p>}
      {p.jobs.map(j=><div key={j.id} className="border-t py-3 text-sm">
        <p>#{j.id} · {j.source} · {words(j.state)} · {j.failed} errors</p>
        {j.state==="waiting_retry" && <p>Automatic retry scheduled for {time(j.next_attempt)}. No duplicate request needed.</p>}
        {j.state==="stalled" && <p>Check the worker heartbeat and lease before retrying.</p>}
        {j.source==="SEC earnings" && <Link className="underline" href="/daily-brief">Check earnings schedule and coverage</Link>}
        <p>Expected by {time(j.deadline)} · Last success {time(j.last_success)} · Lease {time(j.lease)} · Remaining budget {j.remaining}</p>
        {!!j.retry.length&&j.company_id && <button className="secondary-button" disabled={busy} onClick={()=>retry(j)}>Retry {j.retry.join(", ")} for run #{j.id}</button>}
      </div>)}
    </details>}
    <details>
      <summary className="cursor-pointer">Recovery drill and diagnostic export</summary>
      <p>Review the operator’s local report. This screen cannot switch versions or restore a database.</p>
      <label>Load recovery report<input type="file" accept="application/json" onChange={e=>void readDrill(e.target.files?.[0])}/></label>
      {drill && <>
        <p>Operator report · {drill.state} · {drill.seconds??"Unknown"} seconds · Recovered through {time(drill.through)}</p>
        <p>{drill.steps.length?"Recorded steps · "+drill.steps.map(words).join(" → "):"Restore comparison only"} · Unresolved checks {drill.issues}</p>
        <div className="grid grid-cols-2 text-sm">{drill.groups.map(([name,count,match])=>
          <p key={name}>{words(name)} · {count} · {match?"Matched":"Check difference"}</p>)}</div>
        {drill.state!=="verified" && <p>Pause the switch. Compare the database identity, release and unresolved differences.</p>}
      </>}
      <button className="secondary-button" onClick={save} disabled={!result}>Export redacted diagnostics</button>
    </details>
    <p role="status">{message}</p>
  </section>;
}
