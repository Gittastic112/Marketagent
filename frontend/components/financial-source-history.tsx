"use client";

import { useCallback, useState } from "react";
import { getReviewedHistory, type HistoryCursor } from "@/lib/api/filing-periods";
import { useLatestResource } from "@/lib/use-latest-resource";
import Link from "next/link";
import type { FinancialExtractionCandidate, SourceFactRevision } from "@/lib/api/financials";
import { ErrorState } from "@/components/page";
import { financialEvidenceHref, financialMetricLabel } from "@/lib/financial-evidence";

export function FinancialSourceHistory({ companyId }: { companyId: number }) {
  const [opened, setOpened] = useState(false);
  return <section className="border-y border-border bg-card px-4 py-5 sm:px-6" aria-labelledby="reviewed-financial-history-title">
    <h2 id="reviewed-financial-history-title" className="text-base font-semibold text-foreground">Reviewed financial history</h2>
    <p className="mt-1 text-sm text-muted-foreground">
      Latest recorded revision for each metric and reporting date. Open the evidence to inspect its scope and review limits.
      A reviewed entry alone does not certify complete valuation inputs.
    </p>
    <button type="button" className="secondary-button mt-3" aria-expanded={opened} aria-controls="reviewed-facts"
      onClick={() => setOpened(!opened)}>{opened ? "Hide" : "Show"} reviewed history</button>
    <div id="reviewed-facts">{opened && <HistoryPages key={companyId} companyId={companyId} />}</div>
  </section>;
}

function HistoryPages({companyId}: {companyId: number}) {
  const [pages, setPages] = useState<HistoryCursor[]>([]);
  const cursor = pages.at(-1);
  const history = useLatestResource(useCallback(() => getReviewedHistory(companyId, cursor), [companyId, cursor]));
  const page = history.data;
  const next = page?.next_before_id && page.next_before_end
    ? {as_of: page.as_of, before_id: page.next_before_id, before_end: page.next_before_end} : null;
  return <div aria-busy={history.status === "loading"}>
    <div className="flex flex-wrap items-center gap-2 mt-3">
      <button type="button" className="secondary-button" disabled={pages.length < 2}
        onClick={() => setPages(pages.slice(0, -1))}>Previous records</button>
      <button type="button" className="secondary-button" disabled={!next}
        onClick={() => {if (next) setPages(pages.length ? [...pages, next] : [{as_of: next.as_of}, next]);}}>Next records</button>
      <button type="button" className="secondary-button" disabled={history.status === "loading"}
        onClick={() => {if (pages.length) setPages([]); else void history.reload().catch(() => {});}}>Restart history</button>
    </div>
    {history.status === "loading" ? <p role="status">Loading reviewed history…</p>
      : !page ? <ErrorState message="Reviewed financial history could not be loaded. Restart history to retry." />
      : <>
        <p className="text-sm" role="status">Page {pages.length || 1} · {page.items.length} of {page.total} reviewed records · Recorded through {new Date(page.as_of).toLocaleString()}</p>
        <HistoryRows key={cursor?.before_id ?? "first"} facts={page.items} candidates={page.candidates} />
      </>}
  </div>;
}

function HistoryRows({facts, candidates}: {facts: SourceFactRevision[]; candidates: FinancialExtractionCandidate[]}) {
  const evidence = new Map(candidates.map(candidate => [candidate.id, candidate]));
  const groups = new Map<string, SourceFactRevision[]>();
  for (const fact of facts ?? []) {
    const key = `${fact.effective_at} · ${fact.period_type}`;
    groups.set(key, [...(groups.get(key) ?? []), fact]);
  }
  return (
    <>{        facts.length === 0 ? <p className="mt-3 text-sm text-muted-foreground">No reviewed source history is available yet.</p> :
        [...groups.entries()].sort(([a], [b]) => b.localeCompare(a)).map(([period, rows]) => (
          <details className="mt-4 border-t border-border pt-3" key={period}>
            <summary className="cursor-pointer font-medium">{period}: {rows.length} reviewed entries on this page</summary>
            <div className="mt-3 overflow-x-auto" role="region" aria-label={`Reviewed financial history ${period}`} tabIndex={0}>
              <table className="min-w-full divide-y divide-border text-sm">
                <thead><tr>
                  <th scope="col" className="py-2 pr-4 text-left">Metric and scope</th>
                  <th scope="col" className="px-3 py-2 text-right">Value</th>
                  <th scope="col" className="px-3 py-2 text-left">Unit</th>
                  <th scope="col" className="px-3 py-2 text-left">Claim type</th>
                  <th scope="col" className="px-3 py-2 text-left">Revision</th>
                  <th scope="col" className="px-3 py-2 text-left">Evidence</th>
                </tr></thead>
                <tbody className="divide-y divide-border">
                  {[...rows].sort((a, b) => a.fact_key.localeCompare(b.fact_key)).map((fact) => {
                    const candidate = evidence.get(fact.financial_candidate_id);
                    const href = candidate?.raw_document_id === fact.raw_document_id && candidate.company_id === fact.company_id
                      ? financialEvidenceHref(candidate) : `/documents/${fact.raw_document_id}/sections?candidate_id=${fact.financial_candidate_id}`;
                    return (
                    <tr key={fact.id}>
                      <th scope="row" className="py-3 pr-4 text-left font-medium" style={{ minWidth: "15rem", maxWidth: "24rem", overflowWrap: "anywhere" }}>{financialMetricLabel(fact.fact_key)}</th>
                      <td className="whitespace-nowrap px-3 py-3 text-right tabular-nums">{Number.isFinite(fact.value) ? fact.value.toLocaleString(undefined, { maximumFractionDigits: 12 }) : "Not available"}</td>
                      <td className="whitespace-nowrap px-3 py-3">{fact.unit || "Unit missing"}</td>
                      <td className="px-3 py-3">{fact.claim_type}</td>
                      <td className="px-3 py-3">Revision {fact.revision_number}<br />Recorded {new Date(fact.observed_at).toLocaleString("en-US")}<br /><span className="text-muted-foreground">Recorded time is separate from the reporting date.</span></td>
                      <td className="whitespace-nowrap px-3 py-3"><Link prefetch={false} href={href} className="text-[var(--accent)] hover:underline">Open evidence</Link></td>
                    </tr>
                  ); })}
                </tbody>
              </table>
            </div>
          </details>
        ))}
    </>
  );
}
