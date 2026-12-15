"use client";

import {useState} from "react";
import type {Snapshot} from "@/lib/api/cases";
import {CaseForm,Field,number,text,type EditProps} from "./case-form";

type Row={name:string;hold?:string;change:number;weight:number|null;cash:number|null;total:number|null;known_loss:number|null;unknown:number[];conflicts:string[]};
const fmt=(n:number|null)=>n==null?"Unavailable":n.toLocaleString(undefined,{maximumFractionDigits:4});
export function Comparison({data}:{data:Snapshot}){
  return <>
    <p>Hypothetical · {String(data.as_of)} to {String(data.ends)} · {String(data.currency)} · only the funding slice changes</p>
    {(data.rows as Row[]).map(r=><article key={r.name}>
      <strong>{r.name} · {r.hold??("Change vs unchanged "+fmt(r.change))}</strong>
      {!r.hold&&<>
        <p>Starting value after costs {fmt(r.total)} · Cash {fmt(r.cash)} · Issuer weight {r.weight==null?"Unavailable":fmt(r.weight)+"%"}</p>
        {data.shock!=null&&<p>{String(data.shock)} · Known loss {fmt(r.known_loss)} · {r.unknown.length} positions with unknown exposure</p>}
        {r.conflicts.map(c=><p key={c}>{c}</p>)}
      </>}
    </article>)}
  </>;
}

export function PortfolioPanel(props:EditProps&{today:string}){
  const {item,today}=props;
  const [fund,setFund]=useState("");
  const ctx=item.capital;
  const policy=ctx?.policy;
  const currency=ctx?.currency??item.current.listing?.currency;
  const holdings=ctx?.lines??[];
  const issuers=[...holdings.filter(l=>l.company_id!==item.company_id),{company_id:item.company_id!,ticker:item.listing!.ticker}];
  return <details>
    <summary>Compare uses of capital · {ctx?item.current.portfolio?.name:"Research only"}</summary>
    <p>Estimates in {currency??"unknown currency"}. Changes are hypothetical. No trades are recorded.</p>
    {ctx?<><p>Recorded snapshot {ctx.as_of??"unavailable"} · Cash {ctx.cash??"unknown"} · Total {ctx.total??"unknown"}</p>
      <p>{policy?policy.name+" · effective "+policy.effective:"No portfolio policy"} · {policy?.benchmark??"No benchmark"} · {policy?.horizon?policy.horizon+" days":"No horizon"} · Cash floor {policy?.minimum_cash??"unset"} · Weight cap % {policy?.max_weight??"unset"}</p>
      <details><summary>Set portfolio objectives</summary>
        <CaseForm {...props} label="objectives" build={f=>({kind:"policy",name:text(f,"name"),effective:text(f,"effective"),
          horizon:number(f,"horizon"),benchmark:text(f,"benchmark"),minimum_cash:number(f,"minimum_cash"),max_weight:number(f,"max_weight")})}>
          <Field name="name" label="Policy name" value={policy?.name}/>
          <Field name="effective" label="Effective date" type="date" min={policy?.effective} max={today} value={today}/>
          <Field name="horizon" label="Preferred days" type="number" step="1" min={1} optional value={policy?.horizon??undefined}/>
          <Field name="benchmark" label="Benchmark" optional value={policy?.benchmark??undefined}/>
          <Field name="minimum_cash" label="Cash floor" type="number" min={0} optional value={policy?.minimum_cash??undefined}/>
          <Field name="max_weight" label="Issuer limit %" type="number" min={0} max={100} optional value={policy?.max_weight??undefined}/>
        </CaseForm></details></>:<p>Cash comparison only. Holdings, funding capacity and weights are unknown.</p>}
    {ctx?.hold||!currency?<p>{ctx?.hold??"Listing currency unavailable."}</p>:
    <CaseForm {...props} label="comparison" render={data=><Comparison data={data}/>} build={f=>({
      kind:"allocation",currency,days:number(f,"days"),amount:number(f,"amount"),fee:number(f,"fee"),
      appreciation:number(f,"appreciation"),income:number(f,"income"),cash_rate:number(f,"cash_rate"),
      replace:number(f,"replace"),foregone_total:number(f,"foregone_total"),shock:text(f,"shock"),loss:number(f,"loss"),
      exposure:Object.fromEntries(issuers.filter(l=>text(f,"share"+l.company_id)!==null).map(l=>[l.company_id,number(f,"share"+l.company_id)]))
    })}>
      <p>Enter percentage changes over the entire period. Use zero for an explicit zero. DCF gaps are separate.</p>
      <div className="case-grid">
        <Field label="Test amount" name="amount" type="number" min={0}/>
        <Field label="All costs" name="fee" type="number" min={0}/>
        <Field label="Comparison days" name="days" type="number" min={1} step="1" value={policy?.horizon??undefined}/>
        <Field label="Price change %" name="appreciation" type="number"/>
        <Field label="Cash distributions %" name="income" type="number" min={0}/>
        <Field label="Cash return %" name="cash_rate" type="number"/>
      </div>
      {ctx&&<label className="field">Replacement source<select name="replace" value={fund} onChange={e=>setFund(e.target.value)}>
        <option value="">Cash only</option>{holdings.filter(l=>l.company_id!==item.company_id).map(l=>
          <option key={l.company_id} value={l.company_id}>{l.ticker} · {fmt(l.market_value_base)}</option>)}</select></label>}
      {fund&&<Field label="Holding total return including income %" name="foregone_total" type="number"/>}
      <details><summary>Common shock (optional)</summary>
        <p>Estimate the share of each position exposed to the same shock. Blank means unknown.</p>
        <Field label="Shared risk" name="shock" optional/>
        <Field label="Loss on affected value %" name="loss" type="number" optional min={0} max={100}/>
        {issuers.map(l=><Field key={l.company_id} label={l.ticker+" exposure %"} name={"share"+l.company_id} type="number" optional min={0} max={100}/>)}
      </details>
    </CaseForm>}
    {item.history.filter(h=>h.kind==="allocation"||h.kind==="policy").reverse().map(h=>
      <details key={h.revision}><summary>Saved {h.kind} #{h.revision}</summary>
        {h.kind==="allocation"&&<Comparison data={h}/>}<pre>{JSON.stringify(h,null,2)}</pre></details>)}
  </details>;
}
