"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { Panel } from "@/components/page";
import { getFilingPeriodHistory } from "@/lib/api/filing-periods";
import { financialMetricLabel } from "@/lib/financial-evidence";
import { sourceLink } from "@/lib/source-link";
import { useLatestResource } from "@/lib/use-latest-resource";

export function FilingPeriodHistory({ companyId }: { companyId: number }) {
  const [opened, setOpened] = useState(false);
  return <Panel title="Reviewed filing periods" collapsible onToggle={event => {
    if (event.currentTarget.open) setOpened(true);
  }}>{opened && <PeriodList key={companyId} companyId={companyId} />}</Panel>;
}

function PeriodList({ companyId }: { companyId: number }) {
  const [cutoff, setCutoff] = useState({ publicOn: "", recordedAsOf: "" });
  const [pages, setPages] = useState<number[]>([]);
  const beforeId = pages.at(-1);
  const history = useLatestResource(useCallback(() => getFilingPeriodHistory(companyId, cutoff.publicOn, cutoff.recordedAsOf, beforeId), [companyId, cutoff, beforeId]));
  return <>
    <form className="form-grid" onSubmit={event => {
      event.preventDefault();
      const form = new FormData(event.currentTarget);
      const recorded = String(form.get("recorded") ?? "");
      setCutoff({publicOn: String(form.get("public") ?? ""), recordedAsOf: recorded ? new Date(recorded).toISOString() : ""});
      setPages([]);
    }}>
      <label>Filing public by<input type="date" name="public" /></label>
      <label>Review recorded by (local time)<input type="datetime-local" name="recorded" /></label>
      <button type="submit">Apply history cutoffs</button>
    </form>
    {history.status === "loading" ? <p role="status">Loading reviewed filings…</p>
      : history.status === "error" ? <p role="alert">Filing history unavailable: {history.error}</p>
      : !history.data?.items.length ? <p>No reviewed filing periods match these dates.</p>
      : <div className="table-wrap" role="region" aria-label="Reviewed filing period revisions" tabIndex={0}>
        <table><thead><tr><th>Metric</th><th>Reporting period</th><th>Value and scope</th><th>Filing and review</th></tr></thead>
          <tbody>{history.data.items.map(row => {
            const original = sourceLink(row.source_url);
            return <tr key={row.id}>
              <th scope="row">{financialMetricLabel(row.metric_code)}</th>
              <td>{row.period_type} · FY {row.fiscal_year}{row.fiscal_quarter ? ` Q${row.fiscal_quarter}` : ""}<br/>
                {row.start ? `${row.start} to ${row.end}` : row.end}
                {row.duration_days != null && <> · {row.duration_days} days</>}</td>
              <td>{row.value.toLocaleString(undefined, {maximumFractionDigits:12})} {row.unit}<br/>
                {row.claim_type} · {row.accounting_basis} · {row.consolidation_scope}</td>
              <td>Revision {row.revision_number} · {row.form}<br/>Published {row.published_on} · Recorded {row.recorded_at}
                <br/><Link href={`/documents/${row.raw_document_id}/sections?candidate_id=${row.candidate_id}`}>Candidate #{row.candidate_id}</Link>
                {original && <> · <a href={original} target="_blank" rel="noreferrer">Original filing {row.accession}</a></>}
                <br/><Link href={`/documents/${row.filing_document_id}/sections`}>Stored filing</Link>
                {" · "}<Link href={`/documents/${row.companyfacts_document_id}/sections`}>Stored CompanyFacts</Link>
              </td>
            </tr>;
          })}</tbody></table>
      </div>}
    <div className="button-row">
      <button type="button" disabled={!pages.length} onClick={() => setPages(old => old.slice(0, -1))}>Newer filing revisions</button>
      <button type="button" disabled={!history.data?.next_before_id} onClick={() => {
        const next = history.data?.next_before_id;
        if (next) setPages(old => [...old, next]);
      }}>Older filing revisions</button>
    </div>
  </>;
}
