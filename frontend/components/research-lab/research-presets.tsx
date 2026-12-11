"use client";

import { useCallback, useState } from "react";
import { Panel } from "@/components/page";
import { ApiError } from "@/lib/api/contract";
import { listResearchPresets, replayResearchPreset, saveResearchPreset, type ResearchPreset, type ResearchRun } from "@/lib/api/research-lab";
import { useLatestResource } from "@/lib/use-latest-resource";
import { runPendingResearchAction } from "@/lib/pending-research-action";

export function ResearchPresets({ run, onOpen }: { run: ResearchRun | null; onOpen: (id: number) => void }) {
  const [visited, setVisited] = useState(false);
  return <Panel title="Named research presets" collapsible onToggle={event => {
    if (event.currentTarget.open) setVisited(true);
  }}>{visited && <PresetHistory run={run} onOpen={onOpen} />}</Panel>;
}

function PresetHistory({ run, onOpen }: { run: ResearchRun | null; onOpen: (id: number) => void }) {
  const [pages, setPages] = useState<number[]>([]);
  const before = pages.at(-1);
  const presets = useLatestResource(useCallback(() => listResearchPresets(before), [before]));
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<ResearchRun | null>(null);
  async function save(title: string, expectedVersion: number) {
    if (!run || busy || !title.trim()) return;
    setBusy(true); setMessage(""); setError("");
    try {
      const saved = await saveResearchPreset(title.trim(), run, expectedVersion);
      setMessage(`Saved ${saved.name}, version ${saved.version}, from run #${saved.source_run_id}.`);
      setName(""); setPages([]);
      if (!before) void presets.reload().catch(() => {});
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Could not save the preset."); }
    finally { setBusy(false); }
  }
  async function replay(preset: ResearchPreset) {
    if (busy) return;
    setBusy(true); setResult(null); setMessage(""); setError("");
    try {
      setResult(await runPendingResearchAction("preset-replay", String(preset.id), key => replayResearchPreset(preset, key)));
    } catch (failure) {
      const text = failure instanceof Error ? failure.message : "Could not replay the preset.";
      setError(failure instanceof ApiError && failure.processingRunId ? `${text} Processing run #${failure.processingRunId}.` : text);
    } finally { setBusy(false); }
  }
  return <>
    {run ? <form onSubmit={event => { event.preventDefault(); void save(name, 0); }}>
      <label>New preset name<input value={name} onChange={event => setName(event.target.value)} maxLength={80} required /></label>
      <button type="submit" disabled={busy}>Save run {run.run_id} as a new preset</button>
    </form> : <p>Open or calculate a research run to save its exact inputs under a name.</p>}
    {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}
    {presets.status === "error" ? <p role="alert">Preset history unavailable: {presets.error}</p>
      : presets.status === "loading" ? <p role="status">Loading presets…</p>
      : presets.data?.length ? <ul>{presets.data.map(preset => <li key={preset.id}>
        <strong>{preset.name} · version {preset.version}</strong> · {preset.kind} · source run #{preset.source_run_id}
        <div className="button-row">
          <button type="button" disabled={busy} onClick={() => void replay(preset)}>Replay {preset.name} v{preset.version}</button>
          {run && run.run_id !== preset.source_run_id && <button type="button" disabled={busy} onClick={() => void save(preset.name, preset.version)}>Save run {run.run_id} after v{preset.version}</button>}
        </div>
      </li>)}</ul> : <p>No saved presets on this page.</p>}
    <div className="button-row">
      <button type="button" disabled={busy || !pages.length} onClick={() => setPages(values => values.slice(0,-1))}>Newer presets</button>
      <button type="button" disabled={busy || presets.data?.length !== 25} onClick={() => { const last = presets.data?.at(-1); if (last) setPages(values => [...values, last.id]); }}>Older presets</button>
      <button type="button" disabled={busy} onClick={() => void presets.reload().catch(() => {})}>Refresh presets</button>
    </div>
    {result?.replay && <section aria-label="Preset replay comparison">
      <h3>Replay of {result.replay.preset_name} v{result.replay.preset_version}</h3>
      <p>Original run #{result.replay.source_run_id} · Replay #{result.run_id} · {result.replay.output_matches ? "Output hashes match" : "Output changed"}</p>
      <p>Input SHA-256 <code>{result.manifest.input_sha256}</code></p>
      {result.replay.changes.length ? <ul>{result.replay.changes.map(change => <li key={change.component}>{change.component}: {change.before ?? "absent"} → {change.after ?? "absent"}</li>)}</ul> : <p>Adapter and dependency versions match.</p>}
      <button type="button" onClick={() => onOpen(result.run_id)}>Open replay run {result.run_id}</button>
    </section>}
  </>;
}
