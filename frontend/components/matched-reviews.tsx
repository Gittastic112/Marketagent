"use client";

import { useEffect, useRef, useState } from "react";
import type { MatchBatch } from "@/lib/api/review-queue";
import { confirmCandidateSources, previewCandidateSources, type BatchPreview } from "@/lib/api/financial-review";

type Batch = MatchBatch & { groupHref: string };

export function MatchedReviews({batches, fresh}: {batches: Batch[]; fresh: string}) {
  const [preview, setPreview] = useState<BatchPreview | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);
  const active = useRef(true);
  useEffect(() => {
    active.current = true;
    return () => { active.current = false; };
  }, []);
  const total = batches.reduce((sum, row) => sum + row.count, 0);
  function refreshInbox() {
    if (window.location.pathname + window.location.search === fresh) window.location.reload();
    else window.location.replace(fresh + "#research-review-queue");
  }

  async function review(batch: Batch, confirmation?: BatchPreview) {
    if (pending.current || error) return;
    pending.current = true;
    setWorking(true);
    setPreview(null);
    const ids = batch.candidate_ids;
    const matches = (actual: number[]) => actual.length === ids.length &&
      new Set(actual).size === ids.length && ids.every(id => actual.includes(id));
    try {
      if (!confirmation) {
        const result = await previewCandidateSources(batch.company_id, batch.preview_token, ids);
        if (result.company_id !== batch.company_id || result.action !== "review_without_promotion" ||
            !matches(result.candidate_ids) || !result.samples.length ||
            result.samples.some(s => !ids.includes(s.candidate_id))) throw new Error();
        if (active.current) setPreview(result);
      } else {
        if (confirmation.company_id !== batch.company_id || !matches(confirmation.candidate_ids)) throw new Error();
        const changed = await confirmCandidateSources(batch.company_id, confirmation.fingerprint, ids);
        if (!matches(changed.map(row => row.id)) ||
            changed.some(row => row.company_id !== batch.company_id || row.review_status !== "reviewed")) throw new Error();
        // The old cursor no longer describes the inbox. Never reuse it after a write.
        if (active.current) refreshInbox();
      }
    } catch {
      if (active.current) setError(confirmation
        ? "Could not verify the result. Refresh and check In progress before retrying."
        : "Could not verify these matches. Refresh the list to check current sources.");
    } finally {
      pending.current = false;
      if (active.current) setWorking(false);
    }
  }

  return <details className="panel panel-content text-sm">
    <summary className="cursor-pointer font-medium">Review source matches by company · {total} records</summary>
    <p className="mt-2 text-muted-foreground">Across all pages of this list. Only matching annual SEC records are included.
      Conflicts, amendments and deferred groups stay separate.</p>
    {error && <p role="alert">{error} <button type="button" className="underline" onClick={refreshInbox}>Refresh list</button></p>}
    {working && <p role="status">Checking records…</p>}
    {batches.map(batch => {
      const name = batch.ticker || "Company " + batch.company_id;
      const size = batch.candidate_ids.length;
      return <div key={batch.group_id} className="space-y-2 border-t border-border py-3 mt-2">
        <div className="flex flex-wrap gap-3 items-center">
          <strong>{name}</strong>
          <a href={batch.groupHref} className="underline">Inspect all {batch.count}</a>
          <button type="button" className="secondary-button" disabled={working || !!error}
            onClick={() => void review(batch)}>Preview {size} matches for {name}</button>
        </div>
        {preview?.company_id === batch.company_id && <section aria-label={name + " review preview"} className="space-y-2">
          <p>Move {size} from Needs review to In progress. {batch.components} are supporting components.
            This changes shared review status. Promotion and saved valuations stay unchanged.</p>
          <p>Left out of this batch · {preview.remaining_matches} other matches
            {Object.entries(preview.exception_counts).map(([reason,count]) =>
              <span key={reason}> · {count} {reason}</span>)}</p>
          <p>Sample sources · checked {new Date(preview.checked_at).toISOString().slice(0,16).replace("T"," ")} UTC</p>
          <ul>{preview.samples.map(s => <li key={s.candidate_id}>
            <a className="underline" href={s.href} target="_blank" rel="noopener noreferrer">
              {s.metric} · FY {s.fiscal_year} · {s.value} {s.unit} ↗</a>
          </li>)}</ul>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="primary-button" disabled={working}
              onClick={() => void review(batch,preview)}>Confirm {size} for {name} without promotion</button>
            <button type="button" className="secondary-button" onClick={() => setPreview(null)}>Cancel</button>
          </div>
        </section>}
      </div>;
    })}
  </details>;
}
