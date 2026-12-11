"use client";

import {useEffect, useMemo, useState} from "react";
import {Panel} from "@/components/page";
import {getPortfolioResearchInputs, getResearchPortfolios, savePortfolioHistoryRun, type PortfolioResearchInputs, type PortfolioHistoryRun} from "@/lib/api/portfolio-research";
import type {ResearchRun} from "@/lib/api/research-lab";
import {createRequestGate} from "@/lib/latest-request";
import {runPendingResearchAction} from "@/lib/pending-research-action";
import {useLatestResource} from "@/lib/use-latest-resource";
import {sourceLink} from "@/lib/source-link";
import {AdapterFailure} from "./adapter-failure";

const pct = (value: number | null | undefined) => typeof value === "number"
  ? value.toLocaleString(undefined,{style:"percent",maximumFractionDigits:3}) : "Unavailable";
const money = (value: string | number | null | undefined) => value == null ? "Unavailable" : Number(value).toLocaleString(undefined,{maximumFractionDigits:4});

export type PortfolioHistorySelection = {id?:string; start?:string; end?:string; knownAt?:string};

export function PortfolioHistoryPanel({initial, onSaved}: {initial?:PortfolioHistorySelection; onSaved:(run:ResearchRun)=>void}) {
  const portfolios = useLatestResource(getResearchPortfolios);
  const [selectedId, setSelectedId] = useState(initial?.id ?? "");
  const [preview, setPreview] = useState<PortfolioResearchInputs | null>(null);
  const [operation, setOperation] = useState<PortfolioHistoryRun["operation"]>("report");
  const [strategy,setStrategy] = useState("buy_and_hold");
  const [weightBasis,setWeightBasis] = useState<"opening_weights"|"equal_weight">("opening_weights");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const gate = useMemo(createRequestGate,[]);
  useEffect(() => () => gate.invalidate(),[gate]);
  function clear() {setPreview(null); setError(null);}
  async function inspect(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    const known = String(fields.get("known") ?? "");
    const current = gate.begin();
    clear(); setBusy(true);
    try {
      const end = String(fields.get("end"));
      const start = String(fields.get("start"));
      if (end <= start) throw new Error("The end date must follow the start date.");
      const cutoff = known ? new Date(known + "Z").toISOString() : new Date().toISOString();
      const result = await getPortfolioResearchInputs(Number(selectedId), start, end, cutoff);
      if (current()) {
        setPreview(result);
        const url = new URL(window.location.href);
        url.searchParams.set("portfolio_id",selectedId);
        url.searchParams.set("start",start); url.searchParams.set("end",end);
        url.searchParams.set("known_at",cutoff.slice(0,-1));
        window.history.replaceState(window.history.state,"",url);
      }
    } catch(e) {
      if (current()) setError(e instanceof Error ? e : new Error("Portfolio history could not be loaded."));
    } finally {if (current()) setBusy(false);}
  }
  async function save(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !preview?.input_sha256) return;
    const fields = new FormData(event.currentTarget);
    const settings:Omit<PortfolioHistoryRun,"request_key"> = {operation,start_date:preview.start_date,
      end_date:preview.end_date,known_at:preview.known_at,expected_dataset_sha256:preview.input_sha256};
    if (operation !== "report") {
      settings.weight_basis = weightBasis;
      if (weightBasis === "opening_weights") settings.allow_retrospective_opening = fields.get("retrospective") === "on";
      settings.decision_date = preview.start_date;
    }
    if (operation === "allocation" && preview.dataset) {
      const bounds:Record<string,{min_weight?:number; max_weight?:number}> = {};
      for (const {key} of preview.dataset.assets) {
        const min = fields.get("min-" + key), max = fields.get("max-" + key);
        if (min || max) {
          bounds[key] = {};
          if (min) bounds[key].min_weight = Number(min) / 100;
          if (max) bounds[key].max_weight = Number(max) / 100;
        }
      }
      if (Object.keys(bounds).length) settings.asset_bounds = bounds;
    }
    if (operation === "simulation") {
      settings.strategy = strategy as PortfolioHistoryRun["strategy"];
      if (strategy === "constant_weight") settings.rebalance = String(fields.get("rebalance")) as PortfolioHistoryRun["rebalance"];
      settings.transaction_cost_bps = Number(fields.get("cost"));
    }
    const current = gate.begin();
    setBusy(true); setError(null);
    try {
      const run = await runPendingResearchAction("portfolio-run", JSON.stringify([selectedId,settings]), key =>
        savePortfolioHistoryRun(preview.portfolio_id,{...settings,request_key:key}));
      if (current()) onSaved(run);
    } catch(e) {
      if (current()) setError(e instanceof Error ? e : new Error("The research run could not be saved."));
    } finally {if (current()) setBusy(false);}
  }
  return <Panel title="Research from portfolio history">
    <form onSubmit={inspect} onChange={clear}>
      <fieldset className="research-lab-fieldset" disabled={busy}>
        <legend>Choose a portfolio and period</legend>
        <div className="form-grid">
          <label>Portfolio history source<select value={selectedId} onChange={event => setSelectedId(event.target.value)} required>
            <option value="">Select a portfolio</option>{portfolios.data?.map(item => <option key={item.id} value={item.id}>{item.name} · {item.base_currency}</option>)}</select></label>
          <label>History start<input name="start" type="date" defaultValue={initial?.start} required /></label>
          <label>History end<input name="end" type="date" defaultValue={initial?.end} required /></label>
          <label>Evidence known by, UTC (optional)<input name="known" type="datetime-local" step="any" defaultValue={initial?.knownAt} /></label>
        </div>
        <button type="submit" disabled={!selectedId}>Inspect portfolio history</button>
      </fieldset>
    </form>
    {portfolios.status === "error" && <div role="alert">{portfolios.error} <button type="button" onClick={() => void portfolios.reload().catch(() => {})}>Retry portfolios</button></div>}
    {portfolios.status === "ready" && !portfolios.data?.length && <p>No owned portfolio is available.</p>}
    {busy && <p role="status">Checking portfolio research inputs…</p>}
    <AdapterFailure error={error}/>
    {preview && <section aria-label="Portfolio history preview">
      <h3>{preview.origin === "sample" ? "Sample portfolio" : "Owned portfolio"} · {preview.status}</h3>
      <p>{preview.start_date} through {preview.end_date} · {preview.base_currency} · Evidence cutoff {preview.known_at}</p>
      {!!preview.exclusions?.length && <ul>{preview.exclusions.map(reason => <li key={reason}>{reason}</li>)}</ul>}
      <IntervalTable preview={preview}/>
      <PortfolioSourceRows preview={preview}/>
      {!!preview.windows?.length && <details><summary>Eligible research windows</summary>
        <ul>{preview.windows.map(window => <li key={window.start_date + window.end_date}>{window.start_date} to {window.end_date} · {window.knowledge_basis.replaceAll("_"," ")} · {window.dataset.observations.length} aligned return intervals</li>)}</ul>
      </details>}
      <details><summary>Input fingerprint and notes</summary><code>{preview.input_sha256}</code>
        <ul>{preview.notes?.map(note => <li key={note}>{note}</li>)}</ul></details>
      <form onSubmit={save}>
        <fieldset className="research-lab-fieldset" disabled={busy}>
          <legend>Save a calculation from this preview</legend>
          <div className="form-grid">
            <label>Portfolio calculation<select value={operation} onChange={event => setOperation(event.target.value as PortfolioHistoryRun["operation"])}>
              <option value="report">Account performance report</option><option value="allocation">Hypothetical allocation</option><option value="simulation">Hypothetical simulation</option>
            </select></label>
            {operation !== "report" && <label>Allocation basis<select name="weights" value={weightBasis} onChange={event => setWeightBasis(event.target.value as typeof weightBasis)}>
              <option value="opening_weights">Portfolio opening weights</option><option value="equal_weight">Hypothetical equal weights</option></select></label>}
            {operation !== "report" && weightBasis === "opening_weights" && <label>
              <input type="checkbox" name="retrospective" /> Allow a retrospective reconstruction using opening weights recorded later</label>}
            {operation === "simulation" && <>
              <label>Simulation strategy<select value={strategy} onChange={event => setStrategy(event.target.value)}>
                <option value="buy_and_hold">Buy and hold</option><option value="constant_weight">Constant weights</option></select></label>
              {strategy === "constant_weight" && <label>Rebalance frequency<select name="rebalance">
                <option value="monthly">Monthly</option><option value="quarterly">Quarterly</option><option value="yearly">Yearly</option><option value="each_period">Each interval</option></select></label>}
              <label>Transaction cost in basis points<input name="cost" type="number" min={0} max={1000} step="any" defaultValue={0} required /></label>
            </>}
          </div>
          {operation === "allocation" && preview.dataset && <details>
            <summary>Set allocation limits</summary>
            <table><thead><tr><th>Asset</th><th>Minimum %</th><th>Maximum %</th></tr></thead>
              <tbody>{preview.dataset.assets.map(({key}) => <tr key={key}><th scope="row">{key}</th>
                <td><input type="number" step="any" min={0} max={100} name={"min-" + key} aria-label={"Minimum weight for " + key} placeholder="0" /></td>
                <td><input type="number" step="any" min={0} max={100} name={"max-" + key} aria-label={"Maximum weight for " + key} placeholder="100" /></td>
              </tr>)}</tbody></table>
          </details>}
          {operation !== "report" && <p>Hypothetical weight decision date · {preview.start_date}</p>}
          <button type="submit">Save portfolio research run</button>
        </fieldset>
      </form>
    </section>}
  </Panel>;
}

function PortfolioSourceRows({preview}:{preview:PortfolioResearchInputs}) {
  const [page,setPage] = useState(0);
  const prices = preview.price_sources ?? [];
  const fx = preview.fx_sources ?? [];
  const count = prices.length + fx.length;
  if (!count) return null;
  const first = Math.min(page,Math.ceil(count/20)-1)*20;
  return <details><summary>Price and FX originals ({count})</summary>
    <div className="table-wrap" role="region" aria-label="Portfolio price and FX source rows" tabIndex={0}>
      <table><thead><tr><th>Listing or currency pair</th><th>Value</th><th>Provider and original</th><th>Source time</th><th>Observed</th></tr></thead>
        <tbody>{Array.from({length:Math.min(20,count-first)},(_,i) => {
          const index = first+i;
          const row = index < prices.length ? prices[index] : fx[index-prices.length];
          const url = sourceLink(row.source_url);
          return <tr key={index}><th scope="row">{"ticker" in row ? row.ticker : row.base_currency+"/"+row.quote_currency} · {row.date}</th>
            <td>{"price" in row ? row.price+" "+row.currency+" · "+row.adjustment_state : row.rate}</td>
            <td>{url ? <a href={url} target="_blank" rel="noreferrer">{row.provider} #{row.id}</a> : row.provider+" #"+row.id}</td>
            <td>{row.source_timestamp}</td><td>{row.observed_at}</td></tr>;
        })}</tbody>
      </table>
    </div>
    {count>20 && <div className="button-row"><button type="button" disabled={!first} onClick={() => setPage(p => p-1)}>Previous sources</button>
      <span>{first+1} through {Math.min(first+20,count)} of {count}</span>
      <button type="button" disabled={first+20>=count} onClick={() => setPage(p => p+1)}>Next sources</button></div>}
  </details>;
}

function IntervalTable({preview}:{preview:PortfolioResearchInputs}) {
  const [page,setPage] = useState(0);
  const rows = preview.intervals ?? [];
  if (!rows.length) return <p>No eligible valuation intervals were available.</p>;
  const offset = Math.min(page,Math.ceil(rows.length/15)-1)*15;
  return <div className="table-wrap" role="region" aria-label="Portfolio valuation intervals" tabIndex={0}>
    <table><thead><tr><th>Interval</th><th>Opening and closing NAV</th><th>Cash and activity</th><th>Portfolio and benchmark returns</th><th>Membership and sources</th></tr></thead>
      <tbody>{rows.slice(offset,offset+15).map(row => <tr key={row.start_date + row.end_date}>
        <th scope="row">{row.start_date} to {row.end_date}</th>
        <td>{money(row.start_nav)} to {money(row.end_nav)} {preview.base_currency}</td>
        <td>Cash {money(row.opening_cash_base)} to {money(row.closing_cash_base)}<br/>Net external flow {money(row.net_external_flow)}<br/>
          Fees {money(row.fees_base)} · Dividends {money(row.dividends_base)} · Taxes {money(row.taxes_base)}</td>
        <td>Portfolio {pct(row.portfolio_return)}<br/>Benchmark {pct(row.benchmark_return)}</td>
        <td><details><summary>Opening holdings and evidence</summary>
          <p>{row.membership_basis.replaceAll("_"," ")} · {row.knowledge_basis.replaceAll("_"," ")}</p>
          <ul>{row.opening_assets.map(asset => <li key={asset.key}>{asset.ticker} · {asset.quantity} units · {pct(asset.weight)} opening weight</li>)}</ul>
          <p>Snapshots {row.source_snapshot_ids.join(", ") || "none"} · Price rows {row.source_market_price_ids.join(", ") || "none"} · FX rows {row.source_fx_observation_ids.join(", ") || "none"} · Activity during this interval {row.interval_transaction_ids.join(", ") || "none"}</p>
          <ul>{row.exclusions.map(reason => <li key={reason}>{reason}</li>)}</ul>
        </details></td>
      </tr>)}</tbody></table>
    {rows.length > 15 && <div className="button-row"><button disabled={!offset} type="button" onClick={() => setPage(n => n-1)}>Previous intervals</button>
      <span>{offset+1} through {Math.min(offset+15,rows.length)} of {rows.length}</span>
      <button type="button" disabled={offset+15>=rows.length} onClick={() => setPage(n => n+1)}>Next intervals</button></div>}
  </div>;
}
