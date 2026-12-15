"use client";

import { useEffect, useState } from "react";
import { Columns2 } from "lucide-react";
import type { Model, Workspace } from "@/lib/api/workspace";
import {valueText, workspaceUrl, type Destination} from "@/lib/workspace-context";
import {SidePanel} from "./source-drawer";

export function Changes({model,full=false,only=false}:{model:Model;full?:boolean;only?:boolean}){
  const rows=model.rows.filter(item=>!only||item.changed);
  if(!rows.length)return <p>{model.previous?"No changed inputs in this comparison.":"First recorded version in this scenario."}</p>;
  return <div tabIndex={0} className="research-scroll" role="region" aria-label="Saved assumption comparison">
    <table className="research-inputs"><caption>User Assumption · {full?"Full precision":"≈ indicates rounding"}</caption>
      <thead><tr><th>Input</th><th>Units</th><th>{model.previous?"#"+model.previous:"Prior"}</th><th>#{model.id}</th></tr></thead>
      <tbody>{rows.map(r=><tr key={r.field}>
        <th scope="row">{r.field.replaceAll("_"," ")}{r.changed&&<strong>Changed</strong>}</th>
        <td>{r.old_unit&&r.old_unit!==r.unit?r.old_unit+" → ":""}{r.unit}</td>
        <td>{model.previous?valueText(r.previous,full):"No prior"}</td>
        <td className={r.changed?"research-changed":undefined}>{valueText(r.current,full)}</td>
      </tr>)}</tbody>
    </table>
  </div>;
}

export function ModelCompare({data,destination}:{data:Workspace;destination:Destination}){
  const model=data.model;
  const storage="marketagent:table:"+data.display_key;
  const [full,setFull]=useState(false);
  useEffect(()=>{try{setFull(localStorage.getItem(storage)==="full");}catch{}},[storage]);
  if(!model)return <p>No saved valuation version available by this date.</p>;
  const count=model.rows.filter(row=>row.changed).length;
  return <section aria-label="Model inputs" className="research-card">
    <div className="research-bar"><h2>Model inputs</h2>
      <SidePanel title="Changed assumptions" button={<><Columns2 size={15} aria-hidden="true"/> Compare {count} changes</>}>
        <Changes model={model} only full/>
      </SidePanel>
    </div>
    <label>Saved version<select value={model.id} onChange={e=>window.location.assign(workspaceUrl({...destination,version:Number(e.target.value),note:undefined}))}>
      {data.versions.map(v=><option key={v.id} value={v.id}>#{v.id} · {v.scenario} · {v.saved.slice(0,10)} · model {v.model}</option>)}
    </select></label>
    <p>{model.stale?"Stale · review the saved assumptions. ":""}{model.missing.length?
      "Missing required inputs · "+model.missing.map(s=>s.replaceAll("_"," ")).join(", "):
      "Required fields populated. Check the evidence before relying on the model."}</p>
    <details><summary>All saved inputs · {model.rows.length}</summary>
      <div className="research-bar">
        <button type="button" className="secondary-button" aria-pressed={full} onClick={()=>{
          setFull(!full);try{localStorage.setItem(storage,!full?"full":"compact");}catch{}
        }}>{full?"Compact values":"Expand precision"}</button>
        <a className="research-inspect" href={"/companies/"+data.company_id+"/valuation/"+model.model+"?version="+model.id}
          target="_blank" rel="noreferrer">Open saved model ↗</a>
      </div>
      <Changes model={model} full={full}/>
    </details>
  </section>;
}
