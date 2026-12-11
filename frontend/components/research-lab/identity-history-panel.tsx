"use client";

import { useState } from "react";
import { Panel } from "@/components/page";
import { getIdentityHistory, type IdentityHistory } from "@/lib/api/adapter-actions";

const resolutionLabels = {
  resolved: "One matching security",
  ambiguous: "Multiple matches",
  delisted: "Delisted security",
  unresolved: "No reviewed match",
};

function Listings({ rows }: { rows: IdentityHistory["candidates"] }) {
  return <ul>{rows.map(row => <li key={`${row.fact_id}:${row.observed_on}`}>
    <strong>{row.ticker} · {row.mic ?? "Venue unverified"} · {row.issuer_name}</strong>
    <p>{row.share_class} · {row.status}. Effective from {row.valid_from}
      {row.valid_until && <> until {row.valid_until} (exclusive)</>}. Public evidence dated {row.observed_on}.</p>
    <p>Issuer {row.issuer_id} · Security {row.security_id} · Listing {row.listing_id}</p>
    <p>{row.basis} <a href={row.source_url} target="_blank" rel="noreferrer">{row.source_title}</a></p>
  </li>)}</ul>;
}

export function IdentityHistoryPanel() {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<IdentityHistory | null>(null);
  const [error, setError] = useState("");
  async function lookup(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = new FormData(event.currentTarget);
    const field = (name: string) => String(form.get(name) ?? "").trim();
    setBusy(true); setResult(null); setError("");
    try {
      setResult(await getIdentityHistory(field("identifier"), field("kind") as IdentityHistory["identifier_type"], field("effective"), field("known"), field("mic")));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Identity history is unavailable.");
    } finally { setBusy(false); }
  }
  return <Panel title="Historical security identity" collapsible>
    <p>Find the listing on a trading date using only evidence public by the selected knowledge date.</p>
    <form onSubmit={lookup} onChange={() => { setResult(null); setError(""); }}>
      <fieldset disabled={busy} className="research-lab-fieldset"><legend>Lookup dates and identifier</legend>
        <div className="form-grid">
          <label>Identifier type<select name="kind"><option value="ticker">Ticker</option><option value="issuer_id">Issuer ID</option><option value="security_id">Security ID</option><option value="listing_id">Listing ID</option></select></label>
          <label>Security identifier<input name="identifier" maxLength={100} required /></label>
          <label>Trading date<input name="effective" type="date" required /></label>
          <label>Evidence public by<input name="known" type="date" required /></label>
          <label>Market identifier code (optional)<input name="mic" maxLength={4} pattern="[A-Za-z0-9]{4}" /></label>
        </div>
        <button type="submit">Look up security history</button>
      </fieldset>
    </form>
    {busy && <p role="status">Looking up reviewed sources…</p>}
    {error && <p role="alert">{error}</p>}
    {result && <section aria-label="Historical security result">
      <h3>{resolutionLabels[result.resolution]}</h3>
      {result.date_basis === "prospective" && <p>The trading date follows the knowledge date. Matches show changes publicly announced for that day.</p>}
      <p>{result.coverage_note} Catalog {result.version}, reviewed {result.reviewed_on}.</p>
      <Listings rows={result.candidates} />
      {!!result.inactive_candidates.length && <><h4>Earlier delisted matches</h4><Listings rows={result.inactive_candidates} /></>}
      {!!result.previous_versions.length && <details><summary>Earlier versions of matching records</summary><Listings rows={result.previous_versions} /></details>}
    </section>}
  </Panel>;
}
