"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FinancialReceipts } from "./financial-receipts";
import { createRequestGate } from "@/lib/latest-request";
import { useRouter } from "next/navigation";
import { ExternalLink } from "lucide-react";
import {
  FinancialExtractionCandidate,
  reviewFinancialCandidate,
  reviewFinancialCandidatePeriod,
  overrideFinancialCandidate,
  promoteFinancialCandidates,
} from "@/lib/api/financials";
import { useLatestResource } from "@/lib/use-latest-resource";
import { loadCandidateIndex, loadCandidatePage, type CandidateIndex, checkCandidateSources, confirmCandidateSources, previewCandidateSources, type BatchPreview, type SourceChecks } from "@/lib/api/financial-review";
import { verifyCandidateDetails, candidatePage, checkedCandidates, inReviewGroup } from "@/lib/candidate-review";
import { financialEvidenceClaimType, financialEvidenceHref, financialEvidenceLocatorLabel, financialOverrideNotice } from "@/lib/financial-evidence";

export function FinancialCandidateReview({
  initialCandidates,
  initialChecks = null,
  openAll = false,
  companyId,
}: {
  initialCandidates: CandidateIndex[];
  initialChecks?: SourceChecks | null;
  openAll?: boolean;
  companyId: number;
}) {
  const router = useRouter();
  const promotionNoticeKey = `financial-candidate-promotion-${companyId}`;
  const [candidates, setCandidates] = useState(initialCandidates);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editValue, setEditValue] = useState<number | "">("");
  const [editUnit, setEditUnit] = useState("");
  const [periodId, setPeriodId] = useState<number | null>(null);
  const [periodEnd, setPeriodEnd] = useState("");
  const [periodNote, setPeriodNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const gate = useMemo(createRequestGate, [companyId]);
  const busy = useRef(false);
  useEffect(() => () => gate.invalidate(), [gate]);

  const [report, setReport] = useState<SourceChecks | null>(initialChecks);
  const [selected, setSelected] = useState<number[]>([]);
  const [group, setGroup] = useState(openAll || !initialChecks?.items?.length ? "all" : "exceptions");
  const [anchor, setAnchor] = useState<number | null>(null);
  const [focusId, setFocusId] = useState<number | null>(null);
  useEffect(() => {
    function followLink() {
      const target = window.location.hash.match(/^#candidate-(\d+)$/);
      if (!target) return;
      const id = Number(target[1]);
      const position = history.state?.candidatePosition;
      const row = initialCandidates.find(candidate => candidate.id === id);
      const check = initialChecks?.items?.find(item => item.id === id);
      const returning = position?.id === id && position?.companyId === companyId && row &&
        (!position.year || String(row.fiscal_year) === position.year) && inReviewGroup(check, position.group);
      setGroup(returning ? position.group : "all");
      setYear(returning ? position.year : "");
      setAnchor(id);
      setFocusId(id);
      setPreview(null);
      setSelected([]);
    }
    followLink();
    window.addEventListener("hashchange", followLink);
    return () => window.removeEventListener("hashchange", followLink);
  }, [companyId, initialCandidates, initialChecks]);
  const [handled, setHandled] = useState<number[]>([]);
  const [year, setYear] = useState("");
  const [preview, setPreview] = useState<BatchPreview | null>(null);
  const previousRows = useRef(initialCandidates);
  const [superseded, setSuperseded] = useState(false);
  useEffect(() => {
    if (initialCandidates === previousRows.current) return;
    previousRows.current = initialCandidates;
    const unchanged = initialCandidates.length === candidates.length && initialCandidates.every((row, i) =>
      row.id === candidates[i].id && row.updated_at === candidates[i].updated_at &&
      row.review_status === candidates[i].review_status);
    if (unchanged) return;
    setSelected([]);
    setPreview(null);
    setReport(null);
    if (editingId !== null || periodId !== null || busy.current) {
      setSuperseded(true);
      setError("New evidence arrived. Your unsaved correction is still visible. Reload current candidates before writing.");
    } else {
      setCandidates(initialCandidates);
      setHandled([]);
      setSuperseded(false);
    }
  }, [initialCandidates, candidates, editingId, periodId]);
  const checks = useMemo(() => checkedCandidates(candidates, report), [candidates, report]);
  useEffect(() => {
    if (initialChecks && checkedCandidates(candidates, initialChecks)) {
      setReport(initialChecks);
      if (!initialChecks.items.length) setGroup("all");
      setSelected([]);
      setPreview(null);
    }
  }, [initialChecks, candidates]);
  const visible = useMemo(() => candidates.filter(row => (!year || String(row.fiscal_year) === year)
    && (!checks || inReviewGroup(checks.get(row.id), group)
      || (group === "exceptions" && handled.includes(row.id) && !checks.has(row.id)))), [candidates, checks, handled, year, group]);
  const page = useMemo(() => candidatePage(visible, anchor), [visible, anchor]);
  const complete = page.rows.every((row): row is FinancialExtractionCandidate => "source_text" in row)
    ? page.rows : null;
  const loader = useCallback(async () => complete ??
    verifyCandidateDetails(companyId, page.rows, await loadCandidatePage(companyId, page.rows)),
    [companyId, complete, page]);
  const details = useLatestResource(loader);
  const displayed = complete ?? details.data;
  useEffect(() => {
    if (focusId === null || !displayed) return;
    const row = document.getElementById("candidate-" + focusId);
    row?.focus({preventScroll: true});
    row?.scrollIntoView({block: "center"});
    setFocusId(null);
  }, [focusId, displayed]);
  const available = visible.filter(row => checks?.get(row.id)?.eligible).map(row => row.id);
  const chosen = available.filter(id => selected.includes(id));
  function resetSelection() { setSelected([]); setPreview(null); }

  function changeView() {
    resetSelection();
    setAnchor(null);
    if (window.location.hash.startsWith("#candidate-")) {
      history.replaceState(history.state, "", window.location.pathname + window.location.search);
    }
  }
  // Keep navigation state only. A native document load lets Back restore
  // even a fragment entry created outside the Next router.
  function rememberRow(id: number) {
    const candidatePosition = {id, companyId, group, year};
    history.replaceState({...history.state, candidatePosition}, "", "#candidate-" + id);
  }
  function movePage(id: number | null) {
    if (id === null) return;
    setAnchor(id);
    setFocusId(id);
    setPreview(null);
  }

  async function runChecks(save = false, inspect = false) {
    if (busy.current || ((save || inspect) && (!checks || !report || !chosen.length)) || (save && !preview)) return;
    busy.current = true;
    setIsSubmitting(true);
    setError(null);
    setNotice(null);
    const current = gate.begin();
    try {
      if (inspect && report) {
        const result = await previewCandidateSources(companyId, report.fingerprint, chosen);
        if (!current()) return;
        if (result.company_id !== companyId || result.action !== "review_without_promotion"
            || result.candidate_ids.length !== chosen.length || !chosen.every(id => result.candidate_ids.includes(id))) {
          throw new Error("Preview changed. Recheck the selected rows.");
        }
        setPreview(result);
        return;
      }
      if (save && preview) {
        const changed = await confirmCandidateSources(companyId, preview.fingerprint, chosen);
        if (!current()) return;
        const byId = new Map(changed.map(row => [row.id, row]));
        setCandidates(rows => rows.map(row => byId.get(row.id) ?? row));
        setReport(null);
        setNotice(changed.length + " reviewed. Promotion is a separate step.");
        router.refresh();
      } else {
        const result = await checkCandidateSources(companyId);
        if (!current()) return;
        if (!checkedCandidates(candidates, result)) throw new Error("Evidence changed. Reload the candidates.");
        setReport(result);
      }
      setGroup(save ? "all" : group); setYear(""); resetSelection();
    } catch (err) {
      if (current()) {
        setReport(null); resetSelection();
        setError(err instanceof Error ? err.message : "Source checks unavailable. Reload before retrying.");
      }
    } finally { busy.current = false; if (current()) setIsSubmitting(false); }
  }

  const unreviewedCount = candidates.filter((c) => c.review_status === "needs_review").length;
  const canPromote = candidates.some((c) => c.review_status === "reviewed" || c.review_status === "overridden");

  useEffect(() => {
    const storedNotice = window.sessionStorage.getItem(promotionNoticeKey);
    if (storedNotice) {
      setNotice(storedNotice);
      window.sessionStorage.removeItem(promotionNoticeKey);
    }
  }, [promotionNoticeKey]);

  async function handleReview(candidateId: number, status: "needs_review" | "reviewed" | "rejected") {
    if (busy.current) return;
    const candidate = candidates.find(item => item.id === candidateId);
    if (!candidate) return;
    busy.current = true; setIsSubmitting(true);
    const current = gate.begin();
    try {
      setError(null);
      const updated = await reviewFinancialCandidate(candidateId, status, candidate.updated_at);
      if (!current()) return;
      setHandled(ids => [...new Set([...ids, candidateId])]);
      setCandidates(rows => rows.map((c) => (c.id === candidateId ? updated : c)));
      router.refresh();
    } catch (err) {
      if (current()) setError(err instanceof Error ? err.message : "Failed to update status");
    } finally {busy.current = false; if (current()) setIsSubmitting(false);}
  }

  async function handleOverride(candidateId: number) {
    if (busy.current || typeof editValue !== "number" || !Number.isFinite(editValue) || !editUnit.trim()) return;
    const candidate = candidates.find(item => item.id === candidateId);
    if (!candidate) return;
    busy.current = true; setIsSubmitting(true);
    const current = gate.begin();
    try {
      setError(null);
      const updated = await overrideFinancialCandidate(candidateId, editValue, editUnit.trim(), candidate.updated_at);
      if (!current()) return;
      setCandidates(rows => rows.map((c) => (c.id === candidateId ? updated : c)));
      setHandled(ids => [...new Set([...ids, candidateId])]);
      setEditingId(null);
      setEditValue("");
      setEditUnit("");
      router.refresh();
    } catch (err) {
      if (current()) setError(err instanceof Error ? err.message : "Failed to override value");
    } finally {busy.current = false; if (current()) setIsSubmitting(false);}
  }

  async function handlePromote() {
    if (busy.current) return;
    busy.current = true;
    const current = gate.begin();
    setIsSubmitting(true);
    try {
      setError(null);
      setNotice(null);
      const result = await promoteFinancialCandidates(companyId, candidates.filter(c => c.review_status === "reviewed" || c.review_status === "overridden"));
      if (!current()) return;
      const successMessage = `Successfully promoted ${result.promoted_count} candidates.`;
      window.sessionStorage.setItem(promotionNoticeKey, successMessage);
      window.location.reload();
    } catch (err) {
      if (current()) setError(err instanceof Error ? err.message : "Failed to promote candidates");
    } finally {
      busy.current = false;
      if (current()) setIsSubmitting(false);
    }
  }

  async function savePeriod(candidate: FinancialExtractionCandidate) {
    if (busy.current || !periodEnd || periodNote.trim().length < 10) return;
    busy.current = true; setIsSubmitting(true); setError(null);
    const current = gate.begin();
    try {
      const updated = await reviewFinancialCandidatePeriod(candidate.id, periodEnd, periodNote, candidate.updated_at);
      if (!current()) return;
      setCandidates(rows => rows.map(row => row.id === updated.id ? updated : row));
      setPeriodId(null); setPeriodEnd(""); setPeriodNote("");
      setNotice("Period confirmation saved separately from the original extraction. Value review is unchanged.");
      router.refresh();
    } catch (err) {if (current()) setError(err instanceof Error ? err.message : "Period confirmation unavailable. Your entries are retained.");}
    finally {busy.current = false; if (current()) setIsSubmitting(false);}
  }

  async function reloadCandidates() {
    if (busy.current) return;
    busy.current = true; setIsSubmitting(true);
    const current = gate.begin();
    try {
      const rows = await loadCandidateIndex(companyId);
      if (!current()) return;
      if (rows.some(row => row.company_id !== companyId)) throw new Error("Candidates could not be verified for this company.");
      setSuperseded(false);
      setReport(null); resetSelection(); setCandidates(rows); setEditingId(null); setEditValue(""); setEditUnit(""); setPeriodId(null); setPeriodEnd(""); setPeriodNote(""); setError(null);
      setNotice("Current candidates loaded. Review their source, value and unit before continuing.");
      router.refresh();
    } catch (err) {if (current()) setError(err instanceof Error ? err.message : "Candidates unavailable. Retry explicitly.");}
    finally {busy.current = false; if (current()) setIsSubmitting(false);}
  }

  if (candidates.length === 0) {
    return (
      <div className="space-y-4">
        {error ? <p className="text-sm text-[var(--danger)]" role="alert">{error}</p> : null}
        {notice ? <p className="text-sm text-[var(--success)]" role="status">{notice}</p> : null}
        <p className="text-sm text-muted-foreground">
          No candidates awaiting review. Add or select a filing to extract more source entries.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {superseded && <div role="alert">{error} <button type="button" className="secondary-button"
        disabled={isSubmitting} onClick={() => void reloadCandidates()}>Reload candidates (discard unsaved correction)</button></div>}
      <fieldset disabled={isSubmitting || superseded} className="space-y-4">
      <legend className="sr-only">Review extracted financial evidence</legend>
      <FinancialReceipts companyId={companyId} key={companyId+":"+candidates.map(row => row.id+"-"+row.updated_at).join(",")} />
      {unreviewedCount > 0 && (checks && report ?
        <div className="space-y-2" aria-label="Automatic source checks">
          <p className="text-sm"><strong>{report.exception_count} for individual review</strong> · {report.matched_count} matched · {unreviewedCount} pending</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="secondary-button" aria-pressed={group === "exceptions"}
              onClick={() => {setGroup("exceptions");setHandled([]);setYear("");changeView();}}>Show exceptions</button>
            {!!report.matched_count && <button type="button" className="secondary-button" aria-pressed={group === "matches"}
              onClick={() => {setGroup("matches");setYear("");changeView();}}>Show {report.matched_count} source matches</button>}
          </div>
        </div> :
        <p className="text-sm" role="status">Current source checks unavailable. Showing all {unreviewedCount} pending values for manual review.</p>)}

      {error && !superseded ? <div role="alert" className="text-sm text-[var(--danger)]">{error} <button type="button" className="btn btn-secondary" onClick={() => void reloadCandidates()}>Reload candidates (discard unsaved correction)</button></div> : null}
      {notice ? <p className="text-sm text-[var(--success)]" role="status">{notice}</p> : null}
      <details className="text-sm text-muted-foreground"><summary className="cursor-pointer">How review and promotion work</summary><p>Promotion checks the source period and units. Qualified quarterly, year-to-date, transition and balance-date observations appear in Reviewed filing periods. Missing or conflicting period evidence stays in review.</p></details>

      <section aria-label="Review by source" className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          {!!unreviewedCount && <button type="button" className="secondary-button" disabled={editingId !== null || periodId !== null}
            onClick={() => void runChecks()}>Check retained sources</button>}
          <label>Fiscal year <select value={year} onChange={e => { setYear(e.target.value); changeView(); }}>
            <option value="">All years</option>
            {[...new Set(candidates.map(r => r.fiscal_year))].filter(Boolean).map(y => <option key={y} value={String(y)}>{y}</option>)}
          </select></label>
          {checks && <label>Review group <select value={group} onChange={e => { setGroup(e.target.value); setHandled([]); changeView(); }}>
            {Object.entries({all:"All records", exceptions:"Check individually", matches:"All source matches", statement:"Statement matches", component:"Component matches",
              recent:"Latest three years", history:"Earlier years", duplicate:"Possible repeats", amendment:"Amendments", conflict:"Conflicts", related:"Related filings"})
              .map(([key,label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>}
        </div>
        {report && checks && <>
          <p className="text-sm">Calculation · {new Date(report.checked_at).toLocaleString()} · {visible.length} in filter · {available.length} eligible.
            Checks compare retained annual SEC observations. Components cannot establish totals. Repeats and amendments require individual review.</p>
          {displayed && available.length > 0 && <div className="flex flex-wrap items-center gap-2">
            <button type="button" className="secondary-button" onClick={() => {setSelected(available.slice(0,250)); setPreview(null);}}>
              Select {Math.min(250, available.length)} {page.rows.length === visible.length ? "visible matches" : "matches across pages"}</button>
            {chosen.length > 0 && <><button type="button" className="secondary-button" onClick={resetSelection}>Clear selection</button>
              {!preview && <button type="button" className="primary-button" disabled={isSubmitting} onClick={() => void runChecks(false, true)}>Review {chosen.length} selected</button>}</>}
          </div>}
          {displayed && preview && <section className="panel panel-content text-sm space-y-2" aria-label="Review preview">
            <strong>{chosen.length} rows will move from Needs review to In progress</strong>
            <p>Matched the metric, value, unit and annual period against retained SEC evidence. Promotion is separate. Saved valuations stay unchanged.</p>
            <p>Excluded {preview.remaining_matches} unselected matches and {report.exception_count} exceptions.
              {Object.entries(preview.exception_counts).map(([kind,count]) => <span key={kind}> · {count} {kind}</span>)}</p>
            <ul>{preview.samples.map(sample => <li key={sample.candidate_id}><a className="underline" target="_blank" rel="noopener noreferrer" href={sample.href}>
              {sample.metric} · FY {sample.fiscal_year} · {sample.value} {sample.unit} · source #{sample.candidate_id} ↗</a></li>)}</ul>
            <p>Checked {new Date(preview.checked_at).toLocaleTimeString()} · expires {new Date(preview.expires_at).toLocaleTimeString()}</p>
            <button type="button" className="primary-button" disabled={isSubmitting} onClick={() => void runChecks(true)}>Confirm review of {chosen.length} without promotion</button>
          </section>}
        </>}
        {(page.previous || page.next) && <nav className="flex flex-wrap gap-2 items-center" aria-label="Candidate pages">
          <button type="button" className="secondary-button" disabled={!page.previous || editingId !== null || periodId !== null}
            onClick={() => movePage(page.previous)}>Previous candidates</button>
          <span role="status">{page.start + 1}–{page.start + page.rows.length} of {visible.length}</span>
          <button type="button" className="secondary-button" disabled={!page.next || editingId !== null || periodId !== null}
            onClick={() => movePage(page.next)}>Next candidates</button>
        </nav>}
        {!visible.length && <p>{checks && group === "exceptions" && report?.exception_count === 0 && unreviewedCount
          ? "All pending values matched retained evidence." : "No rows match these filters."}</p>}
      </section>
      {!displayed && (details.status === "error" ? <div role="alert" className="space-y-2">
        <p>{details.error}</p>
        <button type="button" className="secondary-button" onClick={() => void details.reload().catch(() => {})}>Retry this page</button>
        <button type="button" className="secondary-button" onClick={() => void reloadCandidates()}>Reload candidates</button>
      </div> : <p role="status">Loading evidence for this page…</p>)}
      {!!displayed?.length && <div className="candidate-grid" role="region" aria-label="Extracted financial candidates" tabIndex={0}>
        <div>
          <table role="table" className="min-w-full divide-y divide-border">
            <thead>
              <tr>
                <th scope="col" className="py-3.5 pl-4 pr-3 text-left text-sm font-semibold text-foreground">Metric</th>
                <th scope="col" className="px-3 py-3.5 text-left text-sm font-semibold text-foreground">Value</th>
                <th scope="col" className="px-3 py-3.5 text-left text-sm font-semibold text-foreground">Period</th>
                <th scope="col" className="px-3 py-3.5 text-left text-sm font-semibold text-foreground">Review Status</th>
                <th scope="col" className="px-3 py-3.5 text-left text-sm font-semibold text-foreground">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {displayed.map((candidate) => (
                <tr role="row" tabIndex={-1} key={candidate.id} id={"candidate-" + candidate.id}>
                  <td role="cell" className="candidate-metric py-4 pl-4 pr-3 text-sm font-medium text-foreground">
                    {checks?.get(candidate.id)?.eligible && <input type="checkbox" className="mr-2" aria-label={"Select candidate " + candidate.id}
                      checked={chosen.includes(candidate.id)} disabled={chosen.length >= 250 && !chosen.includes(candidate.id)}
                      onChange={event => {setPreview(null); setSelected(event.target.checked ? [...chosen,candidate.id] : chosen.filter(id => id !== candidate.id));}} />}
                    <strong>{candidate.metric_code.replaceAll("_", " ")}</strong>{" "}
                    <a className="underline text-xs" href={"#candidate-" + candidate.id} aria-label={"Link to candidate " + candidate.id}>#{candidate.id}</a>
                    <br />
                    {checks?.has(candidate.id) && <div className="whitespace-normal text-xs font-normal">
                      <p>{checks.get(candidate.id)?.reason}</p>
                      {checks.get(candidate.id)?.comparisons.map(other => <a onClick={() => rememberRow(candidate.id)} key={other.candidate_id} href={other.href} className="block underline">
                        Compare #{other.candidate_id} · {other.value?.toLocaleString() ?? "Unavailable"} {other.unit ?? "unit missing"} · {other.review_status ?? "status unavailable"}
                      </a>)}
                    </div>}
                    <span className="text-xs font-normal text-muted-foreground">{financialEvidenceClaimType(candidate)}</span>
                    {financialOverrideNotice(candidate) && <p className="text-xs font-normal text-[var(--warning)] dark:text-[var(--warning)]">{financialOverrideNotice(candidate)}</p>}
                    <br />
                    <span className="text-xs font-normal text-muted-foreground">From: &quot;{candidate.source_text}&quot;</span>
                    <br />
                    <span className="text-xs font-normal text-muted-foreground">
                      {financialEvidenceLocatorLabel(candidate)}
                    </span>
                    <a
                      onClick={candidate.source_locator_json?.type === "pdf_table_cell" ? undefined : () => rememberRow(candidate.id)}
                      href={financialEvidenceHref(candidate)}
                      target={candidate.source_locator_json?.type === "pdf_table_cell" ? "_blank" : undefined}
                      rel={candidate.source_locator_json?.type === "pdf_table_cell" ? "noopener noreferrer" : undefined}
                      className="candidate-evidence mt-1 inline-flex items-center gap-1 text-xs font-medium text-[var(--accent)] hover:text-[var(--accent)]"
                    >
                      Open evidence
                      <ExternalLink aria-hidden="true" size={13} />
                    </a>
                    {candidate.extraction_warnings ? (
                      <span className="mt-1 block text-xs font-normal text-[var(--warning)]">
                        {candidate.extraction_warnings.split(";").join(" / ")}
                      </span>
                    ) : null}
                  </td>
                  <td role="cell" className="candidate-value px-3 py-4 text-sm text-foreground">
                    {editingId === candidate.id ? (
                      <div className="flex flex-wrap items-center gap-2">
                        <input
                          type="number"
                          step="any"
                          aria-label="Corrected value"
                          value={editValue}
                          onChange={(e) => setEditValue(e.target.value === "" ? "" : Number(e.target.value))}
                          className="block w-24 rounded-md border-0 py-1.5 text-foreground shadow-sm ring-1 ring-inset ring-border placeholder:text-muted-foreground focus:ring-2 focus:ring-inset focus:ring-[var(--accent)] sm:text-sm sm:leading-6"
                        />
                        <input
                          type="text"
                          aria-label="Reporting unit"
                          placeholder="e.g. INR crore"
                          value={editUnit}
                          onChange={(e) => setEditUnit(e.target.value)}
                          className="block w-32 rounded-md border-0 py-1.5 text-foreground shadow-sm ring-1 ring-inset ring-border placeholder:text-muted-foreground focus:ring-2 focus:ring-inset focus:ring-[var(--accent)] sm:text-sm sm:leading-6"
                        />
                        <button
                          onClick={() => handleOverride(candidate.id)}
                          disabled={typeof editValue !== "number" || !Number.isFinite(editValue) || !editUnit.trim()}
                          className="text-xs font-medium text-[var(--accent)] hover:text-[var(--accent)]"
                        >
                          Save
                        </button>
                        <button
                          onClick={() => {
                            setEditingId(null);
                            setEditValue("");
                            setEditUnit("");
                          }}
                          className="text-xs font-medium text-muted-foreground hover:text-muted-foreground"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <span>
                        {candidate.value.toLocaleString()} {candidate.unit || "unit missing"}
                      </span>
                    )}
                  </td>
                  <td role="cell" className="candidate-period px-3 py-4 text-sm text-muted-foreground">
                    <div>FY {candidate.fiscal_year ?? "unknown"} · {candidate.period_type || "Unknown basis"}</div>
                    <div>{typeof candidate.source_locator_json?.end === "string" ? `Ends ${candidate.source_locator_json.end}` : "Source extraction has no end date"}</div>
                    {typeof candidate.source_locator_json?.start === "string" && <div>Starts {candidate.source_locator_json.start}</div>}
                    {typeof candidate.source_locator_json?.accession === "string" && <div>
                      {[candidate.source_locator_json.form, candidate.source_locator_json.accession,
                        candidate.source_locator_json.filed, candidate.source_locator_json.accounting_basis,
                        candidate.source_locator_json.consolidation_scope].filter(v => typeof v === "string").join(" · ")}
                    </div>}
                    {(() => {
                      const review = candidate.source_locator_json?.period_review;
                      return review && typeof review === "object" && "end" in review && typeof review.end === "string" ?
                        <div>User Assumption · Confirmed end {review.end}{"source_note" in review && typeof review.source_note === "string" && <div>{review.source_note}</div>}</div> : null;
                    })()}
                    {candidate.period_type === "annual" && candidate.fiscal_year !== null && !candidate.source_locator_json?.end && (
                      periodId === candidate.id ? <div style={{minWidth: "13rem"}}>
                        <label htmlFor={`period-end-${candidate.id}`}>Exact period end</label>
                        <input id={`period-end-${candidate.id}`} type="date" value={periodEnd} onChange={event => setPeriodEnd(event.target.value)} />
                        <label htmlFor={`period-note-${candidate.id}`}>Source location and explanation</label>
                        <textarea id={`period-note-${candidate.id}`} value={periodNote} onChange={event => setPeriodNote(event.target.value)} maxLength={1000} />
                        <p>Use the exact date from the source. Do not infer December 31 from the fiscal year.</p>
                        <button type="button" onClick={() => void savePeriod(candidate)} disabled={!periodEnd || periodNote.trim().length < 10}>Save period confirmation</button>
                        <button type="button" onClick={() => setPeriodId(null)}>Cancel period confirmation</button>
                      </div> : <button type="button" onClick={() => {
                        const review = candidate.source_locator_json?.period_review;
                        setPeriodId(candidate.id);
                        setPeriodEnd(review && typeof review === "object" && "end" in review && typeof review.end === "string" ? review.end : "");
                        setPeriodNote(review && typeof review === "object" && "source_note" in review && typeof review.source_note === "string" ? review.source_note : "");
                      }}>{candidate.source_locator_json?.period_review ? "Edit period confirmation" : "Confirm period end"}</button>
                    )}
                  </td>
                  <td role="cell" className="candidate-status px-3 py-4 text-sm">
                    <span
                      className={`inline-flex items-center rounded-md px-2 py-1 text-xs font-medium ring-1 ring-inset ${
                        candidate.review_status === "reviewed" || candidate.review_status === "overridden"
                          ? "bg-[var(--success-bg)] text-[var(--success)] ring-[var(--success)]/20"
                          : candidate.review_status === "rejected"
                          ? "bg-[var(--danger-bg)] text-[var(--danger)] ring-[var(--danger)]/10"
                          : "bg-yellow-50 text-yellow-800 ring-yellow-600/20"
                      }`}
                    >
                      {candidate.review_status.replaceAll("_", " ")}
                    </span>
                  </td>
                  <td role="cell" className="candidate-actions px-3 py-4 text-sm text-muted-foreground">
                    {candidate.review_status === "needs_review" && editingId !== candidate.id && (
                      <div className="flex gap-3">
                        <button
                          onClick={() => {
                            if (!candidate.unit) {
                              setEditingId(candidate.id);
                              setEditValue(candidate.value);
                              setEditUnit("");
                              return;
                            }
                            void handleReview(candidate.id, "reviewed");
                          }}
                          className="text-[var(--success)] hover:text-[var(--success)] font-medium"
                        >
                          {candidate.unit ? "Accept" : "Add unit"}
                        </button>
                        <button
                          onClick={() => handleReview(candidate.id, "rejected")}
                          className="text-[var(--danger)] hover:text-[var(--danger)] font-medium"
                        >
                          Reject
                        </button>
                        <button
                          onClick={() => {
                            setEditingId(candidate.id);
                            setEditValue(candidate.value);
                            setEditUnit(candidate.unit || "");
                          }}
                          className="text-[var(--accent)] hover:text-[var(--accent)] font-medium"
                        >
                          Override
                        </button>
                      </div>
                    )}
                    {["reviewed", "overridden", "rejected"].includes(candidate.review_status) && editingId !== candidate.id && (
                       <div className="flex gap-3">
                         <button
                           onClick={() => handleReview(candidate.id, "needs_review")}
                           className="text-muted-foreground hover:text-foreground font-medium"
                         >
                           Undo
                         </button>
                       </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>}

      <div className="flex justify-end border-t border-border pt-4">
        <button
          type="button"
          disabled={!canPromote || isSubmitting || !displayed}
          onClick={handlePromote}
          className={`rounded-md bg-[var(--accent)] px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-[var(--accent)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--accent)] ${
            (!canPromote || isSubmitting) ? "opacity-50 cursor-not-allowed" : ""
          }`}
        >
          {isSubmitting ? "Saving review..." : "Promote Reviewed Candidates"}
        </button>
      </div>
      </fieldset>
    </div>
  );
}
