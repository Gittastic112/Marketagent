"use client";

import {useRef, useState} from "react";
import {TextField} from "@/components/form-fields";
import {benchmarkSeries, type BenchmarkSeries} from "@/lib/api/portfolio-close";
import type {PortfolioBenchmarkConfig} from "@/lib/api/portfolio";

export function BenchmarkFields({id, benchmark, currency}:{
  id:number;benchmark:PortfolioBenchmarkConfig|null;currency:string
}) {
  const [fields,setFields]=useState({
    ticker:benchmark?.ticker ?? "", currency:benchmark?.currency ?? currency,
    provider_name:benchmark?.provider_name ?? "manual", provider_symbol:benchmark?.provider_symbol ?? "",
    company:benchmark?.benchmark_company_id ?? null
  });
  const [rows,setRows]=useState<BenchmarkSeries[]>([]);
  const [status,setStatus]=useState("");
  const [busy,setBusy]=useState(false);
  const sequence=useRef(0);
  function change(key:"ticker"|"currency"|"provider_name"|"provider_symbol",value:string) {
    sequence.current++;
    setRows([]); setStatus(""); setBusy(false);
    setFields({...fields,[key]:value,company:null});
  }
  async function search() {
    const request=++sequence.current;
    setBusy(true); setRows([]); setStatus("Looking up stored prices…");
    try {
      const data=await benchmarkSeries(id,fields.ticker.trim());
      if (request!==sequence.current) return;
      setRows(data.series);
      setStatus(data.truncated ? "Showing the first 50 series." : !data.series.length ?
        "No linked daily series found. Check the ticker or import dated prices." :
        "Choose a series to fill in the form. Check its dates before saving.");
    } catch {
      if (request===sequence.current) setStatus("Stored prices unavailable. Retry the lookup.");
    } finally {
      if (request===sequence.current) setBusy(false);
    }
  }
  function choose(row:BenchmarkSeries) {
    setFields({ticker:row.ticker,currency:row.currency,provider_name:row.provider_name,
      provider_symbol:row.provider_symbol ?? "",company:row.company_id});
    setRows([]);
    setStatus((row.mock?"Mock Data · ":"")+row.name+" selected. Save the benchmark to apply.");
  }
  return <>
    <input name="benchmark_company_id" type="hidden" value={fields.company ?? ""}/>
    <TextField value={fields.ticker} id="benchmark-ticker" label="Ticker" name="ticker" required maxLength={20}
      onChange={e=>change("ticker",e.target.value)}/>
    <div className="space-y-2 text-sm">
      <button type="button" className="secondary-button" disabled={busy || !fields.ticker.trim()} onClick={search}>Find stored series</button>
      <p role="status">{status}</p>
      {rows.map((row,index)=><button type="button" key={index} className="block rounded-lg border p-2 text-left" onClick={()=>choose(row)}>
        {row.mock && "Mock Data · "}{row.name} · {row.primary_exchange || "Venue unknown"} · {row.currency}
        <br/>{row.provider_name} · {row.provider_symbol || "No provider symbol"} · {row.observations} observations
        <br/>{row.first} to {row.last}
      </button>)}
      <p>{fields.company ? "Linked to company #"+fields.company+". Close checks both dates independently." :
        "No company linked. Saving text alone leaves the close comparison unavailable."}</p>
      {fields.currency!==currency && <p>Close comparison needs a series in {currency}.</p>}
    </div>
    <TextField value={fields.currency} id="benchmark-currency" label="Currency" name="currency" required
      onChange={e=>change("currency",e.target.value)}/>
    <TextField value={fields.provider_name} id="benchmark-provider" label="Provider" name="provider_name" required
      onChange={e=>change("provider_name",e.target.value)}/>
    <TextField value={fields.provider_symbol} id="benchmark-provider-symbol" label="Provider Symbol" name="provider_symbol"
      onChange={e=>change("provider_symbol",e.target.value)}/>
  </>;
}
