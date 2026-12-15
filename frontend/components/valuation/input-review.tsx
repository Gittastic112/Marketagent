"use client";

import {useRef, useState} from "react";
import {getInputReview, previewValuationVersion, saveReviewedValuationVersion,
  type InputReview, type PerShareBridge, type ValuationPreview} from "@/lib/api/valuation-preview";

const money = new Intl.NumberFormat("en-US",{maximumSignificantDigits:15});
const amt = (n:number|null|undefined) => n == null ? "Unavailable" : money.format(n);
const label = (s:string) => s.replaceAll("_"," ");
const rate = (n:number|null) => n == null ? "Unknown" : amt(n*100)+"%";

export function ChangeAttribution({bridge}:{bridge:PerShareBridge}) {
  return <div className="space-y-1">
    <p>Held fixed · initial WACC {rate(bridge.wacc_start)} · terminal WACC {rate(bridge.wacc_terminal)} · tax {rate(bridge.tax_rate)}</p>
    {bridge.drivers.map(row => <p key={row.field}>{label(row.field)} alone · {amt(row.change)} per share · revision #{row.revision_id}</p>)}
    <p>Interaction {amt(bridge.interaction)} · total change {amt(bridge.total)} per share</p>
  </div>;
}

function SupportingBalances({report}:{report:InputReview}) {
  const {proof, debt, trade} = report;
  const [year,setYear] = useState("");
  const [onlyGaps, setOnlyGaps] = useState(true);
  const rows = report.checklist.filter(row => (!year || String(row.year) === year)
    && (!onlyGaps || row.status !== "recorded_with_source"));
  const facts = new Map(report.facts.map(row => [row.fact_id, row]));
  return <>
    {proof && <div className="rounded-lg border p-3 space-y-1">
      <strong>Fact · {proof.concept}</strong>
      <p>{proof.unit} {amt(proof.amount)} · instant {proof.instant} · entity {proof.entity} · undimensioned context {proof.context_id}</p>
      <p>Accession {proof.accession} · {proof.policy} · <a className="underline" target="_blank" rel="noopener noreferrer" href={proof.href}>Open original fact {proof.fact_id} ↗</a></p>
      <p>The original filing supplies the instant missing from the stored annual row. The saved input’s scope still needs review.</p>
      <details><summary>Filing fingerprint</summary><code className="break-all">{proof.sha256}</code></details>
    </div>}
    <details className="space-y-2" open={!!proof}>
      <summary>Compare saved cash and debt · {report.currency}</summary>
      <p>Calculation · difference is filing less saved. Each row is a separate definition. An exact match cannot establish intent.
        Check other investments and lease deductions for overlap. A net movement alone cannot explain repayments or new borrowing.</p>
      {report.comparisons.map(line => <div key={line.scope} className="rounded-lg border p-3 tabular-nums">
        <strong>{line.scope}</strong>
        <p>Saved {amt(line.saved)} · filing {amt(line.amount)} · difference {amt(line.difference)}
          {line.difference === 0 && " · exact amount match"}</p>
        {line.amount == null && <p>{line.missing.length ? "Missing or unverified · " + line.missing.join(", ") :
          "Check the scope, units and term-debt note before comparing."}</p>}
        {line.amount != null && <p>Prior annual balance {amt(line.prior)} · movement {amt(line.movement)}</p>}
        {proof && line.fact_ids.length > 0 && <details><summary>Trace amounts to filing</summary>
          {[...line.fact_ids, ...line.prior_ids].map(id => {
            const row = facts.get(id);
            return row && <p className="break-words" key={id}><a className="underline" href={proof.url+"#"+id}
              target="_blank" rel="noopener noreferrer">{row.instant} · {row.concept} · {row.unit} {amt(row.amount)} ↗</a></p>;
          })}
        </details>}
      </div>)}
    </details>
    <details><summary>Debt and lease reconciliation · {debt.policy}</summary>
      <p>Calculation · carrying subtotal {amt(debt.amount)} · term-debt residual {amt(debt.residual)} · separate operating leases {amt(debt.operating_leases)}</p>
      <p>Included in the formula · {debt.included.join(", ")}</p><p>Excluded from addition · {debt.excluded.join(", ")}</p>
      {!!debt.missing.length && <p>Missing · {debt.missing.join(", ")}</p>}<p>{debt.reason}</p>
    </details>
    <details><summary>Working capital and cash flow · {trade.policy}</summary>
      <p>Calculation · trade receivables + inventory − accounts payable</p>
      <p>Opening {trade.opening_date} · {amt(trade.opening)} · closing {trade.closing_date} · {amt(trade.closing)}</p>
      <p>Change {amt(trade.change)} · effect on cash flow {amt(trade.cash_effect)}</p>
      <p>{trade.reason}</p>
    </details>
    {proof && <details><summary>Balance sources ({report.facts.length})</summary>
      {report.facts.map(f => <p key={f.fact_id}><a className="underline" target="_blank" rel="noopener noreferrer"
        href={proof.url+"#"+f.fact_id}>{f.instant} · {f.concept} · {f.unit} {amt(f.amount)} ↗</a></p>)}
    </details>}
    <details><summary>Operating input checklist · {report.open_count} open of {report.checklist.length}</summary>
      <p>Source links establish traceability. Missing amounts stay unknown. Reconcile dilution before deducting awards separately.</p>
      <label>Checklist year <select value={year} onChange={e => setYear(e.target.value)}><option value="">Three years</option>
        {[...new Set(report.checklist.map(i=>i.year))].map(y => <option key={y}>{y}</option>)}</select></label>
      <label className="ml-4"><input type="checkbox" checked={onlyGaps}
        onChange={e => setOnlyGaps(e.target.checked)}/> Show only open inputs</label>
      <p>{rows.length} in this view · <a className="underline" href={"/companies/"+report.company_id+"/fundamentals#financial-candidate-review"}>Review financial evidence</a></p>
      {rows.map(row => <p key={row.year+row.metric}>
        <strong>{row.year} · {label(row.metric)} · {label(row.status)}</strong> · {row.action}
        {row.href && <a className="underline" target="_blank" rel="noopener noreferrer" href={row.href}> Inspect source ↗</a>}
      </p>)}
    </details>
  </>;
}

export function ReviewModelInputs({model, version}:{model:number;version:number}) {
  const [report,setReport] = useState<InputReview|null>(null);
  const [selected,setSelected] = useState<string[]>([]);
  const [preview,setPreview] = useState<ValuationPreview|null>(null);
  const [error,setError] = useState("");
  const [working,setWorking] = useState(false);
  const [reason,setReason] = useState("");
  const [saved,setSaved] = useState<number|null>(null);
  const lock = useRef(false);
  const pending = useRef<Record<string,unknown>|null>(null);
  function cancel() {setPreview(null);setSelected([]);setReason("");pending.current=null;}
  async function act(action:"load"|"preview"|"save") {
    if (lock.current) return;
    lock.current = true;
    setError(""); setWorking(true);
    try {
      if (action === "load") {
        cancel();
        const next = await getInputReview(model);
        if (next.model_id !== model || next.base_id !== version) throw new Error("The saved version changed. Reload the model.");
        setReport(next);
      } else if (action === "preview" && report && selected.length) {
        const request = {base_assumption_set_id:report.base_id, base_assumption_set_updated_at:report.updated_at,
          valuation_date:report.as_of, selected_revisions:report.fields.filter(r => r.eligible && selected.includes(r.field))
            .map(r => ({kind:"source_fact_revision",target_field:r.field,id:r.revision_id}))};
        const result = await previewValuationVersion(model,request);
        if (result.model_id !== model || result.base_assumption_set_id !== version || !result.ready || !result.bridge ||
            result.bridge.drivers.length !== selected.length || selected.some(field =>
              !result.changes.some(c => c.field === field && c.proposed === report.fields.find(r => r.field === field)?.proposed))) {
          throw new Error("The model or evidence changed. Reload before reviewing again.");
        }
        pending.current = {...request, preview_hash:result.preview_hash, submission_id:crypto.randomUUID()};
        setPreview(result);
      } else if (action === "save" && preview && pending.current && reason.trim().length >= 5) {
        const result = await saveReviewedValuationVersion(model,{...pending.current,change_reason:reason.trim()});
        setSaved(result.id);
        cancel();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "The request could not be verified.");
    } finally {lock.current=false;setWorking(false);}
  }
  if (saved) return <div role="status">Saved version #{saved}. <a href={window.location.pathname} className="underline">Open saved version</a></div>;
  return <div className="valuation-input-review">
    <button type="button" className="secondary-button" disabled={working} onClick={()=>void act("load")}>
      {report ? "Reload source comparison" : "Inspect filing and model inputs"}</button>
    {working && <p role="status">Checking the saved basis…</p>}
    {error && <p role="alert">{error} <a className="underline" href="">Reload saved versions before retrying</a>.</p>}
    {report && <fieldset disabled={working || !!error} className="space-y-3 mt-3">
      <legend>Version #{report.base_id} · {report.currency} · evidence through {report.as_of}</legend>
      {report.truncated && <p role="alert">Coverage is incomplete. Review the remaining records before changing values.</p>}
      <SupportingBalances report={report}/>
      {report.fields.map(row => <div key={row.field} className="border-t py-2">
        <label><input type="checkbox" checked={selected.includes(row.field)} disabled={!row.eligible || !!preview || report.truncated}
          onChange={e=>setSelected(e.target.checked ? [...selected,row.field] : selected.filter(s=>s!==row.field))}/>
          {" "}<strong>{label(row.field)}</strong> · saved {amt(row.saved)} · proposed {amt(row.proposed)}</label>
        <p>{row.reason}</p>
        {row.href && <a className="underline" target="_blank" rel="noopener noreferrer" href={row.href}>
          {row.claim_type} · {row.end} · published {row.published ?? "unknown"} · revision #{row.revision_id} ↗</a>}
      </div>)}
      {!preview ? <button type="button" className="secondary-button" disabled={!selected.length || report.truncated}
        onClick={()=>void act("preview")}>Preview selected changes</button>
        : <section aria-label="Selected model changes" className="rounded-lg border p-3 space-y-3">
          <strong>Estimate per share · {preview.currency} {amt(preview.previous_output?.intrinsic_value_per_share)} → {amt(preview.proposed_output?.intrinsic_value_per_share)}</strong>
          {preview.bridge && <ChangeAttribution bridge={preview.bridge}/>}
          {preview.diagnostics.map((d,i) => <p key={i}>{d.message}</p>)}
          <p>This creates a new version. Review any change of scope, including cash versus investments. The original remains available.</p>
          <label>Reason for changing these inputs<textarea className="block w-full border rounded p-2" rows={2}
            value={reason} maxLength={2000} onChange={e=>setReason(e.target.value)}/></label>
          <button type="button" className="primary-button" disabled={reason.trim().length<5} onClick={()=>void act("save")}>Save as new version</button>
          <button type="button" className="secondary-button" onClick={cancel}>Cancel preview</button>
        </section>}
    </fieldset>}
  </div>;
}
