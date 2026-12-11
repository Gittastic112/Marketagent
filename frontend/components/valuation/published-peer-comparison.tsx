"use client";

import { useCallback } from "react";
import { getPublishedPeerComparison, type PublishedPeerRow } from "@/lib/api/published-peers";
import { useLatestResource } from "@/lib/use-latest-resource";

function Evidence({ row }: { row: PublishedPeerRow }) {
  const uniqueQuotes = [...new Map(row.closes.map(quote => [quote.url, quote])).values()];
  return <details>
    <summary>{row.symbol} sources</summary>
    {row.earnings.map(fact => <p key={fact.url + fact.period_end + fact.value}>
      <a href={fact.url} target="_blank" rel="noreferrer">Annual filing</a> · {fact.currency} {fact.value} per diluted share,
      {" "}{fact.period_start} to {fact.period_end}. Filed {fact.published_on}. {fact.locator}
    </p>)}
    {uniqueQuotes.map(quote => <p key={quote.url}><a href={quote.url} target="_blank" rel="noreferrer">Regular close</a>
      {" "}· {quote.value} USD at {quote.source_time}.</p>)}
  </details>;
}

export function PublishedPeerComparison({ modelId, assumptionSetId }: { modelId: number; assumptionSetId: number }) {
  const load = useCallback(() => getPublishedPeerComparison(modelId, assumptionSetId), [modelId, assumptionSetId]);
  const resource = useLatestResource(load);
  const data = resource.data?.data;
  if (resource.status === "loading") return <p role="status">Loading published peer comparison…</p>;
  if (resource.status === "error" || !data) return <div role="alert">
    <p>The published peer comparison could not be loaded.</p>
    <button type="button" onClick={() => void resource.reload().catch(() => {})}>Retry comparison</button>
  </div>;
  const rows = data.target ? [data.target, ...data.peers] : [];
  return <section aria-label="Published peer comparison">
    <h3>Published P/E comparison</h3>
    {data.valuation_date && <p>Valuation date {data.valuation_date}. Annual GAAP diluted earnings
      {data.period_end && <> for the year ended {data.period_end}</>}. Prices use the regular-session close.</p>}
    {data.reasons.map(reason => <p key={reason}>{reason}</p>)}
    {data.median_pe !== null && <p><strong>Peer median {data.median_pe.toFixed(2)}×</strong> across {data.eligible_count} eligible peers.</p>}
    {rows.length > 0 && <table>
      <thead><tr><th scope="col">Listing</th><th scope="col">P/E</th><th scope="col">Eligibility and evidence</th></tr></thead>
      <tbody>{rows.map(row => <tr key={row.symbol}>
        <th scope="row">{row.symbol}{row.symbol === data.target?.symbol && " (target)"}</th>
        <td>{row.multiple !== null ? row.multiple.toFixed(2) + "×" : "Held"}</td>
        <td>{row.reasons.map(reason => <p key={reason}>{reason}</p>)}
          {(row.closes.length > 0 || row.earnings.length > 0) && <Evidence row={row} />}</td>
      </tr>)}</tbody>
    </table>}
    {rows.length > 0 && <p>{data.selection} The median weights each eligible peer equally.</p>}
    <p>Source review {data.reviewed_at.slice(0, 10)} UTC.</p>
  </section>;
}
