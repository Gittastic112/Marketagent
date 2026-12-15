"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { Panel } from "@/components/page";
import { previewActivity, type ActivityPreview, type MarketActivity } from "@/lib/api/market-activity";

const fields = [
  ["puts", "Put contracts"], ["calls", "Call contracts"],
  ["bid", "Bid price"], ["ask", "Ask price"],
  ["shares", "Share volume"], ["prior_shares", "Prior share volume"],
  ["advances", "Advancing issues"], ["declines", "Declining issues"], ["unchanged", "Unchanged issues"],
] as const;

function number(value: number | null, unit = "") {
  return value === null ? "Not available yet" : value.toLocaleString("en-US", {maximumSignificantDigits: 6}) + unit;
}

export function MarketActivityPanel({report, cutoff}: {report: MarketActivity | null; cutoff: string}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ActivityPreview | null>(null);
  const [error, setError] = useState(false);
  function clear() { setError(false); setResult(null); }
  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const payload: Record<string, string | number> = {};
    for (const [key, value] of new FormData(event.currentTarget)) {
      if (typeof value === "string" && value.trim()) {
        payload[key] = key === "source" || key === "as_of" ? value : Number(value);
      }
    }
    setBusy(true);
    clear();
    try { setResult(await previewActivity(payload)); }
    catch { setError(true); }
    finally { setBusy(false); }
  }
  return <Panel title="Tracked companies">
    <p className="muted">Calculation through {cutoff} UTC · Last two stored dates in a 15-day window · Current tracked list</p>
    <div className="triage-evidence-grid" style={{marginBlock: "1rem"}}>
    {!report ? <p role="alert">Market activity unavailable.</p> : !report.groups.length ?
      <p>No eligible companies with an exchange and currency.</p> :
      report.groups.map(group => <article key={group.market + group.currency} className="brief-item">
        <h3>{group.market} · {group.currency} · {group.covered} of {group.eligible} matched</h3>
        <p>{group.dates.join(" to ") || "No eligible closes"}{group.stale && " · Stale"}</p>
        <p>{group.covered ? `${group.advances} up · ${group.declines} down · ${group.unchanged} unchanged`
          : "Breadth unavailable. Two matching provider closes are required."}</p>
        <p>Shares traded · {number(group.share_volume)} ({group.volume_covered} of {group.eligible})</p>
        <p>Turnover proxy · {number(group.turnover_proxy, " " + group.currency)}</p>
        {!!group.evidence.length && <details><summary>Inspect closes and volume</summary>
          <ul>{group.evidence.map(row => <li key={row.company_id}>
            <Link href={`/companies/${row.company_id}`}>{row.ticker}</Link> · {row.provider} · {row.prices.join(" → ")}
            {" "}({row.price_ids.map(id => "#" + id).join(", ")}) · observed {row.observed_at}.
            {" "}Volume {number(row.volume)} {row.volume_timestamp}
          </li>)}</ul></details>}
      </article>)}
    </div>
    <p className="muted">Splits can affect unadjusted closes. Turnover uses close × dated volume.
      These figures stay separate from the market score.</p>
    <details style={{marginTop:"1rem"}}>
      <summary>Calculate from a dated report</summary>
      <p>Use the same instrument or universe and comparable periods. Complete any group of fields.
        Share volume uses the prior period as a baseline. Spread uses the bid and ask midpoint.
        Net breadth includes unchanged securities in the total. This preview is not saved.</p>
      <form onSubmit={calculate} onChange={clear}>
        <fieldset className="form-grid" style={{minWidth: 0}} disabled={busy}>
          <legend>Report inputs</legend>
          <label>Report source<input name="source" required minLength={2} maxLength={200} /></label>
          <label>Report date<input name="as_of" type="date" required defaultValue={cutoff} max={cutoff}/></label>
          {fields.map(([key,label]) => <label key={key}>{label}
            <input type="number" name={key} min={key === "calls" || key === "prior_shares" ? 1 : 0}
              step={key === "bid" || key === "ask" ? "any" : "1"}/></label>)}
          <button type="submit" className="secondary-button">{busy ? "Calculating..." : "Calculate indicators"}</button>
        </fieldset>
      </form>
      {error && <p role="alert">Preview unavailable. Check the date, report source and complete each group you started.</p>}
      {result && <div role="status" style={{overflowWrap:"anywhere"}}>
        <p>Calculation using your inputs from {result.source} · {result.as_of}</p>
        <p>Puts per call · {number(result.put_call_ratio)}</p>
        <p>Bid-ask spread · {number(result.spread_bps, " bps")}</p>
        <p>Relative volume · {number(result.relative_volume, "×")}</p>
        <p>Net breadth · {number(result.net_breadth_pct, "%")}</p>
      </div>}
    </details>
  </Panel>;
}
