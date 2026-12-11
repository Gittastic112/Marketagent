"use client";

import { useCallback, useEffect, useState } from "react";
import { Panel } from "@/components/page";
import { cancelIdentityJob, getIdentityJob, getSourceWorkerStatus, listIdentityJobs, submitIdentityJob, type JobSummary } from "@/lib/api/source-jobs";
import { useLatestResource } from "@/lib/use-latest-resource";
import { runPendingResearchAction } from "@/lib/pending-research-action";

const active = (job: JobSummary) => ["queued", "running", "retrying"].includes(job.status);

export function SourceJobsPanel() {
  const [visible, setVisible] = useState(false);
  const [visited, setVisited] = useState(false);
  return <Panel title="Queued OpenFIGI lookups" collapsible onToggle={event => {
    if (event.target !== event.currentTarget) return;
    setVisible(event.currentTarget.open);
    if (event.currentTarget.open) setVisited(true);
  }}>{visited && <JobHistory visible={visible} />}</Panel>;
}

function JobHistory({ visible }: { visible: boolean }) {
  const history = useLatestResource(listIdentityJobs);
  const worker = useLatestResource(getSourceWorkerStatus);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const selected = useLatestResource(useCallback(
    () => selectedId === null ? Promise.resolve(null) : getIdentityJob(selectedId), [selectedId],
  ));
  const detail = selected.data;
  const refreshSelected = selected.reload;
  const watchSelected = selectedId !== null && (!detail || active(detail));
  const [error, setError] = useState("");
  const hasActive = history.data?.some(active);
  const reload = history.reload;
  const refreshWorker = worker.reload;
  useEffect(() => {
    if (!visible) return;
    const timer = setInterval(() => {
      if (!document.hidden) {
        void reload().catch(() => {});
        void refreshWorker().catch(() => {});
        if (watchSelected) void refreshSelected().catch(() => {});
      }
    }, hasActive || watchSelected ? 5_000 : 30_000);
    return () => clearInterval(timer);
  }, [visible, hasActive, reload, refreshWorker, watchSelected, refreshSelected]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    const symbol = String(data.get("symbol") ?? "").trim().toUpperCase();
    const mic = String(data.get("mic") ?? "").trim().toUpperCase();
    const inputs = JSON.stringify([symbol, mic]);
    setBusy(true); setMessage(""); setError("");
    try {
      const job = await runPendingResearchAction("source-job", inputs, key => submitIdentityJob(symbol, mic, key));
      setMessage(`Job #${job.id} submitted.`);
      void reload().catch(() => {});
    } catch (e) { setError(e instanceof Error ? e.message : "Could not submit the lookup."); }
    finally { setBusy(false); }
  }

  async function cancel(id: number) {
    setBusy(true); setMessage(""); setError("");
    try {
      const job = await cancelIdentityJob(id);
      if (selectedId === job.id) void refreshSelected().catch(() => {});
      setMessage(`Job #${id} is ${job.status}.`);
      void reload().catch(() => {});
    } catch (e) { setError(e instanceof Error ? e.message : "Could not cancel the lookup."); }
    finally { setBusy(false); }
  }
  function open(id: number) {
    setError("");
    if (id === selectedId) void refreshSelected().catch(() => {});
    else setSelectedId(id);
  }
  return <>
    <p>Queue a public ticker lookup. The source worker can finish it after you close the page.</p>
    {worker.status === "error" ? <p role="alert">Worker status unavailable.</p> : worker.data && <p>
      {worker.data.status === "recent" ? "Worker checked in recently." : worker.data.status === "stale" ? "Worker check-in is overdue." : "The worker has not checked in."}
      {worker.data.last_seen_at && <> Last check-in {worker.data.last_seen_at}.</>}
    </p>}
    <form onSubmit={submit}>
      <fieldset disabled={busy} className="research-lab-fieldset"><legend>Public identifier</legend>
        <div className="form-grid">
          <label>Ticker to queue<input name="symbol" required maxLength={40} /></label>
          <label>Listing MIC (optional)<input name="mic" pattern="[a-zA-Z0-9]{4}" maxLength={4} /></label>
        </div>
        <button type="submit">Queue lookup</button>
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}
    <button type="button" className="secondary-button" disabled={busy || history.status === "loading"} onClick={() => {
      void reload().catch(() => {}); void refreshWorker().catch(() => {});
      if (selectedId !== null) void refreshSelected().catch(() => {});
    }}>Refresh source jobs</button>
    <form className="button-row" onSubmit={event => {
      event.preventDefault();
      void open(Number(new FormData(event.currentTarget).get("job_id")));
    }}>
      <label>Saved job number<input name="job_id" type="number" min="1" step="1" required /></label>
      <button type="submit" disabled={busy}>Open saved job</button>
    </form>
    {selectedId !== null && selected.status === "loading" && <p role="status">Loading saved job #{selectedId}…</p>}
    {selectedId !== null && selected.status === "error" && <p role="alert">Job #{selectedId} unavailable: {selected.error}</p>}
    {detail && <section aria-label="Saved source job">
      <h3>Saved job #{detail.id} · {detail.status}</h3>
      <p>{detail.request.id_value} · Processing run #{detail.processing_run_id}</p>
      {detail.result && <><p>{detail.result.candidates.length} mapping candidates · {detail.result.resolution}</p>
        <ul>{detail.result.candidates.map(candidate => <li key={candidate.figi}>{candidate.ticker} · {candidate.name} · {candidate.exchange_code} · {candidate.figi}</li>)}</ul></>}
      {active(detail) && <button type="button" disabled={busy} onClick={() => void cancel(detail.id)}>Cancel saved job</button>}
    </section>}
    {history.status === "error" ? <p role="alert">Job history unavailable: {history.error}</p>
      : history.status === "loading" && !history.data ? <p role="status">Loading source jobs…</p>
      : history.data?.length ? <ul>{history.data.map(job => <li key={job.id}>
        <strong>Job #{job.id} · {job.request.id_value} · {job.status}</strong>
        <p>Attempts {job.attempt_count} of {job.max_attempts} · Processing run #{job.processing_run_id}</p>
        {job.checkpoint_document_id && <p>Saved provider response #{job.checkpoint_document_id}</p>}
        {job.status === "retrying" && <p>Next attempt {job.next_attempt_at}</p>}
        {job.status === "running" && job.lease_expires_at && <p>Worker claim expires {job.lease_expires_at}</p>}
        {job.last_error_code && <p>Last error {job.last_error_code}</p>}
        {job.status === "succeeded" && <button type="button" className="secondary-button" disabled={busy} onClick={() => void open(job.id)}>Open result for job {job.id}</button>}
        {active(job) && <button type="button" className="secondary-button" disabled={busy} onClick={() => void cancel(job.id)}>Cancel job {job.id}</button>}
      </li>)}</ul> : <p>No queued lookups.</p>}
  </>;
}
