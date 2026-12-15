"use client";
import {CaseForm,Select,Field,text,number,type EditProps} from "./case-form";
import {activeClaims} from "./claim-panel";
import {useState} from "react";
import {readHeldCoverage} from "@/lib/api/earnings";

function ExistingSchedule({item}:Pick<EditProps,"item">){
  const [status,setStatus]=useState("");
  return <div><button type="button" onClick={async()=>{
    setStatus("Checking existing schedule…");
    try{
      const report=await readHeldCoverage(item.portfolio_id!);
      const row=report.companies.find(c=>c.id===item.company_id);
      setStatus(row?[row.coverage.reason,"Next scheduled "+(row.automation.next_at??"none"),
        "Next eligible "+(row.coverage.next_check??"unknown")].join(" · "):"Holding unavailable");
    }catch{setStatus("Schedule unavailable. Retry after reconnecting.")}
  }}>Check existing SEC schedule</button><p role="status">{status}</p></div>;
}
import type {CaseCheck} from "@/lib/api/cases";

function WatchResult({row}:{row:CaseCheck}){
  const c=row.coverage;
  return <>
    <strong>{row.status} · {row.direction==="at_least"?"At least":"At most"} {row.threshold} · {row.end}</strong>
    <p>{row.scope} · Stored evidence only · {row.next_check} · Checked {row.checked_on}</p>
    <p>Separate held SEC setting · {c.mode} · Last success {c.last_success??"unknown"} · {c.latest??"No run"} {c.stale&&" · Coverage unverified"}</p>
    {row.external_event&&<p>Related earnings record · {row.external_event.status}</p>}
    {row.observations.map(r=><p key={r.edition}>{r.claim} · {r.state} · {r.value} · Filed {r.published} · Observed {r.observed.slice(0,10)} · {r.key}</p>)}
    {row.blocked.map(r=><p key={r}>Excluded · {r}</p>)}
    {row.changed.map(c=><p key={c.key}>Changed or inaccessible · {c.key}</p>)}
  </>;
}

function Resolve(props:EditProps&{row:CaseCheck}){
  const {row}=props;
  const [choice,setChoice]=useState("");
  return <CaseForm {...props} label="watch review" build={f=>({kind:"resolve",watch:row.watch,resolution:choice,
    threshold:number(f,"threshold"),rationale:text(f,"rationale")})}
    render={d=><WatchResult row={d.receipt as CaseCheck}/>}>
    <label className="field">Response<select required value={choice} onChange={e=>setChoice(e.target.value)}>
      <option value="">Choose…</option><option value="retain">Retain test</option>
      <option value="revise">Revise threshold</option><option value="retire">Retire test</option>
      <option value="revoke">Revoke local watch</option></select></label>
    {choice==="revise"&&<Field name="threshold" type="number" label="Revised threshold"/>}
    <Field name="rationale" label="Why this response?"/>
  </CaseForm>;
}

export function WatchPanel(props:EditProps&{today:string}){
  const {item,today}=props;
  const claims=activeClaims(item.history);
  const available=claims.filter(c=>!item.checks.some(r=>r.claim===c.revision));
  const [selected,setSelected]=useState("");
  const claim=available.find(c=>String(c.revision)===selected);
  const scope=item.ownership==="Held"?"held":"research";
  return <details open={item.checks.some(c=>c.attention)}>
    <summary>Monitor claims · {item.checks.length} active</summary>
    <p>Local checks run on opening Today or this case. A sleeping laptop can miss filings. Check coverage after reconnecting. Manage recurring SEC access separately in <a href="/daily-brief">Daily Brief → Earnings</a>.</p>
    {scope==="held"&&item.portfolio_id&&<ExistingSchedule item={item}/>}
    {!claims.length&&<p>Save a testable business claim first.</p>}
    {item.checks.map(row=><article key={row.watch}>
      <h3>Claim #{row.claim} · {String(item.history.find(c=>c.revision===row.claim)?.thesis)}</h3>
      <p>Baseline {String(item.history[row.claim-1]?.baseline_value)} {String(item.history[row.claim-1]?.unit)}</p>
      <WatchResult row={row}/><Resolve {...props} row={row}/>
    </article>)}
    {!!available.length&&<CaseForm {...props} label="local watch" build={f=>({kind:"watch",scope,claim:Number(selected),
        end:text(f,"end"),direction:text(f,"direction"),threshold:number(f,"threshold")})}
        render={d=><WatchResult row={d.receipt as CaseCheck}/>}>
      <label className="field">Claim to monitor<select required value={selected} onChange={e=>setSelected(e.target.value)}>
        <option value="">Choose…</option>{available.map(c=><option key={c.revision} value={c.revision}>#{c.revision} · {String(c.thesis)}</option>)}</select></label>
      {claim&&<p>{scope} · {String(claim.metric)} · {String(claim.period)} · {String(claim.unit)} · expires {String(claim.expires)}</p>}
      <Field name="end" type="date" label="Exact reporting period end" min={today} max={claim?String(claim.expires):undefined}/>
      <Select name="direction" label="Condition" options={[["at_least","At least"],["at_most","At most"]]}/>
      <Field key={selected} label="Threshold" type="number" name="threshold" value={claim?Number(claim.target):undefined}/>
    </CaseForm>}
    {item.history.filter(r=>r.kind==="resolve"||r.kind==="watch").reverse().map(r=>
      <details key={r.revision}><summary>#{r.revision} · {String(r.resolution??"Local check enabled")} · {r.recorded.slice(0,10)}</summary>
        <p>{String(r.rationale??"Original condition")}</p><WatchResult row={r.receipt as CaseCheck}/></details>)}
  </details>;
}
