"use client";

import { useCallback, useEffect, useId, useMemo, useState } from "react";
import Link from "next/link";
import { Panel } from "@/components/page";
import { getSourceAdapterCapabilities, getExtractionDocuments, runSourceAdapter, type SourceAction, type SourceAdapterResult, type SourceRequestByAction } from "@/lib/api/adapter-actions";
import { fetchResearchCompanies } from "@/lib/api/research-search";
import { createRequestGate } from "@/lib/latest-request";
import { useLatestResource } from "@/lib/use-latest-resource";
import { parseResearchJson, researchNumber } from "@/lib/research-lab-input";
import { continuedTableReviews } from "@/lib/financial-evidence";
import { ResearchJsonInput } from "./json-input";
import { AdapterReceipt } from "./adapter-receipt";
import { AdapterFailure } from "./adapter-failure";
import { TranscriptEditions } from "./transcript-editions";
import { VintageObservations } from "./vintage-observations";

const ACTIONS: Record<SourceAction, string> = { "sec-facts": "SEC filing facts", "india-filings": "India filing metadata", transcript: "Earnings transcript", extract: "Stored PDF extraction", "fred-vintage": "FRED vintage observations" };
type FilingPeriodType = "annual" | "quarterly" | "ytd" | "transition" | "instant";

export function SourceAdapterPanel() {
  const id = useId();
  const [action, setAction] = useState<SourceAction>("sec-facts");
  const [periodType, setPeriodType] = useState<FilingPeriodType>("annual");
  const [companyId, setCompanyId] = useState("");
  const [companyDrafts, setCompanyDrafts] = useState<Record<string, string>>({});
  const records = companyDrafts[companyId] ?? "";
  const setRecords = (value: string) => setCompanyDrafts(drafts => ({ ...drafts, [companyId]: value }));
  const [transcriptProvider, setTranscriptProvider] = useState<SourceRequestByAction["transcript"]["provider"]>("earningscall");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [result, setResult] = useState<SourceAdapterResult | null>(null);
  const selectedDocument = result?.details?.replay_document_id;
  const candidateDocumentId = result?.raw_document_ids?.length === 1 ? result.raw_document_ids[0]
    : result?.adapter === "sec_filing_period" && typeof selectedDocument === "number" && result.raw_document_ids?.includes(selectedDocument)
      ? selectedDocument : null;
  const continuations = continuedTableReviews(result?.details?.continued_tables);
  const requests = useMemo(createRequestGate, []);
  const companies = useLatestResource(useCallback(fetchResearchCompanies, []));
  const capabilities = useLatestResource(useCallback(getSourceAdapterCapabilities, []));
  useEffect(() => () => requests.invalidate(), [requests]);
  function reset() { requests.invalidate(); setError(null); setResult(null); }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (busy) return;
    const data = new FormData(event.currentTarget);
    const text = (name: string) => String(data.get(name) ?? "").trim();
    const current = requests.begin();
    setBusy(true); setError(null); setResult(null);
    try {
      let payload: SourceRequestByAction[SourceAction];
      if (action === "sec-facts") {
        const cutoff = text("as_of") ? { as_of: text("as_of") } : {};
        payload = periodType === "annual" ? { ...cutoff, max_years: researchNumber(text("max_years"), "Maximum years") }
          : { ...cutoff, filing_period: { accession: text("accession"), period_type: periodType,
              ...(periodType === "instant" ? {} : { start: text("period_start") }), end: text("period_end"),
              ...(text("replay_document_id") ? { replay_document_id: researchNumber(text("replay_document_id"), "Stored SEC document ID") } : {}) } };
      }
      else if (action === "india-filings") payload = { exchange: text("exchange") as SourceRequestByAction["india-filings"]["exchange"], records: parseResearchJson<SourceRequestByAction["india-filings"]["records"]>(records, "Filing metadata", "array") };
      else if (action === "transcript") payload = { provider: text("provider") as SourceRequestByAction["transcript"]["provider"], fiscal_year: researchNumber(text("fiscal_year"), "Fiscal year"), fiscal_quarter: researchNumber(text("fiscal_quarter"), "Fiscal quarter"), level: researchNumber(text("level"), "Transcript level"), ...(text("exchange") ? { exchange: text("exchange") } : {}) };
      else if (action === "extract") payload = { adapter: text("adapter") as SourceRequestByAction["extract"]["adapter"], pages: text("pages").split(",").map(page => researchNumber(page, "Page number")) };
      else payload = { series_id: text("series_id"), as_of: text("as_of"), observation_start: text("observation_start"), observation_end: text("observation_end"), mode: text("mode") as SourceRequestByAction["fred-vintage"]["mode"], max_pages: researchNumber(text("max_pages"), "Maximum pages"),
        ...(text("macro_document_id") ? { replay_document_id:researchNumber(text("macro_document_id"), "Stored vintage document ID") } : {}) };
      const receipt = await runSourceAdapter(action, payload, companyId ? Number(companyId) : undefined, text("document_id") ? Number(text("document_id")) : undefined);
      if (current()) setResult(receipt);
    } catch (failure) { if (current()) setError(failure instanceof Error ? failure : new Error("The source action could not complete.")); }
    finally { if (current()) setBusy(false); }
  }

  return <Panel title="Source and document adapters" collapsible>
    <p>Run a specific source action explicitly. Imported documents and financial candidates retain review gates; these actions do not approve facts or overwrite valuation assumptions. Provider credentials stay on the server.</p>
    <details><summary>Source adapter readiness</summary>
      {capabilities.status === "loading" ? <p role="status">Checking source adapters…</p> : capabilities.status === "error" ? <p role="alert">{capabilities.error}</p>
        : <ul>{capabilities.data?.map(adapter => <li key={adapter.adapter}><strong>{adapter.adapter}:</strong> {adapter.status.replaceAll("_", " ")}{adapter.dependency_version ? ` · ${adapter.dependency_version}` : ""}. {(adapter.warnings ?? []).join(" ")}</li>)}</ul>}
      <button className="secondary-button" type="button" disabled={capabilities.status === "loading"} onClick={() => void capabilities.reload().catch(() => {})}>Refresh source adapter readiness</button>
    </details>
    <div className="field"><label htmlFor={`${id}-action`}>Source action</label><select id={`${id}-action`} value={action} disabled={busy} onChange={event => { reset(); setAction(event.target.value as SourceAction); }}>
      {Object.entries(ACTIONS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></div>
    {action !== "fred-vintage" && <div className="field"><label htmlFor={`${id}-company`}>Company for source evidence</label>
      <select id={`${id}-company`} value={companyId} disabled={busy} onChange={event => { reset(); setCompanyId(event.target.value); }}><option value="">Select a tracked company</option>
        {companies.data?.data?.map(company => <option key={company.id} value={company.id}>{company.ticker} · {company.name} · {company.market}/{company.primary_exchange || company.exchange || "unknown"}</option>)}</select>
      {companies.status === "error" || companies.data?.errors.length ? <div role="alert">
        Tracked companies unavailable. <button type="button" className="secondary-button"
          onClick={() => void companies.reload().catch(() => {})}>Retry company list</button>
      </div> : null}
    </div>}
    <form key={`${action}:${companyId}`} onSubmit={submit} onChange={() => { if (!busy) reset(); }} aria-label={`${ACTIONS[action]} adapter inputs`}>
      <fieldset disabled={busy || (action !== "fred-vintage" && !companyId)} className="research-lab-fieldset">
        <legend>{ACTIONS[action]} inputs</legend>
        {action === "sec-facts" && <><div className="form-grid">
          <label>SEC reporting period<select value={periodType} onChange={event => setPeriodType(event.target.value as FilingPeriodType)}>
            <option value="annual">Annual history</option><option value="quarterly">Quarter only</option><option value="ytd">Year to date</option><option value="transition">Fiscal transition</option><option value="instant">Balance at a date</option>
          </select></label>
          <div className="field"><label htmlFor={`${id}-asof`}>As-of cutoff (optional)</label><input id={`${id}-asof`} name="as_of" type="date" /></div>
          {periodType === "annual" ? <div className="field"><label htmlFor={`${id}-years`}>Maximum years</label><input id={`${id}-years`} name="max_years" type="number" min={1} max={10} defaultValue={5} required /></div> : <>
            <label>SEC accession number<input name="accession" placeholder="0000320193-25-000057" pattern="[0-9]{10}-[0-9]{2}-[0-9]{6}" maxLength={20} required /></label>
            {periodType !== "instant" && <label>Reporting period start<input name="period_start" type="date" required /></label>}
            <label>Reporting period end<input name="period_end" type="date" required /></label>
            <label>Stored SEC document ID for offline replay (optional)<input name="replay_document_id" type="number" min={1} /></label>
          </>}</div></>}
        {action === "india-filings" && <><div className="field"><label htmlFor={`${id}-exchange`}>Metadata exchange</label><select id={`${id}-exchange`} name="exchange"><option>NSE</option><option>BSE</option></select></div>
          <ResearchJsonInput label="Official filing metadata JSON" value={records} onChange={setRecords} description="Paste official metadata for this company from the selected exchange. Draft text stays with this company while this page is open. Intake does not scrape the exchange or certify attachment contents." /></>}
        {action === "transcript" && <div className="form-grid">
          <div className="field"><label htmlFor={`${id}-provider`}>Transcript provider</label><select id={`${id}-provider`} name="provider" value={transcriptProvider} onChange={event => setTranscriptProvider(event.target.value as SourceRequestByAction["transcript"]["provider"])}><option value="earningscall">EarningsCall</option><option value="fmp">FMP</option></select></div>
          <div className="field"><label htmlFor={`${id}-year`}>Fiscal year</label><input id={`${id}-year`} name="fiscal_year" type="number" min={1990} max={2100} required /></div>
          <div className="field"><label htmlFor={`${id}-quarter`}>Fiscal quarter</label><select id={`${id}-quarter`} name="fiscal_quarter">{[1, 2, 3, 4].map(quarter => <option key={quarter}>{quarter}</option>)}</select></div>
          <div className="field"><label htmlFor={`${id}-transcript-exchange`}>Provider exchange (optional)</label><input id={`${id}-transcript-exchange`} name="exchange" maxLength={20} pattern="[A-Z0-9_.-]+" /></div>
          <div className="field"><label htmlFor={`${id}-level`}>Transcript detail level</label><select key={transcriptProvider} id={`${id}-level`} name="level">{(transcriptProvider === "fmp" ? [1] : [1, 2, 3, 4]).map(level => <option key={level}>{level}</option>)}</select>{transcriptProvider === "fmp" && <p>FMP supports detail level 1 only.</p>}</div>
        </div>}
        {action === "extract" && <><ExtractionDocumentPicker companyId={Number(companyId)} />
          <div className="form-grid"><div className="field"><label htmlFor={`${id}-extractor`}>Extraction adapter</label><select id={`${id}-extractor`} name="adapter"><option value="camelot">Camelot</option><option value="docling">Docling</option><option value="marker">Marker</option></select></div>
            <div className="field"><label htmlFor={`${id}-pages`}>Pages (comma-separated, 1-based)</label><input id={`${id}-pages`} name="pages" placeholder="1, 2, 3" required /></div></div>
          <p>At most 20 selected pages. A stored PDF asset and the configured extraction profile are required. Result text and tables remain unreviewed source candidates.</p></>}
        {action === "fred-vintage" && <div className="form-grid">
          <div className="field"><label htmlFor={`${id}-series`}>FRED series ID</label><input id={`${id}-series`} name="series_id" maxLength={80} required /></div>
          <div className="field"><label htmlFor={`${id}-vintage`}>Public-information cutoff</label><input id={`${id}-vintage`} name="as_of" type="date" required /></div>
          <div className="field"><label htmlFor={`${id}-start`}>Observation start</label><input id={`${id}-start`} name="observation_start" type="date" required /></div>
          <div className="field"><label htmlFor={`${id}-end`}>Observation end</label><input id={`${id}-end`} name="observation_end" type="date" required /></div>
          <div className="field"><label htmlFor={`${id}-mode`}>Vintage mode</label><select id={`${id}-mode`} name="mode"><option value="as_of">Latest eligible revision as of cutoff</option><option value="initial_release">Initial release</option></select></div>
          <div className="field"><label htmlFor={`${id}-maxpages`}>Maximum pages</label><input id={`${id}-maxpages`} name="max_pages" type="number" min={1} max={10} defaultValue={5} required /></div>
          <label>Stored vintage document ID for offline replay (optional)<input name="macro_document_id" type="number" min={1} /></label>
        </div>}
        <button type="submit">{busy ? "Running source action…" : action === "sec-facts" && periodType === "annual" ? "Run sec annual facts" : `Run ${ACTIONS[action].toLowerCase()}`}</button>
      </fieldset>
    </form>
    {action === "transcript" && companyId && <TranscriptEditions key={companyId} companyId={Number(companyId)} />}
    {busy && <p role="status">Waiting for the source processing receipt…</p>}
    <AdapterFailure error={error} />
    {!!continuations.length && <section aria-label="Continued table checks">
      <h3>Continued table checks</h3>
      <ul>{continuations.map((review, i) => <li key={i}>
        <strong>Page {review.page} · {review.status}</strong> {review.title}
        {review.previousPage && <> · Previous page {review.previousPage}</>}
        {review.scope && <> · {review.scope}</>} {review.unit} {review.headers.join(" / ")}
        {review.reason && <> · {review.reason}</>}
      </li>)}</ul>
    </section>}
    {result && companyId && !!result.candidate_ids?.length && <section aria-label="Source candidate review">
      <p>This receipt includes {result.candidate_ids.length} financial candidate{result.candidate_ids.length === 1 ? "" : "s"}. <Link href={`/companies/${companyId}/fundamentals`} prefetch={false}>Review company candidates</Link></p>
      {candidateDocumentId !== null && <details><summary>Inspect individual candidate evidence</summary><ul>
        {result.candidate_ids.map(candidateId => <li key={candidateId}><Link prefetch={false}
          href={`/documents/${candidateDocumentId}/${action === "extract" ? "financial-evidence" : "sections"}?candidate_id=${candidateId}`}>Inspect candidate #{candidateId}</Link></li>)}
      </ul></details>}
    </section>}
    {result?.adapter === "alfred" && <section aria-label="Economic series basis">
      <h3>Economic series basis</h3>
      {typeof result.details?.observation_status === "string" && <p>
        Observation coverage · {result.details.observation_status.replaceAll("_", " ")}
        {typeof result.details.numeric_count === "number" && <> · {result.details.numeric_count} numeric</>}
        {typeof result.details.missing_value_count === "number" && <> · {result.details.missing_value_count} missing</>}
        {result.details.pages_complete === false && <> · Incomplete page coverage</>}
      </p>}
      {typeof result.details?.latest_observation_date === "string" && <p>Latest observation {result.details.latest_observation_date}
        {typeof result.details.latest_vintage_start === "string" && <> · Vintage available {result.details.latest_vintage_start}</>}
      </p>}
      {typeof result.details?.retrieved_at === "string" && <p>Source retrieved {result.details.retrieved_at}
        {typeof result.details.replayed_at === "string" && <> · Replayed {result.details.replayed_at}</>}</p>}
      {Object.entries(result.details?.series_basis ?? {}).length ? <ul>
        {Object.entries(result.details?.series_basis ?? {}).map(([vintage, basis]) => {
          const entry = basis as { units?: string; frequency?: string; seasonal_adjustment?: string };
          return <li key={vintage}>{vintage} · {entry.units} · {entry.frequency} · {entry.seasonal_adjustment}</li>;
        })}
      </ul> : <p>Vintage units, frequency or seasonal basis are unavailable.</p>}
      {result.details?.history_scope === "as_of_day_only" && <p>The source supplied only the cutoff-day record. The revision dates are unavailable.</p>}
      <VintageObservations key={result.processing_run_id} data={result.details?.observations} pointOnly={result.details?.history_scope === "as_of_day_only"} />
    </section>}
    {result && <AdapterReceipt provider={result.adapter} runId={result.processing_run_id ?? null} observedAt={result.observed_at} status={result.status ?? "source response"}
      documents={result.raw_document_ids ?? []} warnings={result.warnings ?? []} result={{ fetched_count: result.fetched_count, created_count: result.created_count,
        duplicate_count: result.duplicate_count, candidate_ids: result.candidate_ids, details: result.adapter === "alfred"
          ? Object.fromEntries(Object.entries(result.details ?? {}).filter(([key]) => key !== "observations")) : result.details }} />}
  </Panel>;
}

function ExtractionDocumentPicker({ companyId }: { companyId: number }) {
  const id = useId();
  const documents = useLatestResource(useCallback(() => companyId ? getExtractionDocuments(companyId) : Promise.resolve({ items: [], total: 0 }), [companyId]));
  return <div className="field"><label htmlFor={id}>Stored source document</label><select id={id} name="document_id" defaultValue="" required>
    <option value="">Select a stored document with a PDF asset</option>{documents.data?.items.map(document => <option key={document.id} value={document.id}>#{document.id} · {document.title}</option>)}</select>
    {documents.status === "loading" && <p role="status">Loading company documents…</p>}
    {documents.status === "error" && <p role="alert">Documents unavailable: {documents.error}</p>}
    {documents.data && <p>Showing the latest {documents.data.items.length} of {documents.data.total} company documents. The server verifies the selected PDF asset.</p>}
  </div>;
}
