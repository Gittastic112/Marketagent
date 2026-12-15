import Link from "next/link";
import {ReviewModelInputs} from "./input-review";
import type { FinancialImpact } from "@/lib/api/valuation-preview";

const amount = new Intl.NumberFormat("en-US", {maximumSignificantDigits: 15});
const estimate = new Intl.NumberFormat("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 5});

export function FinancialImpactPanel({impact, version}: {impact: FinancialImpact | null; version: number}) {
  if (!impact || impact.assumption_set_id !== version) return <p role="status">Financial impact unavailable for this version.</p>;
  return <section className="rounded-xl border bg-card p-4 text-sm space-y-2" aria-label="Financial impact">
    <h2 className="font-semibold">Financial impact · {impact.as_of}</h2>
    {impact.status === "preview" && impact.saved != null && impact.proposed != null && impact.per_share_change != null &&
      <div>
        <p className="text-lg font-semibold tabular-nums">{impact.currency} {estimate.format(impact.saved)} → {estimate.format(impact.proposed)}
          {" "}({impact.per_share_change > 0 ? "+" : ""}{estimate.format(impact.per_share_change)})</p>
        <p>Estimate per share · Saved version #{version} compared with promoted inputs. Other assumptions stay fixed. No changes saved.</p>
      </div>}
    {impact.inputs.map(row => <div key={row.field}>
      <strong className="capitalize">{row.field.replaceAll("_"," ")}</strong> · {impact.currency} {amount.format(row.saved)} → {amount.format(row.proposed)}
      <div>Period ending {row.end} · Published {row.published} · <Link className="underline" href={row.href}>{row.claim_type} · revision {row.revision_id}</Link></div>
    </div>)}
    {impact.notes.length > 0 && <details open={impact.status !== "preview"}>
      <summary className="cursor-pointer">{impact.status === "preview" ? "Model diagnostics" : "Review status"}</summary>
      <ul>{impact.notes.map((note,i) => <li key={i}>{note}</li>)}</ul>
    </details>}
    <ReviewModelInputs model={impact.model_id} version={version} key={impact.model_id+":"+version}/>
  </section>;
}
