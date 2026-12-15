"use client";

import {LearningPanel} from "./learning-panel";
import {WatchPanel} from "./watch-panel";
import {Basis,Memo} from "./memo";
import {PortfolioPanel} from "./portfolio-panel";
import {ForecastPanel} from "./forecast-panel";
import {Financials} from "./case-financials";
import {ClaimPanel} from "./claim-panel";
import Link from "next/link";
import {useEffect,useState} from "react";
import {useRouter} from "next/navigation";
import {createIdea,type Catalog,type CaseFile,type Listing} from "@/lib/api/cases";
import type {ResearchList} from "@/lib/api/research-lists";
import type {Workspace} from "@/lib/api/workspace";
import {CaseForm,Details,Field,Select,Sources,failure,text,number,type EditProps} from "./case-form";

function useReady(){
  const [ready,setReady]=useState(false);
  useEffect(()=>setReady(true),[]);
  return ready;
}

const name=(c:Listing)=>[c.name,c.ticker,c.primary_exchange??c.market,c.currency].filter(Boolean).join(" · ");
function Links({catalog,lists,required,book}:{catalog:Catalog;lists:ResearchList[];required:boolean;book?:number|null}){
  const [list,setList]=useState("");
  const members=lists.find(l=>String(l.id)===list)?.members;
  return <>
    {!!lists.length&&<label className="field">Research list<select name="list_id" value={list} onChange={e=>setList(e.target.value)}>
      <option value="">All listings</option>{lists.map(l=><option key={l.id} value={l.id}>{l.name}</option>)}
    </select></label>}
    <Select key={list} name="company_id" label="Issuer and listing" optional={!required&&!list}
      options={catalog.companies.filter(c=>!members||members.some(m=>m.company_id===c.id)).map(c=>[String(c.id),name(c)])}/>
    {book?<input type="hidden" name="portfolio_id" value={book}/>:<Select name="portfolio_id" label="Portfolio (optional)" optional
      options={catalog.portfolios.map(p=>[String(p.id),p.name])}/>}
  </>;
}
const links=(f:FormData)=>({company_id:number(f,"company_id"),list_id:number(f,"list_id"),portfolio_id:number(f,"portfolio_id")});

export function Ideas({catalog,lists}:{catalog:Catalog;lists:ResearchList[]}){
  const router=useRouter();
  const ready=useReady();
  const [request,setRequest]=useState("");
  const [issue,setIssue]=useState("");
  const [busy,setBusy]=useState(false);
  const [q,setQ]=useState("");
  const [company,setCompany]=useState<number|null>(null);
  const matches=catalog.items.filter(c=>!!company&&c.company_id===company||q.length>4&&c.question.toLowerCase().includes(q));
  return <div className="case-grid">
    <section><h2>New idea</h2><p>Start with a question. You can connect a listing later.</p>
      <form method="post" className="case-form" onChange={e=>{
        const f=new FormData(e.currentTarget);setRequest("");setQ(text(f,"question")?.toLowerCase()??"");setCompany(number(f,"company_id"));
      }} onSubmit={async e=>{
        e.preventDefault();if(busy)return;
        const f=new FormData(e.currentTarget),token=request||crypto.randomUUID();setRequest(token);setBusy(true);
        try{
          const result=await createIdea({...links(f),request_id:token,...Object.fromEntries(
            ["question","origin","observed_on","observation"].map(k=>[k,text(f,k)]))});
          router.push("/cases?id="+result.id);
        }catch(err){setIssue(failure(err));setBusy(false)}
      }}>
        <fieldset disabled={!ready||busy}>
          <Field name="question" label="What do you want to find out?"/>
          <Field name="observation" label="What caught your attention?"/>
          <Field name="origin" label="Where did you see it?"/>
          <Field name="observed_on" label="Observed on" type="date" value={catalog.today} max={catalog.today}/>
          <Links catalog={catalog} lists={lists} required={false}/>
        </fieldset>
        {!!matches.length&&<aside>Possible duplicates{matches.slice(0,4).map(c=><p key={c.id}><Link href={"/cases?id="+c.id}>{c.question}</Link></p>)}</aside>}
        {issue&&<p role="alert">{issue}</p>}
        <button className="primary-button" disabled={!ready||busy}>{busy?"Opening…":"Save idea"}</button>
      </form></section>
    <section><h2>Resume case</h2>{!catalog.items.length&&<p>Your first idea will appear here.</p>}
      {catalog.items.map(c=><article key={c.id}><Link href={"/cases?id="+c.id}>{c.question}</Link>
        <p>{c.listing?.ticker??"No ticker"} · {c.choice} · {c.ownership} · {c.observed_on}</p>
        {c.reopen&&<strong>{c.reopen}</strong>}
        {c.reason&&<p>{c.reason}</p>}{c.next_test&&<strong>{c.due_now?"Due now":c.due} · {c.next_test}</strong>}</article>)}</section>
  </div>;
}

function Triage({item,desk,onSave}:EditProps){
  const [choice,setChoice]=useState("");
  return <CaseForm item={item} onSave={onSave} label="decision" build={f=>({
    kind:"decision",choice,reversal:text(f,"reversal"),reason:text(f,"reason"),gaps:text(f,"gaps"),support:text(f,"support"),contrary:text(f,"contrary"),
    due:text(f,"due"),next_test:text(f,"next_test"),version:number(f,"version"),alternative:text(f,"alternative")
  })} render={data=><Basis data={data}/>}>
    <label className="field">Research decision<select required value={choice} onChange={e=>setChoice(e.target.value)}>
      <option value="">Choose a path…</option><option value="pass">Pass</option><option value="watch">Watch</option>
      <option value="investigate">Investigate</option><option value="supported">Thesis supported</option></select></label>
    <Field label="Your reasoning" name="reason"/>
    {choice&&choice!=="pass"&&<><Field label="Next test" name="next_test"/><Field label="Review date" type="date" name="due"/></>}
    <Field label="What would change your view? (optional)" name="reversal" optional/>
    <Field label="Known gaps (optional)" name="gaps" optional/>
    <Field label="Alternative considered (optional)" name="alternative" optional/>
    {desk&&<>
      <Sources name="support" label="Evidence for" desk={desk} optional/>
      <Sources name="contrary" label="Evidence against" desk={desk} optional/>
      <Select name="version" label="Saved model (optional)" optional options={desk.versions.map(v=>[String(v.id),v.scenario+" #"+v.id+" · "+v.saved.slice(0,10)])}/>
    </>}
  </CaseForm>;
}

export function Editor({initial,desk,catalog,lists}:{initial:CaseFile;desk:Workspace|null;catalog:Catalog;lists:ResearchList[]}){
  const ready=useReady();
  const [item,setItem]=useState(initial);
  const [notice,setNotice]=useState("");
  const onSave=(saved:CaseFile)=>{
    if(saved.company_id!==item.company_id||saved.portfolio_id!==item.portfolio_id){window.location.reload();return}
    setItem(saved);setNotice("Saved revision "+saved.revision+". Earlier decisions are unchanged.");
  };
  const props={item,desk,onSave};
  const first=item.history[0];
  const decisions=item.history.filter(x=>x.kind==="decision").reverse();
  return <>
    <Link href="/cases">All ideas</Link>
    <h1>{item.question}</h1>
    <p>{item.listing?name(item.listing):"Listing unassigned"} · {item.ownership} · {item.evidence_state}</p>
    <p>{String(first.observation)} · {String(first.origin)} · {item.observed_on}</p>
    {notice&&<p role="status">{notice}</p>}
    {item.company_id&&!desk&&<p role="alert">Evidence unavailable. <a href={"/cases?id="+item.id}>Retry</a></p>}
    {desk?.truncated&&<p>Partial evidence list. Use the research workspace to inspect other sources.</p>}
    {item.next_test&&<p className="case-preview"><strong>{item.due_now?"Review due":item.due}</strong> · {item.next_test}</p>}
    {!ready?<p role="status">Preparing private controls…</p>:<>
    {item.company_id&&<ClaimPanel key={"claims"+item.revision} {...props}/>}
    {item.company_id&&<Financials key={"financial"+item.revision} {...props}/>}
    {item.company_id&&<ForecastPanel key={"forecast"+item.revision} {...props}/>}
    {item.company_id&&!item.portfolio_id&&catalog.portfolios.length>0&&<details>
      <summary>Connect a portfolio</summary>
      <p>Use one portfolio for later comparisons. This preserves the original research-only record and cannot post a trade.</p>
      <CaseForm item={item} onSave={onSave} label="portfolio link" build={f=>({kind:"listing",company_id:item.company_id,portfolio_id:number(f,"portfolio_id")})}>
        <Select name="portfolio_id" label="Portfolio for this case" options={catalog.portfolios.map(p=>[String(p.id),p.name])}/>
      </CaseForm>
    </details>}
    {item.company_id&&<PortfolioPanel key={"capital"+item.revision} {...props} today={catalog.today}/>}
    <Memo key={"memo"+item.revision} item={item}/>
    {item.company_id&&<WatchPanel key={"watch"+item.revision} {...props} today={catalog.today}/>}
    <LearningPanel key={"outcomes"+item.revision} {...props} today={catalog.today}/>
    <div key={item.revision} className="case-grid">
      <section><h2>{decisions.length?"Record a new view":"Decide what comes next"}</h2>
        <Triage {...props}/></section>
      <section><h2>Decision history</h2>
        {!decisions.length&&<p>No decision recorded yet. A pass needs only a reason.</p>}
        {decisions.map(d=><article key={d.revision}>
          <strong>{d===decisions.at(-1)?"Original":"Revision "+d.revision} · {d.recorded.slice(0,10)}</strong>
          <Basis data={d}/><Details data={d} company={item.company_id}/></article>)}
        {!item.company_id&&<><h3>Connect a listing</h3>
          <CaseForm item={item} onSave={onSave} label="listing" build={f=>({kind:"listing",...links(f)})}>
            <Links catalog={catalog} lists={lists} required book={item.portfolio_id}/></CaseForm></>}
      </section>
    </div>
    </>}
  </>;
}
