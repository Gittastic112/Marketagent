"use client";

import {SourceDrawer} from "@/components/research/source-drawer";

import {useEffect, useMemo, useRef, useState} from "react";
import {loadEvidenceReport, recordEvidenceDecision, type EvidenceFact, type EvidenceItem, type EvidenceReport} from "@/lib/api/financial-receipts";

const stages = {checked:"Previously checked", repeated:"Repeated disclosure", changed:"Changed",
  unresolved:"Unresolved", legacy:"No personal receipt"};
const nextStep = {
  recheck:"Recheck the evidence", inspect:"Needs a decision", checked:"Your decision still matches",
  batch:"Source match available for batch review", history:"Earlier shared history", open:"Your question is still open"
};
const needsDecision = (item: EvidenceItem) => ["inspect", "recheck", "open"].includes(item.next_review);
const decisions = {retain:"Retain this record", propose:"Propose replacement", unresolved:"Leave unresolved", reopen:"Reopen"};
const label = (code:string) => code.replaceAll("_"," ");
const text = (value:unknown) => value == null ? "Unknown" : typeof value === "object" ? JSON.stringify(value) : String(value);

function Source({fact}:{fact:EvidenceFact}) {
  return <article className="evidence-source">
    <strong>#{fact.id} · {label(fact.metric)} · {fact.year ?? "Period unknown"}</strong>
    <p>{fact.form || "Source"} · {fact.accession || "Accession unknown"} · filed {fact.filed ?? "date unknown"}</p>
    <p>Reported <b>{fact.value ?? "Unknown"} {fact.reported_unit}</b></p>
    <p>Normalized <b>{fact.normalized ?? "Unavailable"} {fact.normalized && text(fact.fields.unit)}</b> · decimals {fact.decimals ?? "unknown"}</p>
    <p>{text(fact.fields.instant ?? fact.fields.start)}{!fact.fields.instant && " to " + text(fact.fields.end)}</p>
    {!!fact.missing.length && <p>Unverified fields · {fact.missing.map(label).join(", ")}</p>}
    {typeof fact.fields.issuer==="number" && <SourceDrawer company={fact.fields.issuer} source={"fact."+fact.id}/>}
    <a href={fact.href} target="_blank" rel="noopener noreferrer">Open source #{fact.document_id} ↗</a>
    <details><summary>Context and fingerprints</summary>
      <dl>{Object.entries(fact.fields).map(([name,value]) => <div key={name}><dt>{label(name)}</dt><dd>{text(value)}</dd></div>)}
        <div><dt>Fact key</dt><dd>{fact.key || "Insufficient evidence"}</dd></div>
        <div><dt>Source hash</dt><dd>{fact.source_hash || "Unavailable"}</dd></div>
        <div><dt>Locator hash</dt><dd>{fact.locator_hash}</dd></div>
      </dl>
    </details>
  </article>;
}

function EvidenceDetail({item, report, byId, disabled, save}:{
  item:EvidenceItem; report:EvidenceReport; byId:Map<number,EvidenceItem>; disabled:boolean;
  save:(choice:keyof typeof decisions, reason:string, replacement?:number) => void;
}) {
  const [compareId, setCompareId] = useState(item.comparisons[0]?.candidate_id);
  const [choice, setChoice] = useState<keyof typeof decisions>("unresolved");
  const [reason, setReason] = useState("");
  const compared = item.comparisons.find(r => r.candidate_id === compareId);
  const peer = compared && byId.get(compared.candidate_id);
  const checks = report.checks.filter(check => check.contributors.includes(item.id));
  return <div className="evidence-detail">
    <strong>{item.statement} · {label(item.kind)} · {label(item.review_status)}</strong>
    <div className="rounded-md border border-border p-3 text-sm">
      <strong>{nextStep[item.next_review]}</strong>
      {!!item.changes.length && <p>Since your last decision · {item.changes.join(", ")}.</p>}
      {item.next_review === "checked" && <p>No repeat decision needed for this exact evidence. Shared review and promotion are separate.</p>}
      {!!item.history.length && <p>Last decision · {label(item.history.at(-1)!.decision)} · {item.history.at(-1)!.reason}</p>}
      <p>{item.reason}</p>
    </div>
    {!!item.related_versions.length && <p>Same metric in saved versions {item.related_versions.join(", ")}. Check the basis before making a change.</p>}
    {item.source_revision && <p>Revision {item.source_revision.revision} · observed {item.source_revision.observed_at}
      {item.source_revision.superseded_at && " · superseded " + item.source_revision.superseded_at}</p>}
    {compared && peer ? <>
      <label>Compare with <select value={compareId} onChange={e => {setCompareId(Number(e.target.value)); setReason("");}}>
        {item.comparisons.map(c => <option key={c.candidate_id} value={c.candidate_id}>
          #{c.candidate_id} · {byId.get(c.candidate_id)?.accession ?? "No accession"} · {label(c.status)}
        </option>)}
      </select></label>
      <p>Calculation · {label(compared.status)} · {compared.differences.length ? "Differences in " + compared.differences.map(label).join(", ")
        : "No observed difference in the compared fields. Check missing context."}</p>
    </> : <p>No other retained candidate for this metric and fiscal period.</p>}
    <div className="evidence-pair"><Source fact={item}/>{peer && <Source fact={peer}/>}</div>
    <details><summary>Statement checks ({checks.length})</summary>
      {!checks.length && <p>No supported statement check for this row.</p>}
      {checks.map(check => <div key={check.code} className="evidence-check">
        <strong>{check.formula} · {check.status}</strong>
        <p>{check.contributors.map(id => <a key={id} href={byId.get(id)?.href} target="_blank" rel="noopener noreferrer">
          #{id} {label(byId.get(id)?.metric ?? "unknown")} {byId.get(id)?.normalized ?? "unknown"} </a>)}</p>
        {check.missing.length > 0 && <p>Missing {check.missing.map(label).join(", ")}</p>}
        {check.duplicates.length > 0 && <p>Duplicate {check.duplicates.map(label).join(", ")}</p>}
        {check.residual != null ? <p>Reported {check.actual} · computed {check.expected} · residual {check.residual} · allowed rounding {check.tolerance} {check.unit}</p>
          : <p>Cannot calculate a residual without unique inputs, matching units, complete context and precision.</p>}
      </div>)}
    </details>
    <details><summary>Decision history ({item.history.length})</summary>
      {!item.history.length && <p>No personal receipt. A prior shared status has no verified personal review scope.</p>}
      {[...item.history].reverse().map(receipt => <article key={receipt.id} className="evidence-check">
        <strong>{receipt.reviewer} · {label(receipt.decision)} · {new Date(receipt.created_at).toLocaleString()}</strong>
        <p>#{receipt.id} · {receipt.policy}{receipt.supersedes_id && " · supersedes #" + receipt.supersedes_id}
          {receipt.replacement_id && " · proposed #" + receipt.replacement_id}</p>
        <p>{receipt.reason}</p><Source fact={receipt.fact}/>
      </article>)}
    </details>
    <form onSubmit={event => {event.preventDefault(); if (reason.trim()) save(choice,reason.trim(),choice === "propose" ? compareId : undefined);}}>
      <label>Evidence decision <select value={choice} onChange={e => setChoice(e.target.value as keyof typeof decisions)}>
        {Object.entries(decisions).map(([key,title]) => <option key={key} value={key}
          disabled={(key === "propose" && !peer) || (key === "reopen" && !item.history.length)}>{title}</option>)}
      </select></label>
      <label>Review reason <textarea rows={2} value={reason} required maxLength={500} onChange={e => setReason(e.target.value)}/></label>
      <p>Private decision about #{item.id}{choice === "propose" && " with proposed replacement #" + compareId}. Source values, shared review status and valuation inputs stay unchanged.</p>
      <button className="secondary-button" type="submit" disabled={disabled || !reason.trim()}>Save evidence decision</button>
    </form>
  </div>;
}

export function FinancialReceipts({companyId}:{companyId:number}) {
  const [open,setOpen] = useState(false);
  const [report,setReport] = useState<EvidenceReport|null>(null);
  const [error,setError] = useState("");
  const [notice,setNotice] = useState("");
  const [loading,setLoading] = useState(false);
  const [scope,setScope] = useState("exceptions");
  const [period,setPeriod] = useState("");
  const [statement,setStatement] = useState("");
  const [selected,setSelected] = useState<number|null>(null);
  const sequence = useRef(0);
  const locked = useRef(false);
  useEffect(() => () => {sequence.current++;},[companyId]);

  const items = report?.items ?? [];
  const byId = useMemo(() => new Map((report?.items ?? []).map(item => [item.id,item])),[report]);
  const pending = items.filter(needsDecision);
  const work = scope === "work";
  const matches = (work ? pending : items).filter(i => (work || scope === "all" || scope === i.status ||
    (scope === "exceptions" && !["statement","component","history"].includes(i.kind))) &&
    (!period || String(i.year) === period) && (!statement || i.statement === statement));
  const active = matches.find(row => row.id === selected) ?? matches[0];
  async function refresh(write?:Parameters<typeof recordEvidenceDecision>[1]) {
    if (locked.current) return;
    const request = ++sequence.current;
    locked.current = true;
    setLoading(true); setError(""); setNotice("");
    try {
      if (write) {
        const saved = await recordEvidenceDecision(companyId,write);
        if (sequence.current !== request) return;
        setNotice("Decision saved · receipt #" + saved.id);
        if (work && write.decision === "retain") {
          const index = matches.findIndex(r => r.id === write.candidate_id);
          setSelected(matches[index+1]?.id ?? null);
        } else {
          setScope("all");
          setSelected(write.candidate_id);
        }
      }
      const next = await loadEvidenceReport(companyId);
      if (sequence.current !== request) return;
      if (next.company_id !== companyId) throw new Error("Issuer changed. Reload evidence.");
      setReport(next);
    } catch (err) {
      if (sequence.current === request) setError(err instanceof Error ? err.message : "Evidence unavailable. Reload to check the current state.");
    } finally {
      locked.current = false;
      if (sequence.current === request) setLoading(false);
    }
  }
  return <section className="receipt-panel" aria-label="Filing evidence history">
    <button type="button" className="secondary-button" aria-expanded={open} onClick={() => {
      if (!open) void refresh(); setOpen(!open);
    }}>{open ? "Close filing comparison" : "Compare evidence and review history"}</button>
    {open && <div>
      <p role="status">{loading ? "Checking retained evidence…" : notice}</p>
      {error && <p role="alert">{error} Check the saved history before retrying.</p>}
      <button type="button" className="underline" disabled={loading} onClick={() => void refresh()}>Reload evidence</button>
      {report && <>
        <p>Calculation · {new Date(report.checked_at).toLocaleString()} · {report.policy} · {items.length} records. Every row is available. No automatic approvals.</p>
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className="secondary-button" aria-pressed={work}
            onClick={() => {setScope("work");setSelected(null);setStatement("");setPeriod("");}}>
            Work through exceptions · {pending.length}
          </button>
          <span className="text-sm">{items.filter(i=>i.next_review==="recheck").length} changed since review · {items.filter(i=>i.next_review==="open").length} open questions</span>
        </div>
        {work && <p>After you retain a record, the next exception opens. Open questions remain here.
          Use Previously checked to audit or reopen a decision.</p>}
        <nav aria-label="Evidence filters">
          {Object.entries({exceptions:"Exceptions", all:"All evidence",...stages}).map(([key,title]) =>
            <button type="button" key={key} aria-pressed={scope === key} onClick={() => {setScope(key);setSelected(null);}}>
              {title} {key === "all" ? items.length : key === "exceptions" ?
                items.filter(i => !["statement","component","history"].includes(i.kind)).length : report.counts[key] ?? 0}
            </button>)}
        </nav>
        <div className="flex flex-wrap items-center gap-3">
          <label>Statement <select value={statement} onChange={e => setStatement(e.target.value)}>
            <option value="">All statements</option>{[...new Set(items.map(i => i.statement))].sort().map(s => <option key={s}>{s}</option>)}
          </select></label>
          <label>Fiscal period <select value={period} onChange={e => setPeriod(e.target.value)}>
            <option value="">All periods</option>{[...new Set(items.map(i => String(i.year)))].sort().reverse().map(y => <option key={y} value={y}>{y === "null" ? "Unknown" : y}</option>)}
          </select></label>
          <span>{matches.length} in this view</span>
        </div>
        {active ? <div className="receipt-workspace">
          <div className="receipt-list" aria-label="Candidate records">{matches.map(row =>
            <button type="button" key={row.id} aria-pressed={active.id === row.id} onClick={() => setSelected(row.id)}>
              <strong>#{row.id} · {label(row.metric)}</strong><br/>{row.year} · {label(row.kind)} · {label(row.status)}
            </button>)}</div>
          <EvidenceDetail key={active.fingerprint} item={active} report={report} byId={byId}
            disabled={!!error || loading} save={(decision,reason,replacement_id) => void refresh({
              decision, reason, replacement_id, candidate_id:active.id, fingerprint:active.fingerprint})}/>
        </div> : work && !pending.length ? <p>No individual exceptions remain in this view. Check Today for batch matches and shared review status.</p> : <p>No records match these filters. Select All evidence to inspect other review states.</p>}
      </>}
    </div>}
  </section>;
}
