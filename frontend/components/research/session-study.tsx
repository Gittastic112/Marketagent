"use client";

import {comparableTasks} from "@/lib/workspace-context";
import {useEffect,useState} from "react";
import {contextOf,loadStudy,recordTrial,type Workspace,type Study,type Trial} from "@/lib/api/workspace";

export function SessionStudy({data}:{data:Workspace}){
  const [mode,setMode]=useState("replay");
  const [task,setTask]=useState("onboarding");
  const [start,setStart]=useState<number|null>(null);
  const [firstIssue,setFirstIssue]=useState<number|null>(null);
  const [consent,setConsent]=useState(false);
  const [report,setReport]=useState<Study>();
  const [pending,setPending]=useState<Trial>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const clockKey="marketagent:task:"+data.display_key+":"+data.inputs;
  const pairs=comparableTasks(report?.sessions??[]);
  useEffect(()=>{
    try{
      const prior=JSON.parse(sessionStorage.getItem(clockKey)??"null");
      if(prior&&Number.isSafeInteger(prior.at)&&prior.at<=Date.now()&&Date.now()-prior.at<86400000){
        setStart(prior.at);setConsent(true);setMode(prior.mode);setTask(prior.task);
        if(prior.pending)setPending(prior.pending);
        if(Number.isSafeInteger(prior.firstIssue) && prior.firstIssue>0)setFirstIssue(prior.firstIssue);
      }else sessionStorage.removeItem(clockKey);
    }catch{}
  },[clockKey]);
  function clearTimer(){
    setStart(null);setFirstIssue(null);setConsent(false);setPending(undefined);setError("");
    try{sessionStorage.removeItem(clockKey);}catch{}
  }
  function storeTimer(at:number,pending?:Trial,issue=firstIssue){
    setStart(at);
    try{sessionStorage.setItem(clockKey,JSON.stringify({at,mode,task,pending,firstIssue:issue}));}
    catch{setError("Tab storage unavailable. Keep this page open until you finish.");}
  }
  async function load(command?:Trial){
    setBusy(true);setError("");setReport(undefined);
    try{
      setReport(command?await recordTrial(data.company_id,command):await loadStudy());
      if(command)clearTimer();
    }catch{setError("Unable to confirm the result. Check the connection and whether the research inputs changed.");}
    finally{setBusy(false);}
  }
  return <details className="research-card">
    <summary>Optional research study</summary>
    <p>Only a submitted result is saved locally. It includes the task, elapsed time, optional first issue time, outcome, defect, misses, interruptions, repeated decisions, research date and an input fingerprint. No note text or keystrokes. The timer stays in this tab for up to 24 hours. Return to these inputs to finish or discard it.</p>
    <div className="research-filters">
      <label>Session type<select disabled={start!==null} value={mode} onChange={e=>setMode(e.target.value)}>
        <option value="replay">Historical or test replay</option><option value="assisted">Assisted</option>
        <option value="personal" disabled={data.on!==new Date().toISOString().slice(0,10)}>Genuine personal use</option></select></label>
      <label>Task<select disabled={start!==null} value={task} onChange={e=>setTask(e.target.value)}>
        {["onboarding","quiet_day","earnings","correction","broken_source","close","return"].map(t=>
          <option key={t} value={t}>{t.replaceAll("_"," ")}</option>)}</select></label>
    </div>
    <label className="research-check"><input type="checkbox" checked={consent} disabled={busy} onChange={e=>e.target.checked?setConsent(true):clearTimer()}/>
      I consent to recording this task locally</label>
    {start===null?<button type="button" className="secondary-button" disabled={!consent||busy}
      onClick={()=>storeTimer(Date.now())}>Start timer</button>:
      <form className="research-filters" onSubmit={e=>{
        e.preventDefault();if(!consent||busy)return;
        const f=new FormData(e.currentTarget);
        const command:Trial=pending??{...contextOf(data),request_id:crypto.randomUUID(),consent:true,mode,task,
          elapsed_ms:Math.max(1,Date.now()-start),first_issue_ms:firstIssue,
          interruptions:Number(f.get("interruptions")),repeated_decisions:Number(f.get("repeated")),outcome:String(f.get("outcome")),defect:String(f.get("defect")),
          misses:Number(f.get("misses")),inputs:data.inputs};
        if(command.outcome==="blocked"&&command.defect==="none"){setError("Record what stopped this task.");return;}
        setPending(command);storeTimer(start,command);void load(command);
      }}>
        <span role="status">Timer started</span>
        {firstIssue===null?<button type="button" className="secondary-button" disabled={busy||!!pending} onClick={()=>{
          const elapsed=Math.max(1,Date.now()-start);
          setFirstIssue(elapsed);storeTimer(start,undefined,elapsed);
        }}>Mark first material issue</button>:<>
          <span>First issue at {(firstIssue/1000).toFixed(1)} s</span>
          <button type="button" className="secondary-button" disabled={busy||!!pending}
            onClick={()=>{setFirstIssue(null);storeTimer(start,undefined,null);}}>Clear marker</button></>}
        <label>Outcome<select name="outcome" disabled={!!pending} defaultValue={pending?.outcome}>
          <option>completed</option><option>blocked</option><option>abandoned</option></select></label>
        <label>Issue<select name="defect" disabled={!!pending} defaultValue={pending?.defect}>
          {["none","source_unavailable","unclear","lost_work","silent_decision","inaccessible","other"].map(t=>
            <option key={t} value={t}>{t.replaceAll("_"," ")}</option>)}</select></label>
        <label>Misses<input name="misses" type="number" required min={0} max={10000} defaultValue={pending?.misses??0} disabled={!!pending}/></label>
        <label>Interruptions<input name="interruptions" type="number" min={0} max={10000} required
          defaultValue={pending?.interruptions??0} disabled={!!pending}/></label>
        <label>Repeated decisions<input name="repeated" type="number" min={0} max={10000} required
          defaultValue={pending?.repeated_decisions??0} disabled={!!pending}/></label>
        <button className="primary-button" disabled={!consent||busy}>{pending?"Retry recording":"Finish and record"}</button>
        <button className="secondary-button" type="button" disabled={busy} onClick={()=>{
          clearTimer();
        }}>Discard timer</button>
      </form>}
    {" "}<button type="button" className="secondary-button" disabled={busy} onClick={()=>void load()}>View local study</button>
    {error&&<p role="alert">{error}</p>}
    {report&&<>
      <p role="status">{report.personal_days} personal days recorded · goal 5. Compare matching task, mode and input IDs only.</p>
      <section aria-label="Research week" className="space-y-2">
        <p>{report.days_left} more personal days to reach five. Only completed personal tasks on distinct UTC dates count.</p>
        <p>Personal tasks still untested · {report.untried.map(task=>task.replaceAll("_"," ")).join(", ")||"None"}</p>
        {Object.entries(report.by_mode).map(([name,g])=><p key={name} className="text-sm">
          <strong className="capitalize">{name}</strong> · {g.completed} of {g.attempts} completed · {g.blocked} blocked ·
          {" "}{g.first_issue_count} first issue markers · {g.misses} misses · {g.interruptions} interruptions · {g.repeated_decisions} repeated decisions
        </p>)}
      </section>
      {pairs.length?pairs.map(g=><p key={g.key}>
        {g.task.replaceAll("_"," ")} · {g.mode} · {g.inputs.slice(0,12)} · {g.completed}/{g.total} completed ·
        {" "}{g.median===null?"No completed times":"Median "+g.median.toFixed(1)+" s"} · {g.misses} misses
      </p>):<p>No repeated tasks on matching inputs yet.</p>}
      <div className="research-scroll" role="region" aria-label="Task outcomes and defect ledger" tabIndex={0}>
        <table><thead><tr>{["UTC date","Mode","Task","Input ID","Seconds","First issue (s)","Outcome","Issue","Misses","Interruptions","Repeated decisions"].map(t=><th key={t}>{t}</th>)}</tr></thead>
        <tbody>{report.sessions.map(r=><tr key={r.id}>
          <td>{r.saved.slice(0,10)}</td><td>{r.mode}</td><td>{r.task.replaceAll("_"," ")}</td>
          <td title={r.inputs}>{r.inputs.slice(0,12)}</td><td>{(r.elapsed_ms/1000).toFixed(1)}</td>
          <td>{r.first_issue_ms==null?"Unrecorded":(r.first_issue_ms/1000).toFixed(1)}</td>
          <td>{r.outcome}</td><td>{r.defect.replaceAll("_"," ")}</td><td>{r.misses}</td>
          <td>{r.interruptions??"Unrecorded"}</td><td>{r.repeated_decisions??"Unrecorded"}</td>
        </tr>)}</tbody></table>
      </div>
    </>}
  </details>;
}
