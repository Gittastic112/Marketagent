"use client";

import type { FinancialScenarioComparison, FinancialScenarioInput } from "@/lib/api/dated-inputs";
import { financialScenarioFields } from "../financial-scenario-comparison";

export type ScenarioEntry = Omit<FinancialScenarioInput, "value"> & { value: string };

export function savedScenarioEntries(snapshot?: FinancialScenarioComparison | null): ScenarioEntry[] {
  return (snapshot?.rows ?? []).map(({target_field, period_end, scenario}) => ({target_field, period_end,
    value: scenario.value == null ? "" : String(scenario.value), unit: scenario.unit ?? "",
    basis: scenario.basis, provenance: scenario.provenance, evidence_date: scenario.evidence_date}));
}

export function readScenarioInputs(entries: ScenarioEntry[]): FinancialScenarioInput[] {
  return entries.map(entry => {
    const value = Number(entry.value);
    if (!entry.value.trim() || !Number.isFinite(value) || !entry.period_end || !entry.evidence_date
        || !entry.provenance.trim() || !entry.basis.trim() || !entry.unit) {
      throw new Error(`Complete the amount, period, evidence date, source and basis for ${entry.target_field.replaceAll("_", " ")}.`);
    }
    return {...entry, value, provenance: entry.provenance.trim(), basis: entry.basis.trim()};
  });
}

type Props = {
  entries: ScenarioEntry[]; currency: string | null; day: string; asOf: string;
  busy: boolean; onAsOf: (day: string) => void; onChange: (entries: ScenarioEntry[]) => void;
};

export function FirstModelScenario({entries, currency, day, asOf, busy, onAsOf, onChange}: Props) {
  const available = financialScenarioFields.filter(([key]) => !entries.some(entry => entry.target_field === key));
  function add(field: string) {
    if (!field) return;
    onChange([...entries, {target_field: field, value: "", period_end: "", evidence_date: "", basis: "",
      provenance: "", unit: field === "diluted_shares" ? "shares" : currency ?? ""}]);
  }
  function update(field: string, patch: Partial<ScenarioEntry>) {
    onChange(entries.map(entry => entry.target_field === field ? {...entry, ...patch} : entry));
  }
  return <details>
    <summary>Use assumption-based financial inputs{entries.length > 0 && ` (${entries.length})`}</summary>
    <fieldset className="form-grid" disabled={busy}>
      <label>Add a financial input<select value="" onChange={event => add(event.target.value)}>
        <option value="">Choose an input</option>
        {available.map(([key, label]) => <option key={key} value={key} disabled={!currency && key !== "diluted_shares"}>{label}</option>)}
      </select></label>
      {entries.length > 0 && <label>Scenario knowledge date<input type="date" min={day}
        value={asOf} onChange={event => onAsOf(event.target.value)} /></label>}
      {entries.map(entry => {
        const field = entry.target_field;
        const label = financialScenarioFields.find(([key]) => key === field)?.[1] ?? field;
        return <fieldset key={field} className="form-grid"><legend>{label}</legend>
          <label>Conditional amount in full {entry.unit}<input type="number" step="any" value={entry.value}
            onChange={event => update(field, {value: event.target.value})} /></label>
          <label>Period end for the amount<input type="date" max={day} value={entry.period_end}
            onChange={event => update(field, {period_end: event.target.value})} /></label>
          <label>Date of scenario evidence or judgment<input type="date" value={entry.evidence_date}
            onChange={event => update(field, {evidence_date: event.target.value})} /></label>
          <label>Source and locator<input maxLength={2000} value={entry.provenance}
            onChange={event => update(field, {provenance: event.target.value})} /></label>
          <label>Assumption and calculation<textarea maxLength={2000} value={entry.basis}
            onChange={event => update(field, {basis: event.target.value})} /></label>
          <button type="button" className="secondary-button" onClick={() => onChange(entries.filter(row => row.target_field !== field))}>
            Remove {label}
          </button>
        </fieldset>;
      })}
    </fieldset>
  </details>;
}
