"use client";

import { useRef, useState, type FormEvent } from "react";
import { compareFinancialScenario, type FinancialScenarioComparison } from "@/lib/api/dated-inputs";

export const financialScenarioFields = [
  ["debt", "Total debt"], ["cash", "Cash"], ["change_in_nwc", "Change in operating working capital"],
  ["employee_options_value", "Employee award claim"], ["minority_interests", "Noncontrolling interests"],
  ["preferred_stock", "Preferred stock"], ["depreciation", "Depreciation and amortization"],
  ["capex", "Capital expenditures"], ["diluted_shares", "Diluted shares"], ["starting_revenue", "Revenue"],
  ["net_income", "Net income"], ["cross_holdings", "Cross holdings"], ["operating_leases", "Operating leases"],
];

export function FinancialScenarioPanel({companyId, day, currency}: {companyId: number; day: string; currency: string | null}) {
  const [field, setField] = useState("debt");
  const [result, setResult] = useState<FinancialScenarioComparison | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const unit = field === "diluted_shares" ? "shares" : currency;

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (pending.current) return;
    const form = new FormData(e.currentTarget);
    const read = (name: string) => String(form.get(name) ?? "").trim();
    const entered = read("amount");
    const amount = Number(entered);
    if (!unit || !entered || !Number.isFinite(amount)) {
      setError("Enter a finite amount in the stated unit."); return;
    }
    setResult(null); setError(""); setBusy(true); pending.current = true;
    try {
      setResult(await compareFinancialScenario(companyId, day, read("scenario_as_of"), [{
        target_field: field, period_end: read("period_end"), value: amount, unit,
        evidence_date: read("evidence_date"), basis: read("basis"), provenance: read("provenance"),
      }]));
    } catch (err) { setError(err instanceof Error ? err.message : "Comparison unavailable. Retry the same inputs."); }
    finally { pending.current = false; setBusy(false); }
  }

  return <details className="panel panel-content" id="financial-scenario">
    <summary>Compare a financial assumption with historical evidence</summary>
    <p>The historical column uses evidence available by {day}. Enter a conditional amount and the evidence or judgment behind it. This comparison leaves the company record and valuation draft untouched.</p>
    <form onSubmit={submit} onChange={() => {setResult(null); setError("");}}>
      <fieldset className="form-grid" disabled={busy}>
        <label>Financial input<select value={field} onChange={e => setField(e.target.value)}>{financialScenarioFields.map(([key, label]) =>
          <option key={key} value={key}>{label}</option>)}</select></label>
        <label>Period end for the amount<input type="date" name="period_end" required /></label>
        <label>Scenario knowledge date<input type="date" name="scenario_as_of" defaultValue={day} min={day} required /></label>
        <label>Conditional amount in full {unit || "currency units"}<input type="number" step="any" name="amount" required /></label>
        {!unit && <p>Record the company’s currency before comparing a monetary amount.</p>}
        <label>Date of scenario evidence or judgment<input type="date" name="evidence_date" required /></label>
        <label>Source and locator<input name="provenance" required placeholder="Filing, page or dated analyst note" /></label>
        <label>Assumption and calculation<textarea name="basis" required placeholder="Explain which movement or amount you assume and why." /></label>
        <button type="submit" className="secondary-button" disabled={!unit}>{busy ? "Comparing…" : "Compare input"}</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
    {result && <div role="status"><FinancialScenarioResults result={result} /></div>}
  </details>;
}

export function FinancialScenarioResults({result}: {result: FinancialScenarioComparison}) {
  return <div>{result.rows.map(row => <div key={row.target_field + row.period_end}>
      <p><strong>{financialScenarioFields.find(([key]) => key === row.target_field)?.[1]} · period ending {row.period_end}</strong></p>
      <dl>
        <dt>Historical evidence as of {result.valuation_date}</dt>
        <dd>{row.historical.status === "available" && row.historical.value != null
          ? `${row.historical.value.toLocaleString("en-US", {maximumSignificantDigits: 15})} ${row.historical.unit} · ${row.historical.claim_type}` : "Withheld"}
          {row.historical.reason && <p>{row.historical.reason}</p>}
          {row.historical.basis && <p>{row.historical.basis}</p>}
          {row.historical.publication_date && <p>Published {row.historical.publication_date}</p>}
          {row.historical.source_href && <a href={row.historical.source_href}>Inspect reviewed revision</a>}</dd>
        <dt>Assumption-based scenario as of {result.scenario_as_of}</dt>
        <dd>{row.scenario.status === "conditional" && row.scenario.value != null
          ? `${row.scenario.value.toLocaleString("en-US", {maximumSignificantDigits: 15})} ${row.scenario.unit} · ${row.scenario.claim_type}` : "Withheld"}
          {row.scenario.uses_later_evidence && <p>Uses evidence dated after the historical cutoff.</p>}
          <p>{row.scenario.evidence_date} · {row.scenario.provenance}</p><p>{row.scenario.basis}</p>
          {row.scenario.reason && <p>{row.scenario.reason}</p>}</dd>
      </dl>
      {row.historical.value != null && row.scenario.value != null && row.historical.unit === row.scenario.unit &&
        <p>Difference in this input · {(row.scenario.value - row.historical.value).toLocaleString("en-US", {maximumSignificantDigits: 15})} {row.scenario.unit}</p>}
    </div>)}{result.limitations.map(message => <p key={message} className="muted">{message}</p>)}</div>;
}
