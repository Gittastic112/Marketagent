import Link from "next/link";
import { SelectField, TextField } from "@/components/form-fields";
import { ErrorState } from "@/components/page";
import type { FinancialReviewField, FinancialReviewPlan, FinancialReviewSource } from "@/lib/api/financials";
import { financialMetricLabel } from "@/lib/financial-evidence";

const STATUS: Record<FinancialReviewField["status"], string> = {
  missing: "Find disclosure", ambiguous: "Resolve scope", unit_review: "Resolve units",
  source_review: "Trace recorded value", recorded_with_source: "Source linked",
  promotion_review: "Review promotion", candidate_review: "Review candidates",
};

const disclosureTerms: Record<string, string> = {
  debt: "borrowings", change_in_nwc: "working capital", employee_options_value: "stock-based compensation",
  minority_interests: "noncontrolling interests", preferred_stock: "preferred stock", depreciation: "amortization",
};

function filingSearch(companyId: number, term: string) {
  return "/search?" + new URLSearchParams({q: term, type: "document", company_id: String(companyId)});
}

function EvidenceLink({source}: {source: FinancialReviewSource}) {
  return <Link prefetch={false} href={source.href}>
    {source.metric ? financialMetricLabel(source.metric) : "Source"}{source.value != null ? ` · ${source.value.toLocaleString("en-US", {maximumSignificantDigits: 15})} ${source.unit ?? ""}` : ""}
    {" · "}Document {source.document_id}, candidate {source.candidate_id}
  </Link>;
}

export function FinancialReviewPlanPanel({report, error, track, year, filters, showAll, toggleHref}: {
  filters?: string; showAll?: boolean; toggleHref?: string;
  report: FinancialReviewPlan | null; error?: string; track: string; year: string;
}) {
  const params = new URLSearchParams(filters);
  const changes = (report?.periods ?? []).flatMap(period => period.fields.flatMap(field => {
    if (!field.recorded_source || !["candidate_review", "promotion_review"].includes(field.status)) return [];
    const next = field.source_links.find(source => source.candidate_id !== field.recorded_source?.candidate_id);
    return next ? [{ year: period.year, field, next }] : [];
  }));
  return <section className="panel" aria-labelledby="financial-review-plan-title">
    <div className="panel-header"><h2 id="financial-review-plan-title">Financial review plan</h2></div>
    <div className="panel-content">
      <p>Choose the analysis and fiscal years you want to review.</p>
      <form className="form-grid" method="get">
        {["return_to", "valuation_date", "knowledge", "metrics", "checklists"].map(key => params.has(key) &&
          <input key={key} type="hidden" name={key} value={params.get(key) ?? ""} />)}
        <SelectField id="financial-review-track" name="review_track" label="Review track" defaultValue={track}>
          <option value="operating">Operating company</option>
          <option value="bank_equity">Bank / financial-services equity</option>
          <option value="equity_cash_flow">Equity cash flow and dividends</option>
        </SelectField>
        <TextField id="financial-review-year" name="review_year" label="Latest annual year" type="number" min="1900" max="2100"
          placeholder="Latest stored year" defaultValue={year} />
        <div className="button-row"><button type="submit">Update review plan</button></div>
      </form>
      {!report ? <ErrorState message={error || "Financial review plan could not be loaded. Retry using Update review plan."} /> : <>
        <p className="muted">{report.basis} Sources stored: {report.source_document_count}. Generated {report.generated_at.slice(0, 10)}.</p>
        <div className="button-row">{report.actions.map(action => <Link key={action.href} className="secondary-button" href={action.href} title={action.reason}>{action.label}</Link>)}</div>
        <p><Link className="inline-block min-h-[24px]" href={filingSearch(report.company_id, "outlook")}>Find management outlook in this company’s documents</Link></p>
        {changes.length > 0 && <section aria-label="New evidence for recorded inputs">
          <h3>New evidence for recorded inputs</h3>
          <ul>{changes.map(({year, field, next}) => <li key={year + field.metric}>
            FY{year} · {field.label} · <Link href={next.href}>Open new candidate {next.candidate_id}</Link>
            {field.recorded_source && <> · <Link href={field.recorded_source.href}>Open recorded basis</Link></>}
          </li>)}</ul>
        </section>}
        {!report.periods.length ? <p>Add an annual source or choose a target year to start. No financial periods or values have been created.</p> : null}
        {report.truncated ? <p>The evidence exceeds this report’s bounded window. Review the full source records before drawing a completeness conclusion.</p> : null}
        {toggleHref && report.periods.length > 1 &&
          <Link prefetch={false} className="secondary-button" href={toggleHref}>
            {showAll ? "Show latest checklist only" : `Show all ${report.periods.length} annual checklists`}
          </Link>}
        {report.periods.slice(0, showAll || !toggleHref ? undefined : 1).map((period, index) => <details key={period.year} open={index === 0}>
          <summary>FY{period.year}: {period.source_linked_count} of {period.checklist_count} checklist items linked to reviewed sources</summary>
          <p className="muted">Currency: {period.currency || "Not recorded"} · Reporting date: {period.report_date || "Not recorded"}. Linked sources still require scope review.</p>
          {period.notes.length ? <ul>{period.notes.map(note => <li key={note}>{note}</li>)}</ul> : null}
          <div className="table-wrap" role="region" tabIndex={0} aria-label={"Financial review checklist for " + period.year}>
            <table className="[&_a]:inline-block [&_a]:min-h-[24px]"><thead><tr><th scope="col">Input</th><th scope="col">Next step</th><th scope="col">Evidence and action</th></tr></thead>
              <tbody>{period.fields.map(field => <tr key={field.metric}>
                <th scope="row">{field.label}</th><td>{STATUS[field.status]}</td><td><p>{field.action}</p>
                  {field.status !== "recorded_with_source" && disclosureTerms[field.metric] &&
                    <Link href={filingSearch(report.company_id, disclosureTerms[field.metric])}>Search this company’s documents for “{disclosureTerms[field.metric]}”</Link>}
                  {field.recorded_source && <p>Recorded basis · <EvidenceLink source={field.recorded_source} /></p>}
                  {field.source_links.filter(source => source.candidate_id !== field.recorded_source?.candidate_id).map(source =>
                    <p key={source.candidate_id}><EvidenceLink source={source} /> {source.review_status?.replaceAll("_", " ")}</p>)}
                  {field.candidate_count > field.source_links.length ? <p className="muted">{field.candidate_count} candidate occurrences; first {field.source_links.length} source links shown.</p> : null}
                  {!!field.component_sources?.length && <details>
                    <summary>Supporting disclosures ({field.component_count})</summary>
                    <p>These items can help reconcile {field.label.toLowerCase()}. Each retains its own definition and review status.</p>
                    <ul>{field.component_sources.map(source => <li key={source.candidate_id}>
                      <EvidenceLink source={source} /> {source.review_status?.replaceAll("_", " ")}
                    </li>)}</ul>
                    {Number(field.component_count) > field.component_sources.length && <p>Showing the latest {field.component_sources.length} stored candidates.</p>}
                  </details>}
                </td>
              </tr>)}</tbody></table>
          </div>
        </details>)}
        <details><summary>Scope and evidence limits</summary><ul>{report.limitations.map(item => <li key={item}>{item}</li>)}</ul></details>
      </>}
    </div>
  </section>;
}
