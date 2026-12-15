"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, Check, FileText, History } from "lucide-react";
import {contextOf, exportNote, previewNote, readNote, saveNote, type Draft, type Note, type Workspace} from "@/lib/api/workspace";
import {evidenceTime,workspaceUrl, type Destination} from "@/lib/workspace-context";
import {Changes, ModelCompare} from "./model-compare";
import {SessionStudy} from "./session-study";
import {SourceDrawer} from "./source-drawer";

const filters = {all:"All sources",changes:"Changed figures",facts:"Financial figures",documents:"Documents",private:"Private uploads"};
const labels = {
  assumption:"Working assumption", judgment:"Why keep or revise it?", implication:"Portfolio implication",
  next_test:"What would change your view?"
};
type Texts = Record<keyof typeof labels,string>;
const empty:Texts={assumption:"",judgment:"",implication:"",next_test:""};
const dateText=(s:string)=>s.slice(0,16).replace("T"," ")+" UTC";

function NoteView({note,context}:{note:Note;context:Destination}){
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  async function download(){
    if(!note.id||busy)return;
    setBusy(true);setError("");
    try{
      const file=await exportNote(note.company_id,note.id);
      const href=URL.createObjectURL(new Blob([file.csv],{type:"text/csv;charset=utf-8;"}));
      const a=document.createElement("a");a.href=href;a.download="research-"+note.on+"-"+note.id+".csv";a.click();
      setTimeout(()=>URL.revokeObjectURL(href),1000);
    }catch{setError("Export unavailable. Recheck source access and citation versions.");}
    finally{setBusy(false);}
  }
  return <article className="research-card research-note" aria-label={note.id?"Saved research note":"Note preview"}>
    <div className="research-bar">
      <h2>{note.id?"Saved note #"+note.id:"Preview · unsaved"}</h2><span className="badge">{note.ticker} · {note.on}</span>
    </div>
    {note.saved&&<p>Recorded {dateText(note.saved)}</p>}
    {note.citations.map((c,i)=><div key={c.key} className="research-reference">
      <p className="eyebrow">{i?"Contrary evidence":"Selected change"} · {c.claim}</p>
      <strong>{c.title}</strong>
      <p>{c.review.replaceAll("_"," ")} · {c.locator} · {evidenceTime(c.published)}</p>
      {c.missing.length>0&&<p>Unverified · {c.missing.join(", ")}</p>}
      <SourceDrawer company={note.company_id} source={c.key} on={note.on} expected={c.fingerprint} context={context}
        label={i?"Inspect contrary citation":"Inspect primary citation"}/>
    </div>)}
    {note.citations.length===1&&<p>No contrary source selected.</p>}
    <p className="eyebrow">User Assumption · {note.choice==="keep"?"Keep":"Propose revision"}</p>
    <strong>{note.assumption}</strong><p>{note.judgment}</p>
    <h3>Portfolio implication {note.portfolio&&"· portfolio #"+note.portfolio.id}</h3><p>{note.implication}</p>
    <h3>Next test</h3><p>{note.next_test}</p>
    {note.model?<><h3>Version #{note.model.id} · {note.model.scenario}</h3>
      <Changes model={note.model} only full/></>:<p>No saved model attached.</p>}
    {!note.exportable?<p>Local note only. A source restricts export.</p>:note.id&&
      <button type="button" className="secondary-button" disabled={busy} onClick={download}>Export note CSV</button>}
    {error&&<p role="alert">{error}</p>}
  </article>;
}

export function ResearchDesk({data,source,filter,back,initialNote}:{
  data:Workspace;source?:string;filter?:string;back:string;initialNote?:number;
}){
  const {evidence,company_id:company,portfolio,model}=data;
  const [scope,setScope]=useState(filter&&Object.hasOwn(filters,filter)?filter:"all");
  const [text,setText]=useState(empty);
  const [choice,setChoice]=useState<""|"keep"|"revise">("");
  const [contrary,setContrary]=useState("");
  const [note,setNote]=useState<Note>();
  const [history,setHistory]=useState(data.notes);
  const [busy,setBusy]=useState(false);
  const [feedback,setFeedback]=useState("");
  const [request,setRequest]=useState("");
  const [dirty,setDirty]=useState(false);
  const gate=useRef(0);
  const draftKey="marketagent:working-note:"+data.display_key+":"+data.inputs;
  const [remember,setRemember]=useState(false);
  const [canRestore,setCanRestore]=useState(false);
  const matching=(s:string)=>evidence.filter(c=>s==="all"||(s==="changes"?!!c.change:
    c.key.startsWith(s==="documents"?"document.":s==="facts"?"fact.":"private.")));
  const list=matching(scope);
  const changes=evidence.filter(c=>c.change).length;
  const unresolved=data.notes.flatMap(n=>n.changes).find(c=>list.some(item=>item.key===c.key));
  const material=list.find(c=>c.change&&/cash|debt|revenue/i.test(c.title));
  const [selected,setSelected]=useState(source??list.find(c=>c.key===data.preferred_source)?.key??unresolved?.key??material?.key??list[0]?.key??"");
  const current=evidence.find(c=>c.key===selected);
  const prior=evidence.find(c=>c.key===current?.change?.prior);
  const destination:Destination={company_id:company,on:data.on,portfolio_id:portfolio?.id,version:model?.id,
    source:selected,filter:scope,return_to:back,note:note?.id};
  function locate(change:Partial<Destination>){
    window.history.replaceState(window.history.state,"",workspaceUrl({...destination,...change}));
  }
  useEffect(()=>{
    try{setCanRestore(!!sessionStorage.getItem(draftKey));}catch{}
  },[draftKey]);
  useEffect(()=>{
    if(!remember||!dirty)return;
    try{
      sessionStorage.setItem(draftKey,JSON.stringify({text,choice,selected,contrary}));
    }catch{setRemember(false);setFeedback("Tab storage unavailable. Keep this page open.");}
  },[remember,dirty,draftKey,text,choice,selected,contrary]);
  function forget(){
    try{sessionStorage.removeItem(draftKey);}catch{}
    setCanRestore(false);setRemember(false);
  }
  function restore(){
    try{
      const saved=JSON.parse(sessionStorage.getItem(draftKey)??"null");
      if(!saved||Object.keys(empty).some(k=>typeof saved.text[k]!=="string")||
        !["","keep","revise"].includes(saved.choice)||!evidence.some(c=>c.key===saved.selected)||
        (saved.contrary&&!evidence.some(c=>c.key===saved.contrary)))throw Error();
      pick(saved.selected,"all");setContrary(saved.contrary);setText(saved.text);setChoice(saved.choice);
      setCanRestore(false);setRemember(true);setDirty(true);
    }catch{setFeedback("Could not restore the draft against this evidence.");}
  }
  function reset(){
    setDirty(true);setNote(undefined);setFeedback("");
    if(note?.id)locate({note:undefined});
  }
  function pick(key:string,filter=scope){
    setSelected(key);setScope(filter);setNote(undefined);setFeedback("");
    if(key===contrary)setContrary("");
    locate({source:key,filter,note:undefined});
  }
  function draft():Draft{
    return {...contextOf(data),source:selected,contrary:contrary||null,...text,choice:choice as Draft["choice"]};
  }
  async function run(action:"preview"|"save"){
    if(!choice||!current||busy)return;
    const seq=++gate.current;setBusy(true);setFeedback("");
    try{
      if(action==="save"&&note&&!note.id){
        const saved=await saveNote(company,{...draft(),request_id:request,fingerprint:note.fingerprint});
        if(gate.current!==seq)return;
        setNote(saved);setDirty(false);if(remember)forget();
        setHistory(old=>[{id:saved.id!,saved:saved.saved!,on:saved.on,next_test:saved.next_test,changes:[]},...old.filter(n=>n.id!==saved.id)]);
        setFeedback("Note saved. Your model and thesis are unchanged.");
        locate({note:saved.id});
      }else{
        const preview=await previewNote(company,draft());
        if(gate.current!==seq)return;
        setRequest(crypto.randomUUID());setNote(preview);locate({note:undefined});
      }
    }catch(err){
      const status=(err as {status?:number}).status;
      if(status===409||status===404)setNote(undefined);
      setFeedback(status===409||status===404?"Evidence changed or is unavailable. Your draft remains here. Check the source and preview again.":
        "Could not confirm this request. Your draft remains here. Reconnect and retry.");
    }finally{if(gate.current===seq)setBusy(false);}
  }
  const initial=initialNote&&data.notes.some(n=>n.id===initialNote)?initialNote:undefined;
  useEffect(()=>{
    if(!initial){if(initialNote)setFeedback("Note unavailable for this research date.");return;}
    let live=true;setBusy(true);
    readNote(company,initial).then(n=>{if(live)setNote(n);}).catch(()=>{
      if(live)setFeedback("Note unavailable. Check the connection and retry.");
    }).finally(()=>{if(live)setBusy(false);});
    return ()=>{live=false;};
  },[initial,initialNote,company]);
  useEffect(()=>{
    if(!dirty||remember)return;
    function protect(e:BeforeUnloadEvent){e.preventDefault();e.returnValue=true;}
    window.addEventListener("beforeunload",protect);
    return ()=>window.removeEventListener("beforeunload",protect);
  },[dirty,remember]);

  const revisit=history.filter(item=>item.changes.length>0);
  return <>
    {!!revisit.length && <section aria-label="Revisit saved notes" className="research-card">
      <h2>Revisit saved notes · {revisit.length}</h2>
      <p>Compared with the sources and selections visible on {data.on}. The original notes stay unchanged.</p>
      {revisit.map(item=><details key={item.id}>
        <summary>Note #{item.id} · {item.changes.map(change=>change.reason).join(" · ")}</summary>
        <p>Next test · {item.next_test}</p>
        {item.changes.map((change,i)=>change.key && <p key={i}>
          <a className="research-inspect" target="_blank" rel="noreferrer"
            href={workspaceUrl({...destination,note:item.id,source:change.key,filter:"all"})}>
            Compare {change.reason.startsWith("Contrary")?"contrary":"primary"} evidence · {change.key} ↗
          </a>
        </p>)}
        <a className="research-inspect" target="_blank" rel="noreferrer"
          href={workspaceUrl({...destination,note:item.id})}>Open saved note #{item.id} ↗</a>
      </details>)}
    </section>}
    <div className="research-grid">
      <div className="research-stack">
        <section aria-label="Dated evidence" className="research-card">
          <div className="research-bar">
            <h2>What changed</h2>
            <span className="badge">{changes} {changes===1?"difference":"differences"}</span>
          </div>
          <p>Stored by {data.on} UTC. A difference may reflect a different reporting basis. Check both sources.</p>
          <div className="research-filters">
            <label>Show<select value={scope} disabled={busy} onChange={e=>{
              const s=e.target.value;
              const item=matching(s)[0];
              pick(item?.key??"",s);
            }}>{Object.entries(filters).map(([k,v])=><option value={k} key={k}>{v}</option>)}</select></label>
            <label>Evidence<select value={current?.key??""} disabled={busy||!list.length} onChange={e=>pick(e.target.value)}>
              {!list.some(c=>c.key===selected)&&<option value="">Choose evidence</option>}
              {list.map(c=><option key={c.key} value={c.key}>{c.title} · {c.key}</option>)}
            </select></label>
          </div>
          {data.truncated&&<p>Only recent records shown. Open the company for the complete library.</p>}
          {current?<article className="research-reference">
            <p className="eyebrow">{current.claim} · {current.review.replaceAll("_"," ")}</p>
            <h3>{current.title}</h3>
            <p>{current.document} · {evidenceTime(current.published)}</p>
            <SourceDrawer company={company} source={selected} on={data.on} expected={current.fingerprint} context={destination}/>
            {prior&&<>
              <p className="research-prior"><strong>{current.change?.status}</strong> · Earlier record {prior.title}</p>
              <SourceDrawer company={company} source={prior.key} label="Inspect prior source" on={data.on} expected={prior.fingerprint} context={destination}/>
            </>}
            {!current.available&&<p role="alert">Source unavailable. Select another reference.</p>}
          </article>:<p role="status">{!list.length?"No matching evidence by this date.":"Selected reference unavailable. Choose an available source."}</p>}
        </section>
        <ModelCompare data={data} destination={destination}/>
        <section className="research-card" aria-label="Portfolio context">
          <h2>Portfolio context</h2>
          {portfolio?.positions.length?portfolio.positions.map((p,i)=><p key={i}>{data.ticker} · {p.quantity} shares · {p.currency} · recorded {p.date}</p>):
            <p>{portfolio?"No matching holding recorded by the cutoff.":"Select a portfolio to see recorded exposure."}</p>}
          {portfolio&&<a className="research-inspect" href={"/portfolio/"+portfolio.id} target="_blank" rel="noreferrer">Open portfolio and close history ↗</a>}
          <p>Stored positions only. Verify the dated close before relying on a value.</p>
        </section>
      </div>
      <div className="research-stack">
        <section aria-label="Decision note" className="research-card">
          <div className="research-bar"><h2>Write a dated note</h2><FileText size={17} aria-hidden="true"/></div>
          <p>Your judgment stays separate from financial facts. Saving a note never changes a valuation, thesis or review status.</p>
          <form onSubmit={e=>{e.preventDefault();void run("preview");}}>
            <fieldset disabled={busy}>
              {canRestore?<div className="research-choices">
                <button type="button" disabled={dirty} className="secondary-button" onClick={restore}>Restore tab draft</button>
                <button type="button" className="secondary-button" onClick={forget}>Remove tab copy</button>
              </div>:<label className="research-check"><input type="checkbox" checked={remember}
                onChange={e=>e.target.checked?setRemember(true):forget()}/>Keep a draft in this tab until saved or closed</label>}
              {!!data.assumptions.length&&<label>Start from a thesis<select value="" onChange={e=>{
                const a=data.assumptions.find(a=>a.id===Number(e.target.value));if(!a)return;
                reset();setText({...text,assumption:a.description});
              }}><option value="">Use a saved assumption…</option>
                {data.assumptions.map(a=><option value={a.id} key={a.id}>{a.description}</option>)}</select></label>}
              <div className="research-choices" role="group" aria-label="Assumption decision">
                {(["keep","revise"] as const).map(v=><button type="button" key={v} aria-pressed={choice===v}
                  className="secondary-button" onClick={()=>{reset();setChoice(v);}}>
                  {choice===v&&<Check size={15} aria-hidden="true"/>}{v==="keep"?"Keep assumption":"Propose revision"}</button>)}
              </div>
              {(Object.keys(labels) as (keyof Texts)[]).map(k=><label key={k}>{labels[k]}
                <textarea required rows={2} maxLength={1800} value={text[k]} onChange={e=>{reset();setText({...text,[k]:e.target.value});}}/>
              </label>)}
              <label>Contrary evidence<select value={contrary} onChange={e=>{reset();setContrary(e.target.value);}}>
                <option value="">No contrary source selected</option>
                {evidence.filter(c=>c.available&&c.key!==selected).map(c=><option key={c.key} value={c.key}>{c.title} · {c.key}</option>)}
              </select></label>
              <button className="primary-button" disabled={!choice||!current?.available||Object.values(text).some(v=>!v.trim())}>Preview note <ArrowRight size={15} aria-hidden="true"/></button>
              {dirty&&<span className="research-hint">{remember?"Tab draft only":"Unsaved · keep this tab open"}</span>}
            </fieldset>
          </form>
          <p role="status">{busy?"Checking…":feedback}</p>
        </section>
        {note&&<NoteView key={note.fingerprint} note={note} context={destination}/>}
        {note&&!note.id&&<button className="primary-button" type="button" disabled={busy} onClick={()=>void run("save")}>Save dated note</button>}
        <section className="research-card" aria-label="Note history">
          <div className="research-bar"><h2>Saved notes</h2><History size={17} aria-hidden="true"/></div>
          {!history.length&&<p>No notes recorded by this date.</p>}
          {history.map(h=><div key={h.id}><a className="research-inspect" href={workspaceUrl({...destination,note:h.id})}
            target="_blank" rel="noreferrer">Note #{h.id} · as of {h.on} · saved {dateText(h.saved)} ↗</a>
            <p>Next test · {h.next_test}</p></div>)}
        </section>
      </div>
    </div>
    <SessionStudy key={data.display_key+":"+data.inputs} data={data}/>
  </>;
}
