"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Clock3, RefreshCw } from "lucide-react";
import { FredRevisionCounts } from "@/components/fred-revision-counts";
import { cancelValuationSourceRefresh, fetchValuationRefreshRun, fetchValuationRefreshStatus, queueValuationSourceRefresh,
  type FilingPassageSearch, type ValuationRefreshRun } from "@/lib/api/valuation-refresh";
import { useLatestResource } from "@/lib/use-latest-resource";

export function AnnualOutlookPassages({search}: {search: FilingPassageSearch}) {
  return <details>
    <summary>Potential outlook passages ({search.passages.length})</summary>
    <p>{search.documents_scanned} of {search.documents_requested} filings searched. {search.scope}</p>
    {search.truncated && <p>The search reached its limit. Additional passages may exist.</p>}
    {search.status === "no_match" && <p>No passage met the search rules in the scanned text.</p>}
    {search.status === "not_available" && <p>Filing text was unavailable for this search.</p>}
    {search.passages.map(passage => <article key={passage.document_id + "-" + passage.start}>
      <p><strong>{passage.metric_labels.join(", ")}</strong> · Filed {passage.publication_date} · Needs review</p>
      {passage.annual_range && <p>Management’s {passage.annual_range.target_year} range as filed was
        {" "}{passage.annual_range.approximate && "approximately "}{passage.annual_range.lower.toLocaleString("en-US")} to
        {" "}{passage.annual_range.upper.toLocaleString("en-US")} {passage.annual_range.unit}.</p>}
      <blockquote>{passage.quote}</blockquote>
      <p>{/^https:\/\/(?:www\.)?sec\.gov\/Archives\//i.test(passage.href) && <><a href={passage.href}>SEC original</a> · </>}
        <a href={`/documents/${passage.document_id}/sections`}>Stored filing {passage.document_id}</a></p>
    </article>)}
  </details>;
}

export function ValuationSourceRefreshPanel({ companyId, beforeQueue, onFinished, onBusyChange, disabled = false }: {
  disabled?: boolean;
  companyId: number;
  beforeQueue: () => Promise<unknown>;
  onFinished: () => Promise<void>;
  onBusyChange: (busy: boolean) => void;
}) {
  const resource = useLatestResource(useCallback(() => fetchValuationRefreshStatus(companyId), [companyId]));
  const [run, setRun] = useState<ValuationRefreshRun | null>(null);
  const [starting, setStarting] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const alive = useRef(true);
  const resumedRunId = useRef<number | null>(null);
  const callbacks = useRef({ onFinished, onBusyChange });
  useEffect(() => { callbacks.current = { onFinished, onBusyChange }; }, [onFinished, onBusyChange]);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const pending = run?.status === "queued" || run?.status === "running";

  useEffect(() => {
    const existing = resource.data?.latest_run;
    if (run || !existing || resumedRunId.current === existing.id
      || !["queued", "running"].includes(existing.status)) return;
    // Resume observation after navigation, without submitting another job.
    // Do not repeatedly reattach a stale status snapshot after a polling error.
    resumedRunId.current = existing.id;
    setRun(existing);
    callbacks.current.onBusyChange(true);
  }, [resource.data, run]);

  useEffect(() => {
    if (!run || !pending || cancelling) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      try {
        const next = await fetchValuationRefreshRun(run.id);
        if (cancelled) return;
        if (!["queued", "running"].includes(next.status)) {
          await callbacks.current.onFinished();
          if (cancelled) return;
          callbacks.current.onBusyChange(false);
        }
        setRun(next);
      } catch (reason) {
        if (cancelled) return;
        setError(reason instanceof Error ? reason.message : "Refresh status unavailable");
        setRun(null);
        callbacks.current.onBusyChange(false);
      }
    }, run.automatic_retry_at ? Math.max(3000, Math.min(15000, Date.parse(run.automatic_retry_at) - Date.now())) : 3000);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [run, pending, cancelling]);

  async function cancelQueued() {
    if (!run || run.status !== "queued") return;
    setCancelling(true);
    setError(null);
    try {
      const next = await cancelValuationSourceRefresh(run.id);
      if (!alive.current) return;
      setRun(next);
      callbacks.current.onBusyChange(false);
    } catch (reason) {
      if (alive.current) setError(reason instanceof Error ? reason.message : "Could not cancel the queued refresh");
    } finally {
      if (alive.current) setCancelling(false);
    }
  }

  async function queue(retryRunId?: number) {
    if (disabled || starting || pending) return;
    setStarting(true);
    setError(null);
    onBusyChange(true);
    try {
      await beforeQueue();
      const next = await queueValuationSourceRefresh(companyId, retryRunId);
      if (alive.current) {
        resumedRunId.current = next.id;
        setRun(next);
        if (!["queued", "running"].includes(next.status)) {
          await onFinished();
          if (alive.current) onBusyChange(false);
        }
      }
    } catch (reason) {
      if (alive.current) {
        setError(reason instanceof Error ? reason.message : "Could not queue source refresh");
        onBusyChange(false);
      }
    } finally {
      if (alive.current) setStarting(false);
    }
  }

  const status = resource.data;
  const displayedRun = run ?? status?.latest_run;
  return (
    <section className="panel source-refresh-panel" aria-labelledby="source-refresh-title">
      <div className="section-header">
        <div>
          <h2 id="source-refresh-title">Refresh source inputs</h2>
          <p className="subtitle">Check recent SEC annual filings and amendments, tagged financial figures, FRED rates and available prices.</p>
        </div>
        <button type="button" className="secondary-button" onClick={() => queue()} disabled={disabled || starting || pending}>
          <RefreshCw size={16} aria-hidden="true" />
          {starting ? "Saving draft..." : pending ? "Refreshing in background..." : "Fetch latest source inputs"}
        </button>
      </div>
      <p>Current edits are saved first. Suggestions require review; saved valuation models and financial approvals remain unchanged.</p>
      <p className="source-refresh-schedule muted"><Clock3 size={16} aria-hidden="true" /> <span>{resource.status === "loading" ? "Checking schedule..."
        : resource.status === "error" ? "Schedule status unavailable."
        : status?.enabled ? "Weekdays at 7:00 a.m. New York time. Computer, Docker and the source-refresh service must be running."
        : "Weekday automation is off. Manual refreshes require the local source-refresh worker."}</span></p>
      {status?.enabled && !!status.schedule_gaps?.length && <p role="status">
        No scheduled run recorded for {status.schedule_gaps.join(", ")}. Checked the latest five due weekdays since the first run. Earlier settings may have differed.
      </p>}
      {status?.enabled && status.next_scheduled_at && <p>Next scheduled check {new Date(status.next_scheduled_at).toLocaleString()} (your local time).</p>}
      {displayedRun?.retry_of && <p>Retry of #{displayedRun.retry_of}. Results cover only this recovery attempt.</p>}
      {!pending && !error && !!displayedRun?.retry_steps?.length && <div>
        <p>For this company, retry {displayedRun.retry_steps.join(", ")}. Any shared rate checks apply across companies.</p>
        <button type="button" className="secondary-button" disabled={disabled || starting}
          onClick={() => queue(displayedRun.id)}>Retry incomplete steps</button>
      </div>}
      {!!displayedRun?.automatic_retries && <details>
        <summary>Automatic recovery · {displayedRun.automatic_retries} of 2 retries scheduled</summary>
        <ul>{displayedRun.recovered_attempts?.filter(s => !s.company_id || s.company_id === companyId).map((s,i) =>
          <li key={i}>{s.name} · {s.error_code.replaceAll("_"," ").toLowerCase()} {s.run_id &&
            <a className="underline" href={"/data-health?run="+s.run_id+"#run-"+s.run_id}>View attempt #{s.run_id}</a>}</li>)}</ul>
      </details>}
      {pending && run?.automatic_retry_at ? <p role="status">
        Waiting for automatic retry {run.automatic_retries} of 2 · {run.automatic_retry_steps?.join(", ") || "Other companies in this batch"}.
        {" "}Earliest retry {new Date(run.automatic_retry_at).toLocaleString()} local time. Completed sources are retained.
        Draft editing resumes after completion or cancellation.
      </p> : pending ? <p role="status">{run?.status === "queued" ? "Queued. The local source-refresh service must be running to start this request. You can cancel it to continue editing."
        : `Running. ${run?.steps.length ?? 0} source steps recorded.`} Draft editing is paused until this refresh finishes.</p> : null}
      {run?.status === "queued" ? <button type="button" className="secondary-button" onClick={cancelQueued} disabled={cancelling || starting}>
        {cancelling ? "Cancelling..." : run.company_id === null ? "Cancel queued batch for all companies" : run.automatic_retry_at ? "Cancel automatic retry" : "Cancel queued refresh"}
      </button> : null}
      {error || resource.error ? <p role="alert" className="form-error">Status unavailable: {error || resource.error}. The job may still be running; reload to check before retrying.</p> : null}
      {displayedRun && <SourceRefreshResults run={displayedRun} companyId={companyId} />}
      <div className="source-refresh-footer">
        <small>Forecast growth, margins, terminal assumptions and missing company-specific items still require analyst judgment. India statements use the existing upload/review workflow.</small>
        <a href={`/companies/${companyId}/fundamentals`}>Review extracted financial statements and source rows</a>
      </div>
    </section>
  );
}

const revisionWarning = "FRED_OBSERVATION_REVISION_REQUIRES_REVIEW";

export function SourceRefreshResults({run, companyId}: {run: ValuationRefreshRun; companyId: number}) {
  const visibleSteps = run.steps.filter(step => !step.company_id || step.company_id === companyId);
  const warnings = new Set(run.company_id === null && visibleSteps.length
    ? visibleSteps.flatMap(step => step.warnings ?? []) : run.warnings);
  const revisionSteps = visibleSteps.filter(step => step.warnings?.includes(revisionWarning));
  if (revisionSteps.length && revisionSteps.every(step =>
    step.revision_review && step.revision_review.reviewed_count > 0 && step.revision_review.pending_count === 0)) {
    warnings.delete(revisionWarning);
  }
  const runTime = run.finished_at ?? run.started_at;
  return <details className="source-refresh-results" open={!["success", "queued", "running"].includes(run.status)}>
    <summary>Last {run.company_id === null ? "scheduled batch" : "refresh"}: {run.status.replaceAll("_", " ")} · run #{run.id}</summary>
    <p className="muted"><time dateTime={runTime}>{new Date(runTime).toLocaleString()}</time>{run.company_id === null ? ". Showing this company and shared rate steps; batch status includes other companies." : ""}</p>
    <ul className="source-refresh-steps">{visibleSteps.map((step, index) => <li key={`${step.name}-${index}`}>
      <span>{step.name}{step.run_id && <> · <a href={`/data-health?run=${step.run_id}#run-${step.run_id}`}>Run #{step.run_id}</a></>}</span>
      <span className="source-refresh-state" data-state={step.status}>{step.status.replaceAll("_", " ")}</span>
      {step.fetched_count != null && <small>{step.fetched_count} found · {step.created_count ?? 0} new · {step.skipped_duplicate_count ?? 0} already stored{step.completed_text_count ? ` · ${step.completed_text_count} missing texts recovered` : ""}</small>}
      {step.revision_review && <FredRevisionCounts review={step.revision_review} />}
      {step.guidance_passages && <AnnualOutlookPassages search={step.guidance_passages} />}
    </li>)}</ul>
    {warnings.size > 0 && <ul className="source-refresh-warnings">{Array.from(warnings, warning =>
      <li key={warning}>{warning === revisionWarning ? "FRED observations require review." : warning}</li>)}</ul>}
    <a href="/data-health">View processing history in Data Health</a>
  </details>;
}
