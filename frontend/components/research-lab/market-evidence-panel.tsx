"use client";

import { useEffect, useMemo, useState } from "react";
import { Panel } from "@/components/page";
import { getMarketEvidence, type MarketEvidence } from "@/lib/api/market-evidence";
import { createRequestGate } from "@/lib/latest-request";
import { sourceLink } from "@/lib/source-link";
import { AdapterFailure } from "./adapter-failure";

export function MarketEvidencePanel() {
  const gate = useMemo(createRequestGate, []);
  const [result, setResult] = useState<MarketEvidence | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => () => gate.invalidate(), [gate]);

  async function lookup(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    const text = (field:string) => String(data.get(field) ?? "").trim();
    const current = gate.begin();
    setBusy(true); setError(null); setResult(null);
    try {
      const response = await getMarketEvidence(text("mic"), text("ticker").toUpperCase(), text("start"), text("end"), text("known"));
      if (current()) setResult(response);
    } catch (e) {
      if (current()) setError(e instanceof Error ? e : new Error("Market evidence could not be loaded."));
    } finally {
      if (current()) setBusy(false);
    }
  }
  return <Panel title="Issuer actions and market interruptions" collapsible>
    <form onSubmit={lookup} onChange={() => {setResult(null); setError(null);}}>
      <fieldset className="research-lab-fieldset" disabled={busy}>
        <legend>Find dated market evidence</legend>
        <div className="form-grid">
          <label>Listing ticker<input name="ticker" maxLength={32} placeholder="NVDA" required /></label>
          <label>Listing MIC<input name="mic" maxLength={4} minLength={4} pattern="[A-Z0-9]{4}" placeholder="XNAS" required /></label>
          <label>Events from<input type="date" name="start" required /></label>
          <label>Events through<input type="date" name="end" required /></label>
          <label>Sources public by<input type="date" name="known" required /></label>
        </div>
        <button type="submit">Find market evidence</button>
      </fieldset>
    </form>
    {busy && <p role="status">Looking up issuer and venue records…</p>}
    <AdapterFailure error={error} />
    {result && <MarketEvidenceDetails evidence={result} />}
  </Panel>;
}

function MarketEvidenceDetails({evidence}: {evidence:MarketEvidence}) {
  function sources(records: MarketEvidence["actions"][number]["sources"]) {
    return <ul>{records.map(record => {
      const url = sourceLink(record.url);
      return <li key={record.url}>{url ? <a href={url} target="_blank" rel="noreferrer">{record.title}</a> : record.title}
        {" · "}Public {record.public_on}</li>;
    })}</ul>;
  }
  return <section aria-label="Dated market evidence">
    <h3>{evidence.ticker} · {evidence.mic}</h3>
    <p>{evidence.start_date} through {evidence.end_date} · Sources public by {evidence.known_on}</p>
    {evidence.coverage === "no_reviewed_events" && <p>No reviewed event matches this listing and date range.</p>}
    {evidence.actions.map(action => <article key={action.listing_id + action.action_type + action.record_date}>
      <h4>{action.action_type === "split" ? `${action.new_shares} for ${action.old_shares} share split` : `${action.currency} ${action.cash_amount} dividend per share`}</h4>
      <p>{action.per_share_basis} · {(action.status ?? "announced").replaceAll("_"," ")}</p>
      <dl>
        <dt>Listed security</dt><dd>{action.security_id} · {action.listing_id}</dd>
        <dt>Announced</dt><dd>{action.announcement_date}</dd>
        <dt>Record date</dt><dd>{action.record_date}</dd>
        <dt>Ex-date</dt><dd>{action.ex_date ?? "Not disclosed in the reviewed sources"}</dd>
        {action.effective_date && <><dt>Effective date</dt><dd>{action.effective_date}</dd></>}
        {action.distribution_date && <><dt>Distribution date</dt><dd>{action.distribution_date}</dd></>}
        {action.split_trading_date && <><dt>Split-adjusted trading date</dt><dd>{action.split_trading_date}</dd></>}
        {action.payment_date && <><dt>Payment date</dt><dd>{action.payment_date}</dd></>}
        {action.prior_price_multiplier != null && <><dt>Price multiplier for pre-split shares</dt><dd>{action.prior_price_multiplier}</dd></>}
      </dl>
      {sources(action.sources)}
    </article>)}
    {evidence.interruptions.map(event => <article key={event.mic + event.session_date}>
      <h4>Trading interruption · {event.session_date}</h4>
      <p>{event.affected_scope}</p>
      <dl><dt>Quote feed loss</dt><dd>{event.quote_feed_loss_at}</dd>
        <dt>All affected symbols halted by</dt><dd>{event.all_symbols_halted_by}</dd>
        <dt>General resumption</dt><dd>{event.general_resumption_at}</dd></dl>
      <p>{event.exception_note}</p>{sources(event.sources)}
    </article>)}
    {!!evidence.notes.length && <ul>{evidence.notes.map(note => <li key={note}>{note}</li>)}</ul>}
  </section>;
}
