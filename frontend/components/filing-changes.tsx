import type { SourceChecks } from "@/lib/api/financial-review";

const value = new Intl.NumberFormat("en-US", {maximumSignificantDigits: 15});
export function FilingChanges({report}: {report: SourceChecks | null}) {
  const filings = report?.filings;
  if (!filings) return <p className="mt-2 text-sm text-muted-foreground">Filing comparison unavailable. Two comparable retained SEC annual filings are required.</p>;
  return <details className="mt-3 rounded-lg border p-3 text-sm">
    <summary className="cursor-pointer font-medium">Filing changes · {filings.changes.length} differences · {filings.unchanged} unchanged · {filings.held.length} need context</summary>
    <p className="my-2 text-muted-foreground">Calculation from retained SEC annual observations as of {report.checked_at.slice(0,10)}. Source values can still need review.</p>
    <div className="flex flex-wrap gap-4">
      {[filings.previous, filings.latest].map(source =>
        <a className="underline" key={source.accession} href={source.url} target="_blank" rel="noopener noreferrer">
          {source.form} filed {source.filed} · {source.accession}
        </a>)}
    </div>
    <ul className="divide-y">
      {filings.changes.map(row => <li className="grid gap-1 py-3 md:grid-cols-2" key={row.metric+row.basis+row.latest_end}>
        <div><strong>{row.basis === "revision" ? "Same-period revision" : "Annual change"}</strong> · {row.metric.replaceAll("_"," ")}
          <div className="break-all text-muted-foreground">{row.concept}</div></div>
        <div className="tabular-nums">
          {row.previous_end} · {value.format(row.previous)} → {row.latest_end} · {value.format(row.latest)}
          <div className="font-medium">{row.delta > 0 ? "+" : ""}{value.format(row.delta)} {row.unit}</div>
        </div>
      </li>)}
    </ul>
    {filings.held.length > 0 && <p>Missing, conflicting or incomparable observations for {filings.held.map(k => k.replaceAll("_"," ")).join(", ")}.</p>}
  </details>;
}
