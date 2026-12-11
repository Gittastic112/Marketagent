"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { generateValuationMemo, fetchValuationMemo, type ValuationMemoResponse } from "@/lib/api/ai";
import { fetchValuationMemoHistory, type ValuationMemoEdition } from "@/lib/api/valuation-memo-history";
import type { DcfAssumptionSet } from "@/lib/api/valuation";
import { AI_DISCLOSURES } from "@/lib/ai-privacy";
import { createRequestGate } from "@/lib/latest-request";
import { useLatestResource } from "@/lib/use-latest-resource";
import { memoBasisError, memoSessionKey, valuationMemoExport, verifyMemoText, type MemoSelection } from "@/lib/valuation-memo";
import { AIExplanationEvidence } from "./ai-explanation-evidence";
import { MemoMarkdown } from "./memo-markdown";

type MemoPanelProps = {
  valuationId: number; assumptions: DcfAssumptionSet; blocked: boolean; historical?: boolean;
};

export function ValuationMemoPanel(props: MemoPanelProps) {
  const selection: MemoSelection = { valuationId: props.valuationId, assumptionSetId: props.assumptions.id,
    scenario: props.assumptions.scenario, assumptionsUpdatedAt: props.assumptions.updated_at,
    outputId: props.assumptions.outputs?.id };
  return <MemoWorkspace key={memoSessionKey(selection)} {...props} />;
}

function MemoWorkspace(props: MemoPanelProps) {
  const [history, setHistory] = useState(false);
  return <section aria-label="Valuation memo" className="stack">
    <h3>Valuation Memo</h3>
    <button type="button" className="btn btn-secondary" onClick={() => setHistory(!history)}>
      {history ? "Return to selected saved version" : "Browse saved memo editions"}
    </button>
    {history ? <MemoHistory valuationId={props.valuationId} scenario={props.assumptions.scenario} /> : <ValuationMemoSession {...props} />}
  </section>;
}

function MemoHistory({ valuationId, scenario }: { valuationId: number; scenario: string }) {
  const [pages, setPages] = useState<number[]>([]);
  const [selected, setSelected] = useState<ValuationMemoEdition | null>(null);
  const cursor = pages.at(-1);
  const load = useCallback(() => fetchValuationMemoHistory(valuationId, scenario, cursor), [valuationId, scenario, cursor]);
  const history = useLatestResource(load);
  return <div className="stack valuation-memo-history">
    <h4>Saved editions for model #{valuationId}, {scenario}</h4>
    {history.status === "loading" && <p role="status">Loading saved editions…</p>}
    {history.status === "error" && <p role="alert">{history.error} <button type="button" onClick={() => void history.reload().catch(() => {})}>Retry history</button></p>}
    {history.data?.editions.length === 0 && <p>No saved memo editions for this scenario.</p>}
    {Boolean(history.data?.editions.length) && <label>Saved memo edition <select value={selected?.ai_output_id ?? ""}
      onChange={event => setSelected(history.data?.editions.find(edition => edition.ai_output_id === Number(event.target.value)) ?? null)}>
      <option value="">Select an edition</option>
      {history.data?.editions.map(edition => <option value={edition.ai_output_id} key={edition.ai_output_id}>
        Memo #{edition.ai_output_id} · assumptions #{edition.assumption_set_id} · {edition.generated_at}{edition.is_mock ? " · Mock Data" : ""}
      </option>)}
    </select></label>}
    {pages.length > 0 && <button type="button" onClick={() => { setSelected(null); setPages(pages.slice(0, -1)); }}>Newer editions</button>}
    {history.data?.next_before_id != null && <button type="button" onClick={() => {
      setSelected(null); setPages([...pages, history.data!.next_before_id!]);
    }}>Older editions</button>}
    {selected && <MemoEdition key={selected.ai_output_id} valuationId={valuationId} scenario={scenario} edition={selected} />}
  </div>;
}

function MemoEdition({ valuationId, scenario, edition }: { valuationId: number; scenario: string; edition: ValuationMemoEdition }) {
  const load = useCallback(async () => {
    const result = await fetchValuationMemo(valuationId, scenario, edition.assumption_set_id, edition.ai_output_id);
    const evidence = result.evidence;
    if (!result.memo_markdown || !evidence || result.ai_output_id !== edition.ai_output_id || evidence.ai_output_id !== edition.ai_output_id
        || evidence.valuation_model_id !== valuationId || evidence.assumption_set_id !== edition.assumption_set_id || evidence.scenario !== scenario) {
      throw new Error("The returned memo does not match the selected saved edition.");
    }
    return verifyMemoText(result);
  }, [valuationId, scenario, edition]);
  const stored = useLatestResource(load);
  if (stored.status === "loading") return <p role="status">Loading selected edition…</p>;
  if (stored.status === "error") return <p role="alert">{stored.error} <button type="button" onClick={() => void stored.reload().catch(() => {})}>Retry edition</button></p>;
  return stored.data && <MemoArtifact memo={stored.data} />;
}

function ValuationMemoSession({ valuationId, assumptions, blocked, historical = false }: MemoPanelProps) {
  const validate = useCallback((result: ValuationMemoResponse) => {
    const problem = memoBasisError(result, { valuationId, assumptionSetId: assumptions.id,
      scenario: assumptions.scenario, assumptionsUpdatedAt: assumptions.updated_at, outputId: assumptions.outputs?.id });
    if (problem) throw new Error(problem);
    return verifyMemoText(result);
  }, [valuationId, assumptions.id, assumptions.scenario, assumptions.updated_at, assumptions.outputs?.id]);
  const loader = useCallback(() => fetchValuationMemo(valuationId, assumptions.scenario, assumptions.id).then(validate),
    [valuationId, assumptions.scenario, assumptions.id, validate]);
  const stored = useLatestResource(loader);
  const [generated, setGenerated] = useState<ValuationMemoResponse | null>(null);
  const [attempted, setAttempted] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [consent, setConsent] = useState(false);
  const gate = useMemo(createRequestGate, []);
  useEffect(() => () => gate.invalidate(), [gate]);
  const memo = attempted ? generated : stored.data;

  async function generate() {
    if (!consent || generating || blocked || historical) return;
    const current = gate.begin();
    setGenerating(true); setAttempted(true); setGenerated(null); setError("");
    try {
      const result = await generateValuationMemo(valuationId, assumptions.scenario, {
        assumption_set_id: assumptions.id, assumptions_updated_at: assumptions.updated_at,
      });
      const verified = await validate(result);
      if (current()) setGenerated(verified);
    } catch (failure) {
      if (current()) setError(failure instanceof Error ? failure.message : "Memo generation unavailable. Reload stored memo before retrying.");
    } finally { if (current()) setGenerating(false); }
  }

  return <div className="stack">
    <p>Optional AI interpretation of saved assumptions #{assumptions.id}, scenario {assumptions.scenario}. Unsaved edits are excluded. Generating a memo does not save or approve valuation inputs.</p>
    {historical ? <p role="status" className="basis-note">Historical version. Open a saved edition to download it. Generation is available from the latest version.</p>
      : blocked && <p role="status" className="basis-note">Generation unavailable. Review saved input and calculation diagnostics, then save a valid version.</p>}
    {!historical && <label><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} /> {AI_DISCLOSURES.valuationMemo}</label>}
    <div className="section-intro">
      {!historical && <button type="button" className="btn btn-primary" disabled={generating || !consent || blocked || stored.status === "loading"} onClick={() => void generate()}>
        {generating ? "Writing memo…" : memo?.memo_markdown ? "Regenerate Memo" : "Generate Memo"}
      </button>}
      <button type="button" className="btn btn-secondary" disabled={generating || stored.status === "loading"} onClick={() => {
        gate.invalidate(); setAttempted(false); setGenerated(null); setError(""); void stored.reload().catch(() => {});
      }}>Reload stored memo</button>
    </div>
    {!attempted && stored.status === "loading" && <p role="status">Loading stored memo…</p>}
    {!attempted && stored.status === "error" && <p role="alert">Stored memo unavailable: {stored.error}</p>}
    {error && <p role="alert">{error}</p>}
    {generating && <p role="status">Generating an unreviewed AI explanation. Your saved model is unchanged.</p>}
    {memo?.memo_markdown ? <MemoArtifact memo={memo} /> : !generating && !error && stored.status === "ready" && <p>No memo generated for this saved version.{historical ? "" : " Generation requires explicit consent."}</p>}
  </div>;
}

function MemoArtifact({ memo }: { memo: ValuationMemoResponse }) {
  const evidence = memo.evidence;
  const sourceAnchorPrefix = `memo-${evidence?.valuation_model_id ?? "legacy"}-${evidence?.assumption_set_id ?? "unknown"}-${evidence?.ai_output_id ?? "unknown"}`;
  function download() {
    const artifact = valuationMemoExport(memo);
    const url = URL.createObjectURL(new Blob([artifact.content], {type: artifact.mimeType}));
    const link = document.createElement("a");
    link.href = url; link.download = artifact.filename;
    link.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <>
      <AIExplanationEvidence evidence={memo.evidence} sourceAnchorPrefix={sourceAnchorPrefix} />
      {evidence && <details><summary>Memo verification</summary>
        <p>Valuation model #{evidence.valuation_model_id} · saved assumptions #{evidence.assumption_set_id} · calculation #{evidence.output_id ?? "unavailable"} · memo #{evidence.ai_output_id}</p>
        <p>Original assumptions and calculation: {evidence.saved_basis_status ?? "legacy"}. Citation validation: {evidence.citation_validation_status ?? "not evaluated"}.</p>
        <p className="brief-source-hash">Memo text SHA-256: {evidence.memo_text_sha256 ?? "Unavailable for this edition"}</p>
        <p className="brief-source-hash">Assumptions SHA-256: {evidence.assumptions_hash ?? "Unavailable for this edition"}</p>
        <p className="brief-source-hash">Calculation SHA-256: {evidence.output_hash ?? "Unavailable for this edition"}</p>
      </details>}
      <p className="basis-note">Source markers link only to this memo’s registered inputs. External links are model-provided and have not been verified. Embedded HTML and images are omitted.</p>
      <MemoMarkdown markdown={memo.memo_markdown ?? ""} sourceIds={evidence?.source_ids ?? []} failedSources={evidence?.failed_source_ids} sourceAnchorPrefix={sourceAnchorPrefix} />
      <button type="button" className="btn btn-secondary" onClick={download}>Download memo with evidence</button>
  </>;
}
