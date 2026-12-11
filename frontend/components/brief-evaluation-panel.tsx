"use client";

import {useState} from "react";
import {Panel} from "@/components/page";
import {getBriefEvaluationSuite,runBriefEvaluation,type AiEvaluationRun} from "@/lib/api/ai-evaluation";
import {useLatestResource} from "@/lib/use-latest-resource";

function show(value:unknown) {
  if (value == null) return "Unavailable";
  return typeof value === "string" ? value.replaceAll("_"," ") : JSON.stringify(value);
}

export function BriefEvaluationPanel({savedRuns}:{savedRuns:AiEvaluationRun[] | null}) {
  const suite = useLatestResource(getBriefEvaluationSuite);
  const [createdRuns,setCreatedRuns] = useState<AiEvaluationRun[]>([]);
  const runs = [...createdRuns,...(savedRuns ?? []).filter(row => !createdRuns.some(item => item.id === row.id))];
  const [selected,setSelected] = useState<number>();
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const run = runs.find(item => item.id === selected) ?? runs[0];
  const report = run?.report_json;
  async function evaluate() {
    if (busy || !suite.data) return;
    setBusy(true); setError("");
    try {
      const result = await runBriefEvaluation(suite.data.suite_sha256);
      setCreatedRuns(previous => [result,...previous.filter(row => row.id !== result.id)]);
      setSelected(result.id);
    } catch (failure) {setError(failure instanceof Error ? failure.message : "Evaluation unavailable.");}
    finally {setBusy(false);}
  }
  return <Panel title="AI source review evaluation">
    {suite.data ? <><p>{suite.data.prompt_version} · {suite.data.suite_version}</p>
      <p>Replay retained provider responses and controlled cases locally. The report records the expected and observed decision for each case.</p>
      <button type="button" disabled={busy} onClick={() => void evaluate()}>{busy ? "Evaluating…" : "Run source review evaluation"}</button></>
      : suite.status === "error" ? <p role="alert">Evaluation suite unavailable. <button type="button" onClick={() => void suite.reload().catch(() => {})}>Retry suite</button></p> : <p role="status">Loading evaluation suite…</p>}
    {error && <p role="alert">{error}</p>}
    {savedRuns && !runs.length && <p>No saved AI evaluation runs.</p>}
    {runs.length > 0 && <label>Saved AI evaluation<select value={run?.id ?? ""} onChange={event => setSelected(Number(event.target.value))}>
      {runs.map(item => <option key={item.id} value={item.id}>#{item.id} · {item.completed_at ?? item.created_at}</option>)}</select></label>}
    {report && <section aria-label="Saved AI evaluation report">
      <h3>Evaluation #{run!.id}</h3>
      <p>{report.prompt_version} · {report.suite_version}</p>
      <p>{report.counts.passed} of {report.counts.total} outcomes matched · {report.counts.failed} mismatches</p>
      <div className="table-wrap" role="region" tabIndex={0} aria-label="Source review evaluation cases"><table>
        <thead><tr><th>Case</th><th>Evidence</th><th>Check</th><th>Expected</th><th>Observed</th><th>Result</th></tr></thead>
        <tbody>{report.cases.map(row => <tr key={row.case_id}><th scope="row">{row.case_id}</th><td>{show(row.origin)}</td>
          <td>{show(row.category)}</td><td>{show(row.expected)}</td><td>{show(row.actual)}</td><td><details><summary>{row.passed ? "Matched" : "Mismatch"}</summary>
            <p>{row.explanation}</p>{row.input_sha256 && <p>Input SHA-256 · <code>{row.input_sha256}</code></p>}
            {row.output_sha256 && <p>Output SHA-256 · <code>{row.output_sha256}</code></p>}</details></td></tr>)}</tbody>
      </table></div>
      <details><summary>Evaluation fingerprints and limitations</summary>
        <p>Suite SHA-256 · <code>{report.suite_sha256}</code></p><p>Report SHA-256 · <code>{report.report_sha256}</code></p>
        <ul>{report.limitations.map(reason => <li key={reason}>{reason}</li>)}</ul>
      </details>
    </section>}
  </Panel>;
}
