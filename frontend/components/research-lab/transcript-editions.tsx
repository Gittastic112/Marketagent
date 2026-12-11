"use client";

import { useCallback, useState } from "react";
import Link from "next/link";
import { collectTranscriptEditions, getTranscriptResearch, reviewTranscriptSegment, scheduleTranscriptPoll } from "@/lib/api/transcript-research";
import type { SourceAdapterResult } from "@/lib/api/adapter-actions";
import { sourceLink } from "@/lib/source-link";
import { useLatestResource } from "@/lib/use-latest-resource";
import { AdapterFailure } from "./adapter-failure";

const labels = {
  historical: "Historical result",
  management_guidance: "Management guidance",
  aspiration: "Management aspiration",
  explicit_non_guidance: "Explicitly declined guidance",
  analyst_question: "Analyst question",
  unclassified: "Unclassified",
};

export function TranscriptEditions({companyId}: {companyId:number}) {
  const [cutoff, setCutoff] = useState("");
  const research = useLatestResource(useCallback(() => getTranscriptResearch(companyId, cutoff), [companyId, cutoff]));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [notice, setNotice] = useState("");
  const [receipt, setReceipt] = useState<SourceAdapterResult | null>(null);

  async function submit(event: React.FormEvent<HTMLFormElement>, doc?:number, anchor?:string, version=0) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    setBusy(true); setError(null); setNotice(""); setReceipt(null);
    try {
      if (doc && anchor) {
        const classification = String(fields.get("classification")) as keyof typeof labels;
        await reviewTranscriptSegment(companyId, {document_id:doc, anchor, expected_version:version,
          classification, note:String(fields.get("note") ?? "").trim()});
        setNotice("Review saved for this passage and edition.");
      } else if (fields.has("schedule_days")) {
        await scheduleTranscriptPoll(companyId, {enabled:fields.get("enabled") === "on", overlap_days:Number(fields.get("schedule_days"))});
        setNotice("Transcript polling schedule saved.");
      } else {
        const date = String(fields.get("as_of"));
        const time = String(fields.get("before") ?? "");
        const result = await collectTranscriptEditions(companyId, {as_of:date, overlap_days:Number(fields.get("days")),
          replay:fields.get("replay") === "on", ...(time ? {published_before:date + "T" + time + "Z"} : {})});
        setReceipt(result);
        const selectedCutoff = date + "T" + (time || "23:59:59.999") + "Z";
        if (selectedCutoff !== cutoff) {
          setCutoff(selectedCutoff);
          return;
        }
      }
      await research.reload();
    } catch (e) {
      setError(e instanceof Error ? e : new Error("The transcript action failed."));
    } finally {
      setBusy(false);
    }
  }

  return <section aria-label="Issuer transcript editions">
    <h3>Issuer transcript editions</h3>
    <form onSubmit={event => void submit(event)}>
      <fieldset disabled={busy} className="research-lab-fieldset">
        <legend>Check for original or corrected transcripts</legend>
        <div className="form-grid">
          <label>Filing cutoff<input type="date" name="as_of" required /></label>
          <label>Publication time cutoff in UTC (optional)<input type="time" name="before" step={1} /></label>
          <label>Days to recheck<input type="number" name="days" defaultValue={30} min={1} max={3660} required /></label>
          <label><input type="checkbox" name="replay" /> Replay stored originals</label>
        </div>
        <button type="submit">Check issuer transcript filings</button>
      </fieldset>
    </form>
    <AdapterFailure error={error} />
    {notice && <p role="status">{notice}</p>}
    {receipt && <p role="status">Processing run {receipt.processing_run_id} · {receipt.status} · {receipt.created_count} added · {receipt.duplicate_count} already stored.
      {" "}<Link href="/data-health">Open processing history</Link></p>}
    {research.data && <p>{research.data.coverage}</p>}
    {cutoff && <p>Showing editions public by {cutoff}. <button type="button" disabled={busy}
      onClick={() => setCutoff("")}>Show all stored editions</button></p>}
    {research.status === "ready" && <button type="button" className="secondary-button" disabled={busy}
      onClick={() => void research.reload().catch(() => {})}>Refresh editions and reviews</button>}
    {research.data?.available && <form key={String(research.data.schedule.enabled) + "-" + research.data.schedule.overlap_days} onSubmit={event => void submit(event)}>
      <fieldset className="research-lab-fieldset" disabled={busy}>
        <legend>Local worker schedule</legend>
        <label><input type="checkbox" name="enabled" defaultChecked={research.data.schedule.enabled} /> Enable transcript polling</label>
        <label>Polling overlap in days<input type="number" name="schedule_days" min={1} max={30} defaultValue={research.data.schedule.overlap_days} required /></label>
        <button type="submit">Save transcript schedule</button>
        {research.data.schedule.next_run_at && <p>Next scheduled check {research.data.schedule.next_run_at}</p>}
      </fieldset>
    </form>}
    {research.status === "loading" ? <p role="status">Loading transcript editions…</p>
      : research.status === "error" ? <div role="alert">{research.error} <button type="button" onClick={() => void research.reload().catch(() => {})}>Retry transcript history</button></div>
      : !research.data?.calls.length ? <p>No issuer transcript editions are available for this company.</p>
      : research.data.calls.map(call => <details key={call.call_id}>
        <summary>{call.call_date} · {call.title}</summary>
        {call.editions.map(edition => {
          const url = sourceLink(edition.source_url);
          const prior = call.editions.find(e => e.document_id === edition.previous_document_id);
          return <section key={edition.document_id} aria-label={`Transcript edition ${edition.version}`}>
            <h4>Edition {edition.version}</h4>
            <p>Published {edition.published_at} · First observed {edition.observed_at}</p>
            <Link href={`/documents/${edition.document_id}/sections`}>Stored transcript #{edition.document_id}</Link>
            {url && <> · <a href={url} target="_blank" rel="noreferrer">Issuer filing {edition.accession}</a></>}
            <details><summary>Source fingerprint</summary><code>{edition.source_sha256}</code></details>
            {!!edition.removed_anchors?.length && prior && <p>Passages removed in this edition · {edition.removed_anchors.map((anchor,index) =>
              <span key={anchor}>{index > 0 && ", "}<a href={`#transcript-${prior.document_id}-${anchor}`}>Earlier passage {index+1}</a></span>)}</p>}
            {edition.segments.map(segment => {
              const review = research.data?.reviews.filter(r => r.document_id === edition.document_id && r.anchor === segment.anchor)
                .sort((a,b) => b.version - a.version)[0];
              return <details key={segment.anchor} id={`transcript-${edition.document_id}-${segment.anchor}`}>
              <summary>{segment.speaker} · {segment.section.replaceAll("_"," ")} · {segment.change}</summary>
              <p>{segment.text}</p>
              {segment.change === "corrected" && prior && <details><summary>Earlier wording</summary>
                <p>{prior.segments.find(s => s.anchor === segment.anchor)?.text ?? "Earlier wording unavailable"}</p>
                <a href={`#transcript-${prior.document_id}-${segment.anchor}`}>Open earlier passage</a>
              </details>}
              <p>Source classification · {labels[segment.classification]}</p>
              {review && <p>Reviewed as {labels[review.classification]} · Version {review.version} · {review.reviewed_at}{review.note && <> · {review.note}</>}</p>}
              <form key={review?.version ?? 0} onSubmit={event => void submit(event, edition.document_id, segment.anchor, review?.version ?? 0)}>
                <fieldset disabled={busy} className="research-lab-fieldset">
                  <legend>Review this passage</legend>
                  <label>Passage classification<select name="classification" required defaultValue={review?.classification ?? ""}>
                    <option value="" disabled>Choose a classification</option>
                    {Object.entries(labels).map(([value,label]) => <option key={value} value={value}>{label}</option>)}
                  </select></label>
                  <label>Review note (optional)<input name="note" defaultValue={review?.note ?? ""} maxLength={1000} /></label>
                  <button type="submit">Save passage review</button>
                </fieldset>
              </form>
            </details>;})}
          </section>;
        })}
      </details>)}
    {!!research.data?.comparison.length && <details><summary>Compare passages across calls</summary><ul>
      {research.data.comparison.map(pair => <li key={pair.earlier_anchor + pair.later_anchor}>{pair.topic} · {pair.basis}{" · "}
        <a href={`#transcript-${pair.earlier_document_id}-${pair.earlier_anchor}`}>Earlier passage</a>{" · "}
        <a href={`#transcript-${pair.later_document_id}-${pair.later_anchor}`}>Later passage</a>
      </li>)}
    </ul></details>}
  </section>;
}
