import assert from "node:assert/strict";
import { readFileSync, existsSync, statSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import { createElement } from "react";
import { renderToReadableStream, renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";
import { errorResponse, type ApiResponse } from "../lib/api/contract.ts";
import type { DashboardOverview } from "../lib/api/health.ts";
import type { PortfolioSnapshot } from "../lib/api/portfolio.ts";

const root = fileURLToPath(new URL("../", import.meta.url));
const nativeRequire = createRequire(import.meta.url);
function success(data: unknown): ApiResponse<unknown> {
  return {data, meta: {status: "success", source: "internal", is_stale: false, last_updated: null,
    warnings: [], confidence: "unknown", processing_time_ms: null}, errors: []};
}

// Render actual page output with only the request boundary replaced. This
// exercises successful-empty versus failed-envelope behavior, not source text.
async function pageHtml(relative: string, responseFor: (url: string) => ApiResponse<unknown> & {httpStatus?: number},
  component?: {exportName: string; props: Record<string, unknown>},
  searchParams: Record<string, string | string[]> = {tab: "series"}, asyncChildren = false) {
  const cache = new Map<string, any>();
  function load(relative: string): any {
    const candidate = path.resolve(root, relative);
    const file = [candidate, `${candidate}.tsx`, `${candidate}.ts`, `${candidate}/index.ts`, `${candidate}/index.tsx`]
      .find(file => existsSync(file) && statSync(file).isFile())!;
    if (cache.has(file)) return cache.get(file);
    const module = {exports: {} as any};
    cache.set(file, module.exports);
    const code = ts.transpileModule(readFileSync(file, "utf8"), {compilerOptions: {
      module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true,
    }}).outputText;
    const require = (name: string): any => {
      if (name === "server-only") return {};
      if (name === "@/lib/server-api") return {serverFetchApiResponse: async (url: string) => responseFor(url),
        serverPostApiResponse: async (url: string) => responseFor(url),
        serverFetchApi: async (url: string) => {
          const response = responseFor(url);
          if (response.errors.length || response.meta.status !== "success") {
            throw new (load("lib/api/contract").ApiError)(response.errors[0]?.message || "Request failed", response.httpStatus || 503);
          }
          return response.data;
        }};
      if (name === "@/app/actions") return new Proxy({}, {get: () => async () => undefined});
      if (name === "next/link") return {__esModule: true, default: ({href, children}: any) => createElement("a", {href}, children)};
      if (name === "next/navigation") return {notFound: () => {throw new Error("Not found");},
        useRouter: () => ({refresh() {}, push() {}, replace() {}}), useSearchParams: () => new URLSearchParams(), usePathname: () => "/test"};
      if (name === "@/components/providers/data-health-updater") return {DataHealthUpdater: () => null};
      return name.startsWith("@/") ? load(name.slice(2)) : name.startsWith(".") ? load(path.resolve(path.dirname(file), name)) : nativeRequire(name);
    };
    new Function("require", "module", "exports", code)(require, module, module.exports);
    return module.exports;
  }
  const page = component
    ? createElement(load(relative)[component.exportName], component.props)
    : await load(relative).default({params: Promise.resolve({id: "7"}), searchParams: Promise.resolve(searchParams)});
  if (asyncChildren) {
    const stream = await renderToReadableStream(page);
    await stream.allReady;
    return new Response(stream).text();
  }
  return renderToStaticMarkup(page);
}

const company = {id: 7, name: "Mock Data company", ticker: "MOCK", market: "US"};
const emptyQueue = {captured_at: "2026-11-12T12:00:00Z", portfolio_id: null, items: [], counts: {}, total: 0, returned: 0,
  limit: 50, truncated: false, basis: "Mock Data scoped research", limitations: []};

test("the earnings monitor separates historical automatic repeats from current evidence", async () => {
  const cutoff = "2026-12-15T12:05:00Z";
  const coverage = {state: "checked_unchanged", reason: "Mock Data results", expected: null};
  const verdict = {verdict: "insufficient_evidence", reason: "No rule", passages: []};
  const original = {id: 1, cutoff, coverage, verdict, events: [], unread: [], unresolved: []};
  const holding = {id: 7, ticker: "MOCK", coverage, holdings: [], automation: {mode: "off", version: 0},
    events: [], unread: [], unresolved: [], verdict, history: [], draft_id: 1,
    drafts: [{...original, repeats: [{...original, id: 4}]}],
    timeline: [{id: 3, same_fields_as: 2, url: "", figures: {}, seen: cutoff, form: "10-Q", kind: "formal"}]};
  const html = await pageHtml("components/earnings-monitor", () => success([]), {
    exportName: "EarningsMonitor", props: {report: {companies: [holding], as_of: cutoff, scheduled: false}},
  });
  assert.match(html, /Saved earnings drafts · 1/);
  assert.match(html, /<details[^>]*><summary[^>]*>Repeated automatic drafts · 1<\/summary>/);
  assert.match(html, /#4 ·/);
  assert.match(html, /Tracked fields match receipt #2/);
  assert.match(html, /<button[^>]*disabled=""[^>]*>Saved draft #1<\/button>/);
});

test("SEC fetch stays disabled when every company is ineligible", async () => {
  const companies = [
    {...company, active: true, cik: null},
    {...company, id: 8, ticker: "INACTIVE", active: false, cik: "1234"},
    {...company, id: 9, ticker: "INDIA", market: "IN", active: true, cik: "5678"},
  ];
  const html = await pageHtml("app/data/page", url => success(url === "/companies" ? companies : []));
  assert.match(html, /<select(?=[^>]*\bid="sec-fetch-company-id")(?=[^>]*\bdisabled="")[^>]*><option value="">Select company with CIK<\/option><\/select>/);
  assert.match(html, /<button[^>]*disabled=""[^>]*>Fetch recent SEC filings<\/button>/);
});

test("company thesis selects the requested owned note and exposes supplemental notes", async () => {
  const notes = [1, 2].map(id => ({id, company_id: 7, title: `Mock Data note ${id}`, thesis_text: `Only note ${id} body`,
    status: "active", updated_at: `2026-11-${10 + id}T12:00:00Z`, assumptions: [], changes: []}));
  const html = await pageHtml("app/companies/[id]/thesis/page", url => success(url.startsWith("/thesis-notes") ? notes : company), undefined, {note_id: "1"});
  assert.match(html, /Only note 1 body/); assert.doesNotMatch(html, /Only note 2 body/);
  assert.match(html, /Other notes for this company/); assert.match(html, /href="\/thesis-notes\/1"/);
  const missing = await pageHtml("app/companies/[id]/thesis/page", url => success(url.startsWith("/thesis-notes") ? notes : company), undefined, {note_id: "999"});
  assert.match(missing, /That note is unavailable/); assert.doesNotMatch(missing, /Only note [12] body/);
});

test("review queue distinguishes errors, empty coverage and bounded counts", async () => {
  const empty = {captured_at: "2026-11-12T12:00:00Z", portfolio_id: null, items: [], counts: {}, total: 0, returned: 0,
    limit: 50, truncated: false, basis: "Mock Data scoped research", limitations: ["Not complete financial coverage"]};
  const html = await pageHtml("components/review-queue", () => success(null), {exportName: "ResearchReviewQueue", props: {report: empty}});
  assert.match(html, /No matching items/); assert.match(html, /does not establish complete/);
  const failure = await pageHtml("components/review-queue", () => success(null), {exportName: "ResearchReviewQueue", props: {report: null}});
  assert.match(failure, /could not be loaded/); assert.doesNotMatch(failure, /No matching items/);
});

test("dated financial review shows source gaps without inventing amounts", async () => {
  const html = await pageHtml("components/dated-financial-inputs", () => success(null), {
    exportName: "DatedFinancialInputs", props: {valuationDate: "2026-11-12", knowledge: "available_by_date", track: "operating", report: {
      company_id: 7, valuation_date: "2026-11-12", knowledge: "available_by_date", track: "operating", truncated: false, limitations: [],
      rows: [{metric: "debt", label: "Debt", status: "conflict", selected_revision_id: null, original_value: null, original_unit: null,
        normalized_value: null, normalized_unit: null, conversion: null, claim_type: null, effective_at: "2025-12-31", sources: [], limitations: ["Resolve competing source scope"]}]
    }}
  });
  assert.match(html, /2026-11-12/); assert.match(html, /Resolve source conflict/); assert.match(html, /Not selected/);
});

test("opening an empty draft only reads and offers an explicit create action", async () => {
  const reads: string[] = [];
  const html = await pageHtml("app/companies/[id]/valuation/draft/page", url => {
    reads.push(url);
    return success(url.endsWith("/current") ? null : company);
  });
  assert.deepEqual(reads, ["/companies/7", "/companies/7/valuation-drafts/current"]);
  assert.match(html, /No active draft/);
  assert.match(html, />Create draft<\/button>/);
  const unavailable = await pageHtml("app/companies/[id]/valuation/draft/page", url =>
    url.endsWith("/current") ? errorResponse("OFFLINE", "Draft unavailable") : success(company));
  assert.match(unavailable, /Saved drafts could not be loaded/);
  assert.doesNotMatch(unavailable, /No active draft|>Create draft<\/button>/);
});

test("opening filings reads source settings without requesting provider work", async () => {
  const reads: string[] = [];
  const html = await pageHtml("app/companies/[id]/filings/page", url => {
    reads.push(url);
    return success(url.includes("/discover") ? {company_id: 7, provider_name: "Mock Data provider", mode: "automated",
      manual_required: false, discovery_status: "not_requested", checked_at: null, filings: [], next_action: "Check explicitly."} :
      url.endsWith("/filings") ? [] : company);
  });
  assert.equal(reads.length, 3);
  assert.match(html, />Check for filings<\/button>/);
  assert.match(html, /No provider check has been requested/);
  assert.doesNotMatch(html, /No filing candidates returned/);
});

test("manual period confirmation stays separate from extracted evidence and value review", async () => {
  const html = await pageHtml("components/financial-candidate-review", () => success(null), {
    exportName: "FinancialCandidateReview", props: {companyId: 7, initialCandidates: [{id: 1, company_id: 7,
      raw_document_id: 8, metric_code: "revenue", fiscal_year: 2025, period_type: "annual", value: 123,
      unit: "USD million", review_status: "needs_review", source_text: "Mock Data source", source_locator_json: {
        period_review: {end: "2025-09-30", source_note: "Mock Data source page 2"}}}]},
  });
  assert.match(html, /Source extraction has no end date/);
  assert.match(html, /User Assumption · Confirmed end 2025-09-30/);
  assert.match(html, /Mock Data source page 2/);
  assert.match(html, /Edit period confirmation/);
  assert.match(html, /needs review/);
});

test("research shows newest ingestion first, keeps source dates separate and links evidence", async () => {
  const documents = [
    {id: 1, title: "Older ingestion", document_type: "sec_filing_metadata", ingested_at: "2026-11-01T12:00:00Z", published_at: "2026-10-30"},
    {id: 2, title: "Newly imported historical filing", document_type: "sec_filing_metadata", ingested_at: "2026-11-12T12:00:00Z", published_at: "2024-02-01"},
  ];
  const html = await pageHtml("app/research/page", url => success(url.includes("raw-documents") ? documents : []));
  assert.ok(html.indexOf("Newly imported historical filing") < html.indexOf("Older ingestion"));
  assert.match(html, /Latest additions to the local library/);
  assert.match(html, /href="\/documents\/2\/sections"/);
  assert.match(html, /SEC filing metadata/);
  assert.doesNotMatch(html, /sec_filing_metadata/);
  assert.equal(documents[0].id, 1, "sorting must not mutate the response");
});

test("narratives show impact on the 100-point scale and preserve an unknown score", async () => {
  const html = await pageHtml("app/narratives/page", url => success(
    url === "/narrative-clusters" ? [{id: 1, name: "Mock Data narrative", created_at: "2026-11-09"}] :
    url === "/narrative-mentions" ? [{id: 1, cluster_id: 1, event_id: 1, created_at: "2026-11-09"}, {id: 2, cluster_id: 1, event_id: 2, created_at: "2026-11-09"}] :
    url === "/events" ? [{id: 1, title: "Known impact", event_type: "earnings_review", impact_score: 75}, {id: 2, title: "Unknown impact", event_type: "earnings_review", impact_score: null}] : []));
  assert.match(html, /Impact: 75\/100/);
  assert.match(html, /Impact not scored/);
  assert.match(html, /href="\/events\/1\/evidence-resolution"/);
  assert.doesNotMatch(html, /75\/10(?:<|\s)|null\/|earnings_review/);
});

test("event timeline resolves company identity and never presents an absent score as zero", async () => {
  const html = await pageHtml("components/events-timeline", () => success(null), {
    exportName: "EventsTimeline", props: {events: [{id: 1, company_id: 7, title: "Mock Data event", event_type: "earnings_review", information_speed: "fast", priority_score: null}], companies: [company]},
  });
  assert.match(html, /href="\/companies\/7"[^>]*>MOCK<\/a>/);
  assert.match(html, /Not scored/);
  assert.doesNotMatch(html, /earnings_review/);
});

test("document library shows company and source names while retaining the complete hash", async () => {
  const html = await pageHtml("app/documents/page", url => success(
    url === "/companies" ? [company] : url === "/sources" ? [{id: 2, name: "Mock Data source"}] :
    {items: [{id: 1, company_id: 7, source_id: 2, title: "Mock Data document", document_type: "xbrl_facts", content_hash: "complete-original-hash"}], total: 1, offset: 0, limit: 30}));
  assert.match(html, /href="\/companies\/7"[^>]*>MOCK<\/a>/);
  assert.match(html, /Mock Data source/);
  assert.match(html, /View hash/);
  assert.match(html, /complete-original-hash/);
});

test("an event search link selects that record and provides a route back to all events", async () => {
  const html = await pageHtml("app/events/page", url => success(url === "/events" ? [
    {id: 1, title: "Other event", event_type: "filing", credibility_score: null},
    {id: 2, title: "Selected event title", event_type: "filing", credibility_score: null},
  ] : []), undefined, {event_id: "2"});
  assert.match(html, /Selected event/);
  assert.match(html, /href="\/events\/2\/evidence-resolution"/);
  assert.doesNotMatch(html, /href="\/events\/1\/evidence-resolution"/);
  assert.match(html, /View all events/);
});

test("financial review plan renders source actions and keeps absent evidence distinct", async () => {
  const report = {company_id: 7, basis: "Mock Data review", source_document_count: 1, generated_at: "2026-11-07T12:00:00Z", actions: [],
    periods: [{year: 2025, currency: "USD", report_date: null, source_linked_count: 1, checklist_count: 2, notes: [], fields: [
      {metric: "debt", label: "Debt", status: "recorded_with_source", action: "Inspect exact evidence", candidate_count: 1,
        source_links: [{candidate_id: 4, document_id: 3, href: "/documents/3/sections"}]},
      {metric: "cash", label: "Cash", status: "missing", action: "An absent disclosure is not zero", candidate_count: 0, source_links: []},
    ]}], limitations: []};
  const html = await pageHtml("components/financial-review-plan", () => success(null), {
    exportName: "FinancialReviewPlanPanel", props: {report, track: "operating", year: "2025"},
  });
  assert.match(html, /1 of 2 checklist items linked/);
  assert.match(html, /Source linked/); assert.match(html, /Find disclosure/);
  assert.match(html, /<th scope="row">/); assert.match(html, /<th scope="col">Input<\/th>/);
  assert.match(html, /href="\/documents\/3\/sections"/);
  assert.match(html, /Bank \/ financial-services equity/);
  assert.doesNotMatch(html, /NaN|undefined|100% complete/);
});

test("a changed filing puts the exact new source ahead of the recorded amount and component disclosures", async () => {
  const old = {candidate_id: 1, document_id: 10, href: "/documents/10/sections?candidate_id=1", metric: "debt", value: 10, unit: "USD"};
  const next = {...old, candidate_id: 2, document_id: 11, href: "/documents/11/sections?candidate_id=2", value: 11};
  const report = {company_id: 7, basis: "Mock Data", source_document_count: 2, generated_at: "2026-12-06", actions: [], limitations: [],
    periods: [{year: 2025, currency: "USD", source_linked_count: 1, checklist_count: 1, notes: [], fields: [
      {metric: "debt", label: "Debt", status: "candidate_review", action: "Review amendment", candidate_count: 2,
        source_links: [next, old], recorded_source: old, component_count: 1, component_sources: [{...next, metric: "commercial_paper"}]},
    ]}]};
  const html = await pageHtml("components/financial-review-plan", () => success(null), {
    exportName: "FinancialReviewPlanPanel", props: {report, track: "operating", year: "2025"},
  });
  assert.match(html, /New evidence for recorded inputs/);
  assert.match(html, /href="\/documents\/11\/sections\?candidate_id=2"[^>]*>Open new candidate/);
  assert.match(html, /Recorded basis/);
  assert.match(html, /Supporting disclosures/);
  assert.match(html, /q=borrowings&amp;type=document&amp;company_id=7/);
});

test("financial keyword search stays on the issuer and rejects an invalid scope", async () => {
  const calls: string[] = [];
  const read = (url: string) => { calls.push(url); return success([]); };
  const html = await pageHtml("app/search/page", read, undefined, {q: "working capital", type: "document", company_id: "7"});
  assert.deepEqual(calls, ["/search/evidence?q=working%20capital&type=document&company_id=7"]);
  assert.match(html, /name="company_id" value="7"/);
  const bad = await pageHtml("app/search/page", read, undefined, {q: "working capital", company_id: "-1"});
  assert.match(bad, /company filter is invalid/);
  assert.equal(calls.length, 1);
});

test("duplicate evidence search fields reject ambiguous scope before requesting results", async () => {
  const inputs: Record<string, string | string[]>[] = [
    {q: ["cash", "debt"]},
    {mode: "passages", q: "cash", company_id: ["1", "2"]},
    {mode: "passages", passage: ["first", "second"]},
  ];
  for (const params of inputs) {
    const html = await pageHtml("app/search/page", () => assert.fail("Ambiguous search reached the API"),
      undefined, params, true);
    assert.match(html, /appears more than once/);
  }
});

test("passage cutoff inputs preserve offset instants and precision when a search is resubmitted", async () => {
  const calls: URLSearchParams[] = [];
  const read = (url: string) => {
    if (url === "/companies/choices") return success([{id:2, name:"Mock Data test", ticker:"ABC", primary_exchange:"NASDAQ"}]);
    calls.push(new URL(url, "http://local.invalid").searchParams);
    return success({ranking_method: "Mock Data", results: []});
  };
  const params = {mode: "passages", q: "cash", published_before: "2026-12-07T21:30:04.125-05:00",
    known_at: "2026-12-08T03:00:01.123456Z"};
  const html = await pageHtml("app/search/page", read, undefined, params, true);
  assert.match(html.replaceAll("<!-- -->",""), /ABC · Mock Data test · NASDAQ/);
  assert.match(html, /type="datetime-local"[^>]*name="published_before"[^>]*value="2026-12-08T02:30:04.125"/);
  assert.match(html, /type="text"[^>]*name="known_at"[^>]*value="2026-12-08T03:00:01.123456Z"/);
  const submitted = Object.fromEntries(["published_before", "known_at"].map(name =>
    [name, html.match(new RegExp('name="' + name + '"[^>]*value="([^"]+)"'))![1]]));
  await pageHtml("app/search/page", read, undefined, {...params, ...submitted}, true);
  assert.equal(calls.length, 2);
  assert.equal(calls[1].get("published_before"), "2026-12-08T02:30:04.125Z");
  assert.equal(calls[1].get("known_at"), params.known_at);
});

test("portfolio tables distinguish dated price evidence from unverified and absent dates", async () => {
  const day = "2026-12-10";
  const evidence = [
    {ticker: "STORED", market_price_as_of: day, market_price_date_basis: "stored_date_only", label: "Stored date only. Market time unverified."},
    {ticker: "LEGACY", market_price_as_of: day, label: "Date basis unavailable. Market time unverified."},
    {ticker: "DAILY", market_price_as_of: day, market_price_date_basis: "daily_observation", label: "Daily price observation."},
    {ticker: "TIMED", market_price_as_of: day, market_price_date_basis: "provider_timestamp", label: "Provider timestamp available."},
    {ticker: "UNDATED", market_price_as_of: null, label: null},
  ];
  const rows = evidence.map(({label, ...row}, i) => ({...row, id: i + 1, holding_id: i + 1, company_id: null,
    portfolio_id: 7, quantity: 1, average_cost: 2, currency: "USD", market_price: row.market_price_as_of ? 3 : null}));
  const valuation = {portfolio_id: 7, base_currency: "USD", holdings: rows};
  const listing = await pageHtml("app/portfolio/page", url => success(url === "/portfolios" ? [{id: 7, name: "Mock Data", base_currency: "USD"}]
    : url === "/portfolio-holdings" ? rows : url.endsWith("/valuation") ? valuation : []));
  assert.doesNotMatch(listing, /<th>Price as of<\/th>/);
  const history = await pageHtml("components/portfolio/period-end-values", () => success(null), {exportName: "PeriodEndValues",
    props: {endDate: day, snapshot: {snapshot_date: day, payload_json: {holdings: rows}}, replay: valuation, replayFailed: false, baseCurrency: "USD"}});
  const listings = listing.match(/<tr>[\s\S]*?<\/tr>/g) ?? [];
  const observations = history.match(/<li>[\s\S]*?<\/li>/g) ?? [];
  for (const {ticker, label} of evidence) {
    const cells = [...listings, ...observations].filter(row => row.includes(">" + ticker + "<"));
    assert.equal(cells.length, 3, ticker + " must appear in the listing, snapshot and replay");
    for (const cell of cells) {
      if (label) {
        assert.ok(cell.includes(day) && cell.includes(label), ticker + " missing its date or basis");
        if (ticker === "DAILY" || ticker === "TIMED") assert.doesNotMatch(cell, /unverified/);
      } else {
        assert.match(cell, /(?:Not available|Date unavailable)/);
        assert.doesNotMatch(cell, /Market time unverified|Provider timestamp available|Daily price observation/);
      }
    }
  }
});

test("an outlook hit retains the original source and stays labeled for review", async () => {
  const search = {status: "candidates_found", documents_scanned: 1, documents_requested: 2, truncated: true,
    scope: "Mock Data annual filing", passages: [{document_id: 87, href: "https://www.sec.gov/Archives/mock.htm",
      publication_date: "2024-05-01", metric_labels: ["Capital expenditures"], start: 10, end: 61,
      quote: "We expect capital expenditures to increase next year."}]};
  const html = await pageHtml("components/valuation/source-refresh-panel", () => success(null), {
    exportName: "AnnualOutlookPassages", props: {search},
  });
  assert.match(html, /Needs review/);
  assert.match(html, /We expect capital expenditures/);
  assert.match(html, /href="https:\/\/www\.sec\.gov\/Archives\/mock.htm"/);
  assert.match(html, /reached its limit/);
});

test("FRED revision reviews preserve the recorded refresh outcome and only clear fully matched warnings", async () => {
  const code = "FRED_OBSERVATION_REVISION_REQUIRES_REVIEW";
  const base = {id: 40, company_id: 7, status: "partial_success", started_at: "2026-12-10T12:00:00Z",
    warnings: [code, "Mock Data price feed delayed"], steps: []};
  const reviewed = {series_id: "NFCI", reviewed_count: 92, pending_count: 0, vintage_date: "2026-12-09"};
  const step = {name: "FRED NFCI", status: "partial_success", warnings: [code], revision_review: reviewed};
  const render = (steps: unknown[]) => pageHtml("components/valuation/source-refresh-panel", () => success(null), {
    exportName: "SourceRefreshResults", props: {run: {...base, steps}, companyId: 7},
  });
  const cleared = await render([step]);
  assert.match(cleared, /partial success · run #40/);
  assert.match(cleared, /92 reviewed · 0 pending/);
  assert.match(cleared, /2026-12-09/);
  assert.match(cleared, /price feed delayed/);
  assert.doesNotMatch(cleared, /FRED_OBSERVATION_REVISION_REQUIRES_REVIEW|FRED observations require review/);
  const mixed = await render([{...step, revision_review: {...reviewed, pending_count: 1}}]);
  assert.match(mixed, /92 reviewed · 1 pending/);
  assert.match(mixed, /FRED observations require review/);
  const legacy = await render([step, {name: "FRED DGS10", status: "partial_success", warnings: [code]}]);
  assert.match(legacy, /FRED observations require review/);
});

test("bottom-up macro results render partial coverage without a complete company estimate", async () => {
  const html = await pageHtml("components/macro/macro-results", () => success(null), {
    exportName: "BottomUpResult", props: {result: {
      method: "bottom_up", firm_value: {duration: null, cyclicality: 0, inflation_sensitivity: null, currency_sensitivity: null},
      metric_coverage: {duration: .6, cyclicality: 1}, covered_contributions: {duration: 1.2, cyclicality: 0},
      warnings: [], basis: "Mock Data segment values",
    }},
  });
  assert.match(html, /Not available/);
  assert.match(html, /60\.00%/);
  assert.match(html, /100\.00%/);
  assert.match(html, /<td>1\.2<\/td>/);
  assert.match(html, /covered contribution is a partial sum/);
  assert.doesNotMatch(html, /NaN|undefined/);
});

test("macro top-down form supports labeled expanded history without inventing values", async () => {
  const html = await pageHtml("components/macro/macro-top-down-form", () => success(null), {
    exportName: "MacroTopDownForm", props: {market: "IN", country: "India", sic: "", values: {period_count: "9"}},
  });
  assert.match(html, /Period 9 label/);
  assert.match(html, /for="macro-gdp_growth-9"/);
  assert.match(html, /Update period count/);
  assert.doesNotMatch(html, /placeholder="Operating income"/);
});

test("macro assumption tabs do not label entered values as facts or show an expanded warning wall", async () => {
  const html = await pageHtml("app/macro/page", () => success([]), undefined, {tab:"top-down"});
  assert.match(html, /User Assumption/);
  assert.doesNotMatch(html, />Fact<|mutate DCF/);
  assert.match(html, /<details[^>]*><summary>How to interpret macro results<\/summary>/);
});

test("macro workbench consumes canonical bottom-up result and preserves invalid form entries", async () => {
  let posts = 0;
  const result = {method: "bottom_up", firm_value: {duration: 0, cyclicality: null},
    operating_income: {}, metric_coverage: {duration: 1}, covered_contributions: {duration: 0}, warnings: []};
  const response = (url: string) => {
    if (url === "/api/valuation/macro/bottom-up") { posts++; return success(result); }
    return success([]);
  };
  const html = await pageHtml("app/macro/page", response, undefined, {
    tab: "bottom-up", run: "bottom-up", segment_1_name: "Mock Data", segment_1_sic: "1234", segment_1_value: "100",
  });
  assert.equal(posts, 1);
  assert.match(html, /Bottom-up sensitivity coverage/);
  assert.match(html, /100\.00%/);
  const invalid = await pageHtml("app/macro/page", response, undefined, {
    tab: "bottom-up", run: "bottom-up", segment_1_name: "Mock Data", segment_1_sic: "1234", segment_1_value: "",
  });
  assert.equal(posts, 1, "Incomplete inputs must not be sent as zeros");
  assert.match(invalid, /Enter a finite number for segment 1 value/);
  assert.match(invalid, /value="Mock Data"/);
});

test("macro transport and calculation failures render recoverable errors on the selected tab", async () => {
  for (const tab of ["sector", "bottom-up"]) {
    const html = await pageHtml("app/macro/page", url => url.includes("/valuation/macro/")
      ? errorResponse("NETWORK_ERROR", "Mock Data calculation unavailable") : success([]), undefined, {
      tab, sic:"1234", run:tab, segment_1_name:"Mock Data",segment_1_sic:"1234",segment_1_value:"100",
    });
    assert.match(html, /Mock Data calculation unavailable/);
    assert.doesNotMatch(html, /Enter one or more SIC-backed segments|Select a market and SIC|macro benchmark is not available/);
  }
});

function dashboardData(snapshot: PortfolioSnapshot | null): DashboardOverview {
  return {portfolios: [{id: 41, name: "Mock Data portfolio", base_currency: "USD", description: null}], companies: [], events: [], alerts: [], thesis_notes: [], processing_runs: [], portfolio_analytics: null,
    default_portfolio: {id: 41, name: "Mock Data portfolio", base_currency: "USD", description: null},
    default_portfolio_snapshot: snapshot,
    daily_brief: {summary: "Mock Data stored preview", calculation_status: "complete", valuation_analysis_status: "not_run",
      contradiction_analysis_status: "not_run", last_reviewed_at: null, new_since_last_review: {filings: [], portfolio_moves: []},
      high_materiality_events: [], thesis_contradictions: [], thesis_confirmations: [], valuation_relevance: [],
      processing_failures: [], inspection_queue: [], warnings: [], contains_mock_data: true, contains_stale_data: false,
      source_event_ids: [], source_raw_document_ids: [], source_market_price_ids: [], source_alert_ids: []}};
}

test("dashboard selector preserves explicit selection and never substitutes after errors", async () => {
  const data = dashboardData(null);
  data.portfolios.push({id: 1, name: "Old empty account", base_currency: "USD", description: null});
  const html = await pageHtml("app/page", url => {
    if (url==="/cases") return success({items:[]});
    if (url.startsWith("/review-queue")) { assert.match(url, /portfolio_id=41/); return success(emptyQueue); }
    assert.equal(url, "/dashboard/overview?portfolio_id=41");
    return success(data);
  }, undefined, {portfolio_id: "41"});
  assert.match(html, /name="portfolio_id"/);
  assert.match(html, /<option value="41" selected="">Mock Data portfolio/);
  assert.match(html, /Show portfolio/);
  const failed = await pageHtml("app/page", () => errorResponse("NOT_FOUND", "Portfolio not found"), undefined, {portfolio_id: "99"});
  assert.match(failed, /dashboard could not be loaded/);
  assert.doesNotMatch(failed, /Mock Data portfolio|Portfolio value/);
});

test("Today starts with a bounded review queue and preserves the explicit All and portfolio selections", async () => {
  for (const [searchParams, expectedState] of [[{}, "needs_review"], [{review_state: "all", portfolio_id: "41"}, null]] as const) {
    const html = await pageHtml("app/page", url => {
      if (url.startsWith("/review-queue")) {
        const query = new URL(url, "http://localhost").searchParams;
        assert.equal(query.get("limit"), "6");
        assert.equal(query.get("state"), expectedState);
        if ("portfolio_id" in searchParams) assert.equal(query.get("portfolio_id"), "41");
        return success(emptyQueue);
      }
      if (url==="/cases") return success({items:[{id:"abc",question:"First case",reopen:"Review claim #1",portfolio_id:41}]});
      return success(dashboardData(null));
    }, undefined, searchParams);
    assert.match(html,/Review claim #1 · First case/);
    assert.match(html,/New idea/);
    assert.ok(html.indexOf('aria-label="Research summary"') < html.indexOf('aria-label="Research review queue"'));
    assert.ok(html.indexOf('aria-label="Daily overview"') < html.indexOf('aria-label="Research review queue"'));
    assert.ok(html.includes('Continue your research') && html.indexOf('Continue your research') < html.indexOf('Daily Intelligence Brief'));
    assert.match(html, /review_state=all/);
    assert.match(html, /Source updates do not change saved valuations/);
    assert.match(html, /Coverage and ordering/);
    if ("portfolio_id" in searchParams) assert.match(html, /review_state=all&amp;portfolio_id=41/);
  }
});

test("dashboard incomplete snapshot names exact price and FX gaps within the portfolio link", async () => {
  for (const calculation_status of ["partial", "not_available"] as const) {
    const snapshot: PortfolioSnapshot = {id: 42, portfolio_id: 41, snapshot_date: "2026-11-04",
      total_market_value: null, total_cost_basis: null, total_cash: 0, total_portfolio_value: null,
      base_currency: "USD", calculation_status, holdings_count: 4, priced_holdings_count: 2,
      missing_price_tickers_json: ["MISSING-US", "MISSING-IN"], missing_fx_pairs_json: ["INR/USD"],
      payload_json: null, created_at: "2026-11-04T12:00:00Z"};
    const html = await pageHtml("app/page", url => {
      if (url.startsWith("/review-queue")) return success(emptyQueue);
      if (url==="/cases") return success({items:[]});
      assert.equal(url, "/dashboard/overview");
      return success(dashboardData(snapshot));
    });
    const card = html.match(/<a href="\/portfolio\/41">([\s\S]*?)<\/a>/)?.[1];
    assert.ok(card, "Missing-input guidance must navigate to the affected portfolio");
    assert.match(card, /2 of 4 holdings priced\./);
    assert.match(card, /Prices needed: MISSING-US, MISSING-IN\./);
    assert.match(card, /FX rates needed: INR\/USD\./);
    assert.match(card, /Open portfolio to review missing inputs\./);
    assert.match(card, /Not available/);
    assert.match(card, /Stored snapshot · 2026-11-04/);
    assert.doesNotMatch(card, /\$0\.00/);
  }
});

test("dashboard complete and valid zero snapshots never claim missing inputs", async () => {
  for (const value of [0, 125]) {
    const snapshot: PortfolioSnapshot = {id: 42, portfolio_id: 41, snapshot_date: "2026-11-04",
      total_market_value: value, total_cost_basis: value, total_cash: 0, total_portfolio_value: value,
      base_currency: "USD", calculation_status: "complete", holdings_count: value === 0 ? 0 : 2,
      priced_holdings_count: value === 0 ? 0 : 2, missing_price_tickers_json: [], missing_fx_pairs_json: [],
      payload_json: null, created_at: "2026-11-04T12:00:00Z"};
    const html = await pageHtml("app/page", url => success(url==="/cases" ? {items:[]} : url.startsWith("/review-queue") ? emptyQueue : dashboardData(snapshot)));
    const card = html.match(/<a href="\/portfolio\/41">([\s\S]*?)<\/a>/)?.[1];
    assert.ok(card);
    assert.match(card, value === 0 ? /\$0\.00/ : /\$125\.00/);
    assert.match(card, /Stored snapshot · 2026-11-04/);
    assert.doesNotMatch(card, /holdings priced|Prices needed|FX rates needed|review missing inputs|Not available/);
  }
  const absent = await pageHtml("app/page", url => success(url==="/cases" ? {items:[]} : url.startsWith("/review-queue") ? emptyQueue : dashboardData(null)));
  const card = absent.match(/<a href="\/portfolio\/41">([\s\S]*?)<\/a>/)?.[1];
  assert.ok(card);
  assert.match(card, /Capture a priced snapshot/);
  assert.doesNotMatch(card, /holdings priced|Prices needed|FX rates needed|review missing inputs/);
});

test("company overview keeps failed collections unavailable and preserves loaded evidence", async () => {
  const document = {id: 21, company_id: 7, title: "Mock Data retained filing", document_type: "manual", source_id: 2, content_hash: "mock-hash"};
  const html = await pageHtml("app/companies/[id]/page", url => url === "/companies" ? success([{...company, cik: "0000000007", exposure_tags: []}])
    : url === "/raw-documents/summaries" ? success([document])
    : url === "/api/market/quote?ticker=MOCK&market=US" ? success(null)
    : url === "/companies/7/financial-periods" || url.startsWith("/company-research/profiles") ? success([])
    : {...errorResponse("NETWORK_ERROR", "Mock Data collection outage"), data: [{id: 999, company_id: 7, title: "Untrusted failed payload"}]});
  for (const label of ["Events could not be loaded", "Alerts could not be loaded", "Thesis notes could not be loaded", "Exposure tags could not be loaded", "Filing sources could not be loaded"]) assert.match(html, new RegExp(label));
  assert.match(html, /Mock Data retained filing/);
  assert.match(html, /href="\/companies\/7"[^>]*>Try again/);
  assert.doesNotMatch(html, /No linked events|No active alerts|No linked thesis notes|Untrusted failed payload/);
  assert.match(html, /Saved models could not be loaded/);
  assert.match(html, /Source documents \(1\)/);
  assert.match(html, /href="\/documents\/21\/sections"/);
});

test("company overview successful empty collections stay empty and failed documents do not become zero", async () => {
  const loaded = await pageHtml("app/companies/[id]/page", url => success(url === "/companies" ? [{...company, exposure_tags: []}]
    : url.startsWith("/api/market/quote") ? null : []));
  for (const text of [/No linked documents/, /No linked events/, /No active alerts/, /No linked thesis notes/]) assert.match(loaded, text);
  assert.match(loaded, /Source documents \(0\)/);
  assert.match(loaded, /No saved valuation model/);
  const failed = await pageHtml("app/companies/[id]/page", url => url === "/raw-documents/summaries"
    ? errorResponse("NETWORK_ERROR", "Mock Data document outage")
    : success(url === "/companies" ? [{...company, exposure_tags: []}] : url.startsWith("/api/market/quote") ? null : []));
  assert.match(failed, /Documents could not be loaded/);
  assert.match(failed, /Source documents \(unavailable\)/);
  assert.doesNotMatch(failed, /No linked documents/);
});

test("company overview keeps full note links while bounding excerpts and surfacing recent additions", async () => {
  const notes = Array.from({length: 5}, (_, index) => ({id: index + 1, company_id: 7,
    title: `Mock Data note ${index + 1}`, status: "active", thesis_text: "Review context. ".repeat(100) + "UNABRIDGED_TAIL"}));
  const html = await pageHtml("app/companies/[id]/page", url => success(url === "/companies" ? [{...company, exposure_tags: []}]
    : url === "/thesis-notes" ? notes : url.startsWith("/api/market/quote") ? null : []));
  assert.doesNotMatch(html, /UNABRIDGED_TAIL/);
  assert.match(html, /All research notes \(5\)/);
  for (const note of notes) assert.ok(html.includes(`href="/thesis-notes/${note.id}"`));
  assert.ok(html.indexOf("Mock Data note 5") < html.indexOf("Mock Data note 3"));
  assert.equal((html.match(/Read full note/g) || []).length, 3);
});

test("company overview distinguishes unavailable identity from a missing company", async () => {
  for (const response of [errorResponse("NETWORK_ERROR", "Mock Data identity outage"), success(null)]) {
    const unavailable = await pageHtml("app/companies/[id]/page", () => response);
    assert.match(unavailable, /Company records could not be loaded/);
    assert.match(unavailable, /href="\/companies\/7"[^>]*>Try again/);
    assert.doesNotMatch(unavailable, /No company exists/);
  }
  const missing = await pageHtml("app/companies/[id]/page", () => success([]));
  assert.match(missing, /No company exists for this ID/);
});

test("valuation identity transport failures are recoverable while actual 404 stays not found", async () => {
  const unavailable = await pageHtml("app/companies/[id]/valuation/page", () => errorResponse("NETWORK_ERROR", "Mock Data identity outage"));
  assert.match(unavailable, /Company information could not be loaded/);
  assert.match(unavailable, /href="\/companies\/7\/valuation"[^>]*>Try again/);
  assert.match(unavailable, /href="\/companies"/);
  assert.doesNotMatch(unavailable, /No valuation models yet|0 models/);
  await assert.rejects(pageHtml("app/companies/[id]/valuation/page", () => ({
    ...errorResponse("NOT_FOUND", "Company not found"), httpStatus: 404,
  })), /Not found/);
});

test("valuation failed model loading preserves available context without claiming zero models", async () => {
  const html = await pageHtml("app/companies/[id]/valuation/page", url => url === "/companies/7" ? success(company)
    : url.includes("/context/") ? success({market: "US", country: "United States", default_currency: "USD", recommended_benchmark_country: "United States", warnings: []})
    : errorResponse("NETWORK_ERROR", "Mock Data models outage"));
  assert.match(html, /Models unavailable/);
  assert.match(html, /Could not load valuation models/);
  assert.match(html, /United States/);
  assert.match(html, /href="\/companies\/7\/valuation"[^>]*>Try again/);
  assert.match(html, /Create Valuation Model/);
  assert.doesNotMatch(html, /0 models|No valuation models yet/);
});

test("valuation context failure preserves saved models and successful empty models stay empty", async () => {
  const model = {id: 31, name: "Mock Data retained model", model_type: "fcff", readiness: "calculated",
    readiness_detail: "Mock Data calculated estimate", intrinsic_value_per_share: 10, cash_flow_currency: "INR", assumption_set_count: 1};
  const html = await pageHtml("app/companies/[id]/valuation/page", url => url === "/companies/7" ? success(company)
    : url.endsWith("valuation-model-summaries") ? success([model]) : errorResponse("NETWORK_ERROR", "Mock Data context outage"));
  assert.match(html, /Market context could not be loaded/);
  assert.match(html, /Mock Data retained model/);
  assert.match(html, /1 model/);
  assert.match(html, /href="\/companies\/7\/valuation\/31"/);
  assert.match(html, /Review company setup/);
  assert.doesNotMatch(html, /Not Configured|0 models|No valuation models yet/);
  const empty = await pageHtml("app/companies/[id]/valuation/page", url => success(url === "/companies/7" ? company
    : url.endsWith("valuation-model-summaries") ? [] : {market: "US", country: "United States", default_currency: "USD", warnings: []}));
  assert.match(empty, /0 models/);
  assert.match(empty, /No valuation models yet/);
  assert.doesNotMatch(empty, /Models unavailable|Could not load valuation models/);
});

test("saved model list uses the model currency and never fills it from company context", async () => {
  const models = [
    {id: 31, name: "Mock Data zero estimate", intrinsic_value_per_share: 0, cash_flow_currency: "INR"},
    {id: 32, name: "Mock Data unknown currency", intrinsic_value_per_share: 123.45, cash_flow_currency: null},
    {id: 33, name: "Mock Data nonfinite estimate", intrinsic_value_per_share: Infinity, cash_flow_currency: "USD"},
  ].map(model => ({...model, model_type: "fcff", readiness: "calculated", readiness_detail: "Stored result", assumption_set_count: 1}));
  const html = await pageHtml("app/companies/[id]/valuation/page", url => success(url === "/companies/7" ? company
    : url.endsWith("valuation-model-summaries") ? models : {market: "US", country: "United States", default_currency: "USD", warnings: []}));
  assert.match(html, /₹0\.00/);
  assert.doesNotMatch(html, /\$123\.45|Infinity|NaN/);
  assert.equal((html.match(/Not reliable/g) || []).length, 2);
  assert.ok(html.indexOf("Saved models") < html.indexOf("Industry and benchmark settings"));
});

test("data health failures remain unavailable instead of empty results or healthy zero counts", async () => {
  const html = await pageHtml("app/data-health/page", () => errorResponse("NETWORK_ERROR", "Mock Data outage"));
  for (const message of ["Processing runs could not be loaded", "Provider health could not be loaded",
    "Sources could not be loaded", "Contradiction alerts could not be loaded"]) assert.match(html, new RegExp(message));
  assert.doesNotMatch(html, /No unreviewed contradictions found|No sources configured|No processing runs recorded|0 runs tracked/);
  assert.match(html, /Runs unavailable/);
});

test("data health preserves successful empty states and discloses its recent-run scope", async () => {
  const html = await pageHtml("app/data-health/page", url =>
    url === "/api/readiness" || url.startsWith("/data-health/peer-review-receipts")
      ? errorResponse("NETWORK_ERROR", "Mock Data unavailable check") : success([]));
  assert.match(html, /No unreviewed contradictions found/);
  assert.match(html, /No sources configured/);
  assert.match(html, /No processing runs recorded/);
  assert.match(html, /latest 100 runs/);
  assert.doesNotMatch(html, /across the current local database|Processing runs could not be loaded/);
});

test("data health shows per-run revision counts alongside its original processing errors", async () => {
  const run = {id: 48, run_type: "fred_ingestion", source_type: "macro", source_id: null, company_id: null,
    started_at: "2026-12-10T12:00:00Z", finished_at: "2026-12-10T12:00:01Z", status: "partial_success",
    fetched_count: 100, created_count: 0, skipped_duplicate_count: 8, error_count: 92, metadata_json: null,
    revision_review: {series_id: "NFCI", reviewed_count: 92, pending_count: 0}};
  const html = await pageHtml("app/data-health/page", url => url === "/processing-runs" ? success([run]) :
    errorResponse("NETWORK_ERROR", "Mock Data unavailable"));
  assert.match(html, /NFCI revisions/);
  assert.match(html, /92 reviewed · 0 pending/);
  assert.match(html, /partial_success/);
  assert.match(html, />92<\/td>/);
});

test("a failed evidence audit is unavailable, not an audit that was never requested", async () => {
  const html = await pageHtml("app/data-health/page", () => errorResponse("NETWORK_ERROR", "Mock Data audit failure"),
    undefined, {audit: "evidence"});
  assert.match(html, /Evidence integrity report is unavailable/);
  assert.match(html, /Unavailable/);
  assert.doesNotMatch(html, /health-metric-value[^>]*>Not run/);
});

test("data health does not render stale payloads from failed envelopes", async () => {
  const html = await pageHtml("app/data-health/page", url => url === "/sources"
    ? {...errorResponse("NETWORK_ERROR", "Mock Data failure"), data: [{id: 1, name: "Untrusted leftover source"}]}
    : errorResponse("NETWORK_ERROR", "Mock Data unavailable"));
  assert.match(html, /Sources could not be loaded/);
  assert.doesNotMatch(html, /Untrusted leftover source/);
});

test("populated health tables preserve source links, provider failures, run bounds and partial errors", async () => {
  const runs = Array.from({length: 100}, (_, index) => ({id: index + 1, run_type: "Mock Data run",
    source_id: 1, source_type: "mock", status: "success", fetched_count: 3, created_count: 2,
    skipped_duplicate_count: 1, error_count: 0, started_at: "2026-10-01T12:00:00Z", finished_at: null}));
  const html = await pageHtml("app/data-health/page", url => {
    const data = url === "/processing-runs" ? runs : url === "/sources" ? [
      {id: 1, name: "Mock Data source", source_type: "manual", active: true, reliability_score: 0},
      {id: 2, name: "Mock Data older source", source_type: "manual", active: false, reliability_score: null},
    ] : url === "/api/providers/health" ? [{provider_name: "Mock Data provider", capability: "prices", market: "US",
      requirement_level: "core", status: "failing", freshness_label: "Unavailable", recent_run_count: 2,
      consecutive_failures: 2, last_failure_at: "2026-10-01T12:00:00Z", failure_reason: "Mock Data timeout"}]
      : url === "/alerts" ? [{id: 17, company_id: 7, alert_type: "contradiction", review_status: "unreviewed",
        title: "Mock Data contradiction", summary: "Review the source"}] : null;
    return data ? {...success(data), meta: {...success(data).meta, is_mock: true}} : errorResponse("NETWORK_ERROR", "Mock Data partial failure");
  });
  assert.match(html, /Mock Data provider/);
  assert.match(html, /2 consecutive failures/);
  assert.match(html, /Mock Data timeout/);
  assert.match(html, /href="\/alerts\/17"/);
  assert.match(html, /No runs in recent window/);
  assert.match(html, /300 records fetched in this window/);
  assert.match(html, /Data health rows are mocked/);
  assert.match(html, /Requested health summaries could not be loaded/);
  assert.equal((html.match(/<strong>Mock Data run<\/strong>/g) || []).length, 26); // one type row + 25 recent runs
  assert.doesNotMatch(html, /Provider health could not be loaded|Processing runs could not be loaded/);
});

test("source health keeps available source rows visible when run history fails", async () => {
  const html = await pageHtml("app/data-health/page", url => url === "/sources"
    ? success([{id: 1, name: "Mock Data available source", source_type: "manual", active: true}])
    : errorResponse("NETWORK_ERROR", "Mock Data unavailable history"));
  assert.match(html, /Mock Data available source/);
  assert.match(html, /Runs unavailable/);
  assert.doesNotMatch(html, /No runs in recent window/);
});

test("market prices bound rendered rows and preserve the ticker across page links", async () => {
  const requests: string[] = [];
  const prices = Array.from({length: 51}, (_, index) => ({id: index + 1, company_id: 7,
    ticker: "MOCK", price: 10, currency: "USD", as_of_date: "2026-07-01", warnings: []}));
  const html = await pageHtml("app/market-prices/page", url => {
    requests.push(url);
    return success(url.startsWith("/market-prices") ? prices : [company]);
  }, undefined, {page: "2", ticker: " mock "});
  const query = new URL(requests.find(url => url.startsWith("/market-prices"))!, "http://local.invalid").searchParams;
  assert.equal(query.get("limit"), "51");
  assert.equal(query.get("offset"), "50");
  assert.equal(query.get("ticker"), "MOCK");
  assert.equal((html.match(/<form[^>]*aria-label="Update market price"/g) || []).length, 50);
  assert.doesNotMatch(html, /id="price-price-51"/);
  assert.match(html, /Page 2/);
  assert.match(html, /href="\/market-prices\?ticker=MOCK&amp;page=1"/);
  assert.match(html, /href="\/market-prices\?ticker=MOCK&amp;page=3"/);
});

test("market-price invalid pages fall back safely and beyond-end pages remain navigable", async () => {
  for (const value of ["-1", "2002", "NaN", "1.5"]) {
    let request = "";
    await pageHtml("app/market-prices/page", url => {
      if (url.startsWith("/market-prices")) request = url;
      return success([]);
    }, undefined, {page: value});
    assert.equal(new URL(request, "http://local.invalid").searchParams.get("offset"), "0");
  }
  const empty = await pageHtml("app/market-prices/page", () => success([]), undefined, {page: "3"});
  assert.match(empty, /No prices on this page/);
  assert.match(empty, /Previous page/);
  assert.doesNotMatch(empty, />Next page</);
});

const cases = [
  ["app/research/page", /Documents could not be loaded/, /No documents ingested yet/],
  ["app/intelligence/review/page", /Review queue could not be loaded/, /No explicit contradictions/],
  ["app/companies/[id]/evidence/page", /Evidence could not be loaded/, /No evidence items logged/],
  ["app/narratives/page", /Narratives could not be loaded/, /No narratives being tracked/],
  ["app/sources/page", /Sources could not be loaded/, /No sources yet/],
  ["app/documents/page", /Documents could not be loaded/, /No raw documents yet/],
  ["app/thesis-notes/page", /Thesis notes could not be loaded/, /No thesis notes yet/],
  ["app/social/page", /Social posts could not be loaded/, /No social posts imported yet/],
  ["app/market-prices/page", /Market prices could not be loaded/, /No market prices yet/],
  ["app/events/page", /Events could not be loaded/, /No events yet/],
  ["app/alerts/page", /Alerts could not be loaded/, /No alerts yet/],
  ["app/portfolio/manage/page", /Portfolios could not be loaded/, /No portfolios yet/],
] as const;
for (const [page, failed, empty] of cases) test(`${page} keeps failure distinct from successful empty records`, async () => {
  const failure = await pageHtml(page, url => url === "/companies/7" ? success(company) : errorResponse("NETWORK_ERROR", "Mock Data connection failure"));
  assert.match(failure, failed);
  assert.doesNotMatch(failure, empty);
  const loaded = await pageHtml(page, url => success(url === "/companies/7" ? company : []));
  assert.match(loaded, empty);
  assert.doesNotMatch(loaded, failed);
});

test("research retains available documents while failed event and thesis panels stay unavailable", async () => {
  const html = await pageHtml("app/research/page", url => url === "/raw-documents/summaries"
    ? success([{id: 3, title: "Mock Data retained source", document_type: "manual", url: null}])
    : errorResponse("NETWORK_ERROR", "Mock Data failure"));
  assert.match(html, /Mock Data retained source/);
  assert.match(html, /Events could not be loaded/);
  assert.match(html, /Thesis notes could not be loaded/);
  assert.doesNotMatch(html, /No events extracted|No thesis notes recorded/);
});

test("narrative claims and mentions do not become zero records after a failed request", async () => {
  const html = await pageHtml("app/narratives/page", url => url === "/narrative-clusters"
    ? success([{id: 3, name: "Mock Data narrative", description: null, created_at: "2026-01-01"}])
    : errorResponse("NETWORK_ERROR", "Mock Data failure"));
  assert.match(html, /Claims could not be loaded/);
  assert.match(html, /Mentions could not be loaded/);
  assert.doesNotMatch(html, /No claims recorded|No mentions linked|>0 claims<|>0 mentions</);
});

test("initial Financials avoids historical records and preserves the requested evidence basis", async () => {
  const reads: string[] = [];
  const html = await pageHtml("app/companies/[id]/fundamentals/page", url => {
    reads.push(url);
    return url === "/companies/7" ? success(company) : errorResponse("NETWORK_ERROR", "Mock Data failure");
  }, undefined, {valuation_date: "2024-09-30", knowledge: "latest_recorded"});
  assert.ok(reads.includes("/api/companies/7/financial-statements/extracted/index"));
  assert.ok(!reads.includes("/api/companies/7/financial-statements/extracted"));
  assert.ok(!reads.some(url => url.includes("source-facts") || url.includes("include_promoted")));
  assert.ok(reads.includes("/companies/7/dated-inputs?valuation_date=2024-09-30&knowledge=latest_recorded&track=operating"));
  assert.ok(!reads.includes("/api/companies/7/financial-statements/normalized"));
  assert.match(html, /Show reviewed history/);
  assert.match(html, /Show<!-- --> normalized metrics|Show normalized metrics/);
  assert.doesNotMatch(html, /No reviewed source history/);
});

test("fundamental source failures never become missing financial coverage", async () => {
  const html = await pageHtml("app/companies/[id]/fundamentals/page", url => url === "/companies/7"
    ? success(company) : errorResponse("NETWORK_ERROR", "Mock Data failure"), undefined, {metrics: "all"});
  for (const text of [/Financial periods could not be loaded/, /Financial candidates could not be loaded/, /Normalized metrics could not be loaded/]) assert.match(html, text);
  assert.doesNotMatch(html, /No financial periods found|No candidates found|No normalized snapshots/);
});

test("financial reconciliation needs actual comparable metrics before claiming a match", async () => {
  for (const exactCount of [0, 1]) {
    const html = await pageHtml("app/companies/[id]/fundamentals/page", url => success(url === "/companies/7" ? company
      : url.endsWith("/reconciliation") ? {periods:exactCount ? [{period_id:1, year:2025, period_type:"annual", items:[{status:"exact", metric_code:"revenue", source_value:100, normalized_value:100}]}] : [],
        exact_count:exactCount, mismatch_count:0, normalized_only_count:0, missing_normalized_count:0}
      : url.endsWith("/coverage") || url.endsWith("/identities") || url.includes("/review-plan?") || url.includes("/dated-inputs?") ? null : []));
    if (exactCount === 0) {
      assert.match(html, /No comparable reviewed metrics are available/);
      assert.doesNotMatch(html, /All comparable source metrics match/);
    } else {
      assert.match(html, /All comparable source metrics match/);
      assert.doesNotMatch(html, /No comparable reviewed metrics are available/);
    }
  }
});

test("failed provider health cannot claim FRED is unconfigured", async () => {
  const html = await pageHtml("app/macro/page", () => errorResponse("NETWORK_ERROR", "Mock Data failure"));
  assert.match(html, /FRED configuration could not be checked/);
  assert.match(html, /Macro series could not be loaded/);
  assert.doesNotMatch(html, /FRED Integration Not Configured/);
});

test("portfolio return cards distinguish selected-period TWR from annualized MWR and use their returned dates", async () => {
  for (const firstFlowDate of ["2026-01-01", null]) {
    const returnMetric = {calculation_status: "complete", return_decimal: 0, end_date: "2026-08-10", warnings: []};
    const html = await pageHtml("components/portfolio-performance-panel", () => success(null), {
      exportName: "PortfolioPerformancePanel",
      props: {
        snapshots: [
          {calculation_status: "complete", payload_json: null},
          {calculation_status: "complete", payload_json: null},
        ],
        startDate: "2026-07-20", endDate: "2026-08-10",
        performance: {
          time_weighted_return: {...returnMetric, start_date: "2026-07-20"},
          money_weighted_return: {...returnMetric, start_date: firstFlowDate},
        },
        attribution: {base_currency: "USD", confidence: "high", formula: "Mock Data attribution",
          blockers: [], warnings: [], holdings: [], source_snapshot_ids: [], source_transaction_ids: []},
        opportunityCost: null,
      },
    });
    assert.match(html, /TWR: selected period \(complete\)/);
    assert.match(html, /Period: 2026-07-20 to 2026-08-10\. Not annualized\./);
    assert.match(html, /MWR: annualized \(complete\)/);
    assert.ok(html.includes(`Since first cash flow: ${firstFlowDate || "Not available"} to 2026-08-10.`));
    assert.doesNotMatch(html, /Since first cash flow: 2026-07-20/);
    assert.equal((html.match(/>0\.00%</g) || []).length, 2);
  }
});

test("document and evidence responses retain their own unavailable and empty states", async () => {
  const document = {id: 7, title: "Mock Data original filing", url: "https://example.invalid/filing", document_type: "10-K"};
  const render = (failed: string, status = "NETWORK_ERROR") => pageHtml("app/documents/[id]/sections/page",
    url => url.includes(failed) ? errorResponse(status, "Mock Data failure") : url.endsWith("/summary") ? success(document)
      : url.endsWith("/sections") ? success([]) : success(null), undefined, {candidate_id: "3", evidence_reference: "4"});
  const partial = await render("/sections");
  assert.match(partial, /Mock Data original filing/); assert.match(partial, /Open original source/);
  assert.match(partial, /Filing sections could not be loaded/); assert.doesNotMatch(partial, /No sections parsed yet/);
  const empty = await render("financial-line-items");
  assert.match(empty, /No sections parsed yet/); assert.match(empty, /Candidate could not be loaded/); assert.match(empty, /Retry evidence/);
  assert.match(await render("evidence-references"), /Evidence reference could not be loaded/);
  assert.match(await render("/summary", "NOT_FOUND"), /Document was not found/);
  assert.match(await render("/summary", "FORBIDDEN"), /unavailable for this session/);
});
