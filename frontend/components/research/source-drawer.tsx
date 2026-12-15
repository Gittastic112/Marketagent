"use client";

import { useCallback, useId, useRef, useState, type ReactNode } from "react";
import { ArrowUpRight, BookOpen, X } from "lucide-react";
import { getSource, type Citation } from "@/lib/api/workspace";
import { useLatestResource } from "@/lib/use-latest-resource";
import { evidenceTime, workspaceUrl, type Destination } from "@/lib/workspace-context";

type SourceProps = {company:number; source:string; on?:string; expected?:string; context?:Destination};

export function SidePanel({title,button,children}:{title:string;button:ReactNode;children:ReactNode}){
  const id=useId();
  const dialog=useRef<HTMLDialogElement>(null);
  const opener=useRef<HTMLButtonElement>(null);
  const [active,setActive]=useState(false);
  return <>
    <button type="button" ref={opener} className="research-inspect" aria-haspopup="dialog"
      onClick={()=>{setActive(true);dialog.current?.showModal();}}>{button}</button>
    <dialog className="research-drawer" aria-labelledby={id} ref={dialog}
      onKeyDown={e=>{if(e.key==="Escape")e.stopPropagation();}}
      onClose={()=>{setActive(false);opener.current?.focus({preventScroll:true});}}>
      <div className="research-bar">
        <h2 id={id}>{title}</h2>
        <button type="button" aria-label="Close panel" className="secondary-button" onClick={()=>dialog.current?.close()}>
          <X size={16} aria-hidden="true"/> Close
        </button>
      </div>
      {active&&children}
    </dialog>
  </>;
}

function Evidence({company,source,on,expected,context}:SourceProps){
  const loader=useCallback(()=>getSource(company,source,on),[company,source,on]);
  const probe=useLatestResource(loader);
  if(probe.status==="loading")return <p role="status">Checking the stored source…</p>;
  if(!probe.data)return <div><p role="alert">Source unavailable. Check sign-in, research date and source access.</p>
    <button type="button" className="secondary-button" onClick={()=>void probe.reload().catch(()=>{})}>Try again</button></div>;
  const card=probe.data;
  if(expected&&card.fingerprint!==expected)return <p role="alert">Source changed. This version cannot verify the earlier citation. Refresh the research view.</p>;
  const query=new URLSearchParams({company_id:String(company),source});
  if(on)query.set("on",on);
  if(expected)query.set("expected",expected);
  if(context)query.set("back",workspaceUrl(context));
  return <>
    <SourceBody card={card} on={on}/>
    <a href={"/research/workspace/source?"+query} target="_blank" rel="noreferrer" className="research-inspect">
      Full-page evidence <ArrowUpRight size={15} aria-hidden="true"/>
    </a>
  </>;
}

export function SourceBody({card,on}:{card:Citation;on?:string}){
  const historical=on&&on<new Date().toISOString().slice(0,10);
  return <article className="research-citation">
    <span className="badge">{card.claim}</span>
    <h3>{card.title}</h3>
    <p>{card.document}</p>
    <dl>
      <dt>Source type</dt><dd>{card.type.replaceAll("_"," ")}</dd>
      <dt>Published or dated</dt><dd>{evidenceTime(card.published)}</dd>
      <dt>Observed locally</dt><dd>{evidenceTime(card.observed)}</dd>
      <dt>Locator</dt><dd>{card.locator}</dd>
      <dt>Review</dt><dd>{card.review.replaceAll("_"," ")} · {card.certainty} confidence</dd>
    </dl>
    {card.missing.length>0&&<p>Unverified fields · {card.missing.join(", ")}</p>}
    {!card.available?<p role="alert">Source disabled or expired. Recheck access before using this evidence.</p>:
      card.excerpt?<blockquote>{card.page&&<strong>Page {card.page} · </strong>}<mark>{card.excerpt}</mark></blockquote>:
      <p>No passage stored for this reference.</p>}
    <p>{card.exportable?"Reported figure and reference can be exported.":"Local inspection only. Reference excluded from exports."}</p>
    {card.available&&card.href&&!historical&&<a href={card.href} className="research-inspect" target="_blank" rel="noreferrer">
      Open original document <ArrowUpRight size={15} aria-hidden="true"/></a>}
    {historical&&<p>Historical view · later document revisions are excluded.</p>}
  </article>;
}

export function SourceDrawer(props:SourceProps & {label?:string}){
  return <SidePanel title="Source evidence" button={<><BookOpen aria-hidden="true" size={15}/>{props.label??"Inspect source"}</>}>
    <Evidence {...props}/>
  </SidePanel>;
}
