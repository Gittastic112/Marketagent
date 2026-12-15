"use client";

import { useEffect, useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { saveReviewActivity, type ReviewContext } from "@/lib/api/review-queue";

export function ReviewActivity({context, id, deferred, fresh, next}: {
  context: ReviewContext; id: string; deferred: boolean; fresh: string; next?: string;
}) {
  const router = useRouter();
  const [working, setWorking] = useState(false);
  const [refreshing, transition] = useTransition();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [open, setOpen] = useState(false);
  const lock = useRef(false);
  const anchor = "decision-" + id;
  const disabled = working || refreshing;
  useEffect(() => {
    const row = document.getElementById(anchor);
    if (!row) return;
    const key = "research-return-focus";
    const remember = (event: MouseEvent) => {
      if (event.target instanceof Element && event.target.closest("a[href]")) {
        try { sessionStorage.setItem(key, context.cursor + anchor); } catch { /* optional focus restoration */ }
      }
    };
    row.addEventListener("click", remember);
    try {
      if (sessionStorage.getItem(key) === context.cursor + anchor) {
        sessionStorage.removeItem(key);
        row.focus();
      }
    } catch { /* storage disabled */ }
    return () => row.removeEventListener("click", remember);
  }, [anchor, context.cursor]);

  async function record(action: "position" | "resume" | "defer", form?: FormData) {
    if (lock.current || disabled) return;
    lock.current = true;
    setWorking(true);
    setError("");
    setNotice("");
    try {
      await saveReviewActivity({...context, group_id: id, action,
        ...(form ? {reason: String(form.get("reason")).trim(), hours: Number(form.get("hours"))} : {})});
      setOpen(false);
      setNotice(action === "position" ? "Position saved" : action === "resume" ? "Deferral removed" : "Deferral saved");
      transition(() => {
        if (action !== "position") router.replace(fresh + "#research-review-queue", {scroll:false});
        router.refresh();
      });
      document.getElementById(anchor)?.focus({preventScroll:true});
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not verify the saved state. Refresh before retrying.");
    } finally {
      lock.current = false;
      setWorking(false);
    }
  }

  return <div className="inbox-controls">
    <button type="button" disabled={disabled} onClick={() => void record("position")}>Save position</button>
    {next && <a href={next}>Next item</a>}
    {deferred ? <button type="button" disabled={disabled} onClick={() => void record("resume")}>Resume now</button>
      : <button type="button" aria-expanded={open} disabled={disabled} onClick={() => setOpen(!open)}>Defer</button>}
    {open && !deferred && <form onSubmit={event => {event.preventDefault(); void record("defer", new FormData(event.currentTarget));}}>
      <label>Reason <input name="reason" maxLength={240} required pattern=".*\S.*" /></label>
      <label>For <select name="hours" defaultValue="24">{[1,4,24,72,168].map(n => <option key={n} value={n}>{n} hours</option>)}</select></label>
      <button type="submit" disabled={disabled}>Save deferral</button>
    </form>}
    <span role="status">{disabled ? "Saving…" : notice}</span>
    {error && <span role="alert">{error} <a href={fresh + "#research-review-queue"}>Refresh list</a></span>}
  </div>;
}
