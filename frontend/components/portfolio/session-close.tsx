"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useRef, useState, useTransition } from "react";
import { closeHref, closeSource, saveClose, type PriceConflict, type SessionClose } from "@/lib/api/portfolio-close";

const words=(s:string)=>s.replaceAll("_"," ");
const pct=(n:number|null)=>n===null?"Unavailable":n.toFixed(2)+"%";
const when=(s?:string|null)=>s?new Date(s).toISOString().slice(0,19).replace("T"," ")+" UTC":"Unrecorded";
const names:Record<string,string>={opening:"Opening",external:"External flows",income:"Income",fees_tax:"Fees and taxes",
  market:"Securities incl. FX and trades",cash_fx:"Cash FX",residual:"Residual",closing:"Closing",rounding:"Display rounding"};

function QuoteComparison({ticker,currency,info,open}:{
  ticker:string;currency:string;info:PriceConflict;open:boolean;
}) {
  return <details open={open} className="border-t">
    <summary className="cursor-pointer py-3">
      <strong>{ticker}</strong> · {info.count} records · {info.same_display_price
        ?"Same at two decimals":"Different at two decimals"}
      <span className="ml-3 tabular-nums">{currency} {info.spread} apart per unit</span>
    </summary>
    <div className="mb-4 space-y-2">
      <p className="text-muted-foreground">Difference across the holding before currency conversion ·{" "}
        <strong className="tabular-nums text-foreground">{currency} {info.position_spread}</strong>
        {" "}· First seen {when(info.first_seen)}</p>
      {info.quotes.length<info.count && <p>Showing {info.quotes.length} of {info.count} records, including the first disagreement and both extremes.</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-left" aria-label={ticker+" conflicting prices"}>
          <thead><tr>{["Source","Price ("+currency+")","Basis","Source time","Known by"].map(label=>
            <th key={label} scope="col" className="py-2 pr-3 font-medium">{label}</th>)}</tr></thead>
          <tbody>{info.quotes.map(q=>{
            const url=closeSource(q.source);
            return <tr key={q.price_id} className="border-t align-top">
              <th scope="row" className="max-w-48 break-words py-2 pr-3 font-normal">
                {url?<a className="underline" href={url} target="_blank" rel="noreferrer">{q.provider}</a>:q.provider}
                <p className="text-xs text-muted-foreground">Price #{q.price_id}{q.run_id!==null && " · Run #"+q.run_id}</p>
                {q.mock && <strong>Mock Data</strong>}
              </th>
              <td className="py-2 pr-3 font-medium tabular-nums">{q.price}</td>
              <td className="py-2 pr-3">{words(q.status)}<p className="text-xs text-muted-foreground">{words(q.price_type)}</p></td>
              <td className="py-2 pr-3 tabular-nums">{when(q.source_time)}</td>
              <td className="py-2 tabular-nums">{when(q.available)}
                <details className="text-xs text-muted-foreground"><summary className="cursor-pointer">Record timing</summary>
                  <p>Observed {when(q.observed)}</p><p>Ingested {when(q.ingested)}</p>
                </details>
              </td>
            </tr>;
          })}</tbody>
        </table>
      </div>
    </div>
  </details>;
}

export function SessionClosePanel({id,report:r}:{id:number;report:SessionClose}) {
  const router=useRouter();
  const historical=!!useSearchParams().get("cutoff");
  const conflicts=r.lines.filter(line=>line.conflict);
  const [pending,start]=useTransition();
  const busy=useRef(false);
  const [saving,setSaving]=useState(false);
  const [notice,setNotice]=useState("");
  const money=(n:number|null)=>n===null?"Unavailable":n.toLocaleString("en-US",{maximumFractionDigits:2,minimumFractionDigits:2});
  const b=r.benchmark;
  function download() {
    const url=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"}));
    const link=document.createElement("a");
    link.href=url;
    link.download="session-"+id+"-"+r.session+".json";
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  return <section className="space-y-4 rounded-xl border bg-card p-5" aria-label="Close reconciliation">
    <div className="flex items-start justify-between gap-5">
      <div>
        <h2 className="text-xl font-semibold">{r.session} · {words(r.status)} {r.mock && "· Mock Data"}</h2>
        <p className="text-sm text-muted-foreground">Calculation · Known by {when(r.cutoff)} · {r.currency} · No independent account statement</p>
        {historical && <Link className="text-sm underline" prefetch={false}
          href={closeHref(id,r.session,b.basis)}>Return to latest evidence</Link>}
      </div>
      <button className="secondary-button" onClick={download}>Export reconciliation</button>
    </div>
    <div className="grid grid-cols-4 gap-4">
      {Object.entries({"Reported close":r.original_total,"Candidate":r.total,"Securities":r.market,"Cash":r.cash}).map(([name,n])=>
        <div key={name} className="rounded-lg border p-3"><p className="text-sm text-muted-foreground">{name}</p>
          <strong className="text-lg tabular-nums">{money(n)}</strong></div>)}
    </div>
    {!!r.blockers.length && <p className="basis-note">Held for review · {r.blockers.map(words).join(" · ")}</p>}
    {conflicts.length>0 && <section aria-label="Price conflicts" className="rounded-lg border px-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 py-4">
        <div className="max-w-md">
          <h3 className="font-semibold">Why the close is on hold</h3>
          <p className="text-muted-foreground">The stored prices disagree before rounding. No price was selected for the affected holdings. The reported close is unchanged.</p>
        </div>
        {r.replay_cutoff?<Link className="secondary-button" prefetch={false}
          href={closeHref(id,r.session,b.basis,r.replay_cutoff)}>Replay before conflict · {when(r.replay_cutoff)}</Link>
          :<p className="text-muted-foreground">No earlier preview available for the whole portfolio.</p>}
      </div>
      {conflicts.map((line,index)=><QuoteComparison key={line.company_id} ticker={line.ticker}
        currency={line.currency} info={line.conflict!} open={index===0}/>)}
    </section>}
    <p className="text-sm">Recent sessions without a reported close · {r.gaps.length?r.gaps.map(d=>
      <Link key={d} className="underline mr-3" href={"/portfolio/"+id+"?tab=close&session="+d+"&basis="+b.basis}>{d}</Link>):"None in this window"}</p>
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm"><thead><tr>
        {["Holding","Price basis","Source","Market value","Research"].map(h=><th key={h} className="py-2">{h}</th>)}
      </tr></thead><tbody>
        {r.lines.map(line=><tr key={line.ticker+line.company_id} className="border-t align-top">
          <td className="py-3"><Link className="font-medium underline" href={"/companies/"+line.company_id}>{line.ticker}</Link><p>{line.quantity} units</p></td>
          <td className="py-3">{words(line.status)}<p>{line.currency} {line.price??"Unavailable"}</p>
            {line.lag_days!==null && <p>{line.lag_days} day ingestion lag</p>}</td>
          <td className="py-3">{line.conflict?line.conflict.count+" records disagree":closeSource(line.source)?
            <a href={closeSource(line.source)!} className="underline" target="_blank" rel="noreferrer">{line.provider}</a>:line.provider||"No eligible source"}
            {line.price_id && " · #"+line.price_id}
            <details><summary className="cursor-pointer">Session and timing</summary>
              <p>{line.price_type && words(line.price_type)} · {line.as_of??r.session}</p>
              <p>Session close · {when(line.session_close)}</p><p>Observation · {when(line.source_time)}</p>
              <p>Seen · {when(line.observed)}</p><p>Ingested · {when(line.ingested)}</p>
              {line.fx_id && <p>FX observation #{line.fx_id}</p>}</details>
          </td>
          <td className="py-3 tabular-nums">{money(line.value)}</td>
          <td className="py-3 max-w-60">
            <Link className="underline" href={"/daily-brief?portfolio_id="+id}>{line.claim_id?"Claim #"+line.claim_id:"Review earnings"}</Link>
            <p>{line.model_id?<Link className="underline" href={"/companies/"+line.company_id+"/valuation/"+line.model_id}>
              Base scenario effect {money(line.modeled_effect)}</Link>:line.exclusion}</p>
          </td>
        </tr>)}
      </tbody></table>
    </div>
    <div className="grid grid-cols-2 gap-6 text-sm">
      <div className="space-y-2">
        <h3 className="font-semibold">Reconciliation {r.opening_date && "from "+r.opening_date}</h3>
        {r.waterfall?["opening","external","income","fees_tax","market","cash_fx","rounding","residual","closing"].map(k=>
          <p className="flex justify-between border-b pb-1" key={k}><span>{names[k]}</span><strong className="tabular-nums">{money(r.waterfall![k])}</strong></p>)
          :<p>Requires a prior replayable close, complete ledger, eligible prices and dated FX.</p>}
        <details><summary className="cursor-pointer">Cash flows and actions · {r.flows.length}</summary>
          {r.flows.map(f=><p key={f.id}>#{f.id} · {f.date} · {f.kind} {f.ticker} · {f.quantity} · {money(f.amount)} · fees {f.fees} {f.currency}</p>)}</details>
        <p className="text-muted-foreground">Cash posts to six decimal places. Display rounds half up to cents. A residual above one cent prevents reconciliation.</p>
      </div>
      <div className="space-y-2">
        <h3 className="font-semibold">Benchmark · {b.ticker||"Not selected"} · {words(b.basis)}</h3>
        <p>Portfolio {pct(b.portfolio_pct)} · Benchmark {pct(b.return_pct)} · Difference {b.difference_pp===null?"unavailable":b.difference_pp.toFixed(2)+" pp"}</p>
        <p>{b.reason}</p>
        {b.listing && <details><summary>Benchmark evidence · {b.listing.provider}</summary>
          <p>{b.listing.symbol ?? "No provider symbol"} · {b.listing.currency} · effective {b.listing.effective}</p>
          <p>Configuration saved {when(b.listing.selected_at)}. {b.listing.retrospective && "Selected after this cutoff. This is a retrospective comparison."}</p>
          {b.marks?.map(mark => <p key={mark.date}>
            {mark.mock && "Mock Data · "}{mark.date} · {words(mark.status)}
            {mark.price && <> · {mark.price} · {words(mark.price_type || "")} · {words(mark.adjustment || "")}
              {" "}· source {when(mark.source_time)} · observed {when(mark.observed)}
              {closeSource(mark.source) ? <> · <a className="underline" href={closeSource(mark.source)!}
                target="_blank" rel="noopener noreferrer">Quote #{mark.price_id} ↗</a></> : " · Quote #"+mark.price_id}</>}
          </p>)}
        </details>}
        <p className="text-muted-foreground">Deposits and withdrawals affect the investor’s balance. Their timing can make the investor’s experience differ from the return on the holdings.</p>
        <h3 className="font-semibold pt-2">Saved base scenarios · Estimate</h3>
        <p>Covered {pct(r.scenario.covered_pct)} · {money(r.scenario.covered)} · Unmodeled and cash {money(r.scenario.uncovered)}</p>
        <p>Modeled difference {money(r.scenario.effect)}. Scenarios never change reported performance.</p>
        <Link href={"/portfolio/"+id+"?tab=setup"} className="underline">Review benchmark and inputs</Link>
      </div>
    </div>
    <form className="flex items-end gap-3 border-t pt-4" onSubmit={async e=>{
      e.preventDefault();if (busy.current||pending) return;
      const reason=String(new FormData(e.currentTarget).get("reason")||"").trim();
      busy.current=true;setSaving(true);
      try {
        const saved=await saveClose(id,r,reason);
        setNotice("Proposal #"+saved.id+" saved. Reported performance is unchanged.");
        start(()=>router.refresh());
      } catch(error) {
        setNotice(error instanceof Error?error.message:"Unable to save proposal.");
      } finally {busy.current=false;setSaving(false);}
    }}>
      <label className="flex-1">Reason for proposal<input name="reason" className="block border rounded-md bg-background w-full p-2" maxLength={300} required disabled={r.total===null||!!r.saved_id}/></label>
      <button className="secondary-button" disabled={r.total===null || !!r.saved_id || saving || pending}>
        {r.saved_id?"Saved proposal #"+r.saved_id:"Save separate proposal"}</button>
    </form>
    <p role="status">{notice}</p>
    <p className="text-sm text-muted-foreground">Proposals never replace a recorded close. Price dates without a source timestamp remain provisional.</p>
    {r.history.map(h=><div key={h.id} className="text-sm border-t pt-2">
      <b>Proposal #{h.id} · {money(h.total)}</b> · {when(h.created)} · {h.status} · {h.reason}
      {h.supersedes && " · Revises proposal #"+h.supersedes} · Price IDs {h.sources.join(", ")}
    </div>)}
  </section>;
}
