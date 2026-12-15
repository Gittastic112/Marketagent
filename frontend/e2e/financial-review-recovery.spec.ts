import { readFileSync } from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { backendData, createCompany, signIn } from "./helpers";
import type { FinancialExtractionCandidate } from "../lib/api/financials";

async function uploadedCandidate(page: Page) {
  await signIn(page);
  const suffix = Date.now().toString().slice(-7);
  const company = await createCompany(page, {ticker: `FR${suffix}`, local_symbol: `FR${suffix}`,
    name: "Mock Data candidate recovery", market: "IN", primary_exchange: "NSE", country: "India", currency: "INR"});
  const upload = await page.request.post(`/api/backend/api/companies/${company.id}/filings/pdf`, {
    headers: {origin: new URL(page.url()).origin}, multipart: {document_type: "annual_report",
      title: "Mock Data candidate review versions", published_at: "2026-05-31T00:00:00Z",
      file: {name: "mock-financial-review.pdf", mimeType: "application/pdf", buffer: readFileSync(
        path.resolve(process.cwd(), "..", "backend", "tests", "fixtures", "financial_statement_table.pdf"))}}});
  expect(upload.ok()).toBe(true);
  const candidates = await backendData<FinancialExtractionCandidate[]>(page, `/api/companies/${company.id}/financial-statements/extracted`);
  const candidate = candidates.find(item => item.metric_code === "revenue" && item.unit)!;
  expect(candidate).toBeTruthy();
  return {company, candidate};
}

test("financial review rejects stale evidence, preserves corrections and promotes only inspected versions", async ({page}) => {
  const {company, candidate} = await uploadedCandidate(page);
  await page.goto(`/companies/${company.id}/fundamentals`);
  const grid = page.getByRole("region", {name: "Extracted financial candidates", exact: true});
  const row = grid.getByRole("row").filter({has: page.getByRole("cell", {name: new RegExp(`FY ${candidate.fiscal_year} · annual`)})})
    .filter({hasText: "revenue"}).first();
  await page.getByRole("button", {name: "Check retained sources"}).click();
  const group = page.getByRole("region", {name:"Review by source"}).getByRole("combobox", {name:"Review group"});
  await group.selectOption("exceptions");
  await expect(row).toBeVisible();
  await expect(row.getByRole("checkbox")).toHaveCount(0);
  await group.selectOption("all");
  await expect(row.getByRole("button", {name: "Accept", exact: true})).toBeEnabled();
  const changed = await backendData<FinancialExtractionCandidate>(page, `/api/financial-line-items/${candidate.id}/override`, {
    method: "PATCH", data: {value: 12500, unit: candidate.unit, expected_updated_at: candidate.updated_at}});
  await row.getByRole("button", {name: "Accept", exact: true}).click();
  await expect(page.getByRole("alert").filter({hasText: "Candidate changed since it was loaded"})).toBeVisible();
  await page.getByRole("button", {name: "Reload candidates (discard unsaved correction)"}).click();
  await expect(row).toContainText("12,500");
  await row.getByRole("button", {name: "Undo", exact: true}).click();
  await row.getByRole("button", {name: "Reject", exact: true}).click();
  await expect(row).toContainText("rejected");
  await expect(page.getByRole("button", {name: "Promote Reviewed Candidates"})).toBeDisabled();
  await row.getByRole("button", {name: "Undo", exact: true}).click();
  await row.getByRole("button", {name: "Override", exact: true}).click();
  await row.getByLabel("Corrected value").fill("12000");
  await row.getByLabel("Reporting unit").fill(candidate.unit!);
  let fail = true;
  await page.route(`**/api/backend/api/financial-line-items/${candidate.id}/override`, route => fail
    ? route.fulfill({status: 503, json: {errors: [{message: "Mock Data correction temporarily unavailable"}]}}) : route.continue());
  await row.getByRole("button", {name: "Save", exact: true}).click();
  await expect(page.getByRole("alert").filter({hasText: "Mock Data correction temporarily unavailable"})).toBeVisible();
  await expect(row.getByLabel("Corrected value")).toHaveValue("12000");
  await expect(row.getByLabel("Reporting unit")).toHaveValue(candidate.unit!);
  fail = false;
  await row.getByRole("button", {name: "Save", exact: true}).click();
  await expect(row).toContainText("overridden");
  const latest = await backendData<FinancialExtractionCandidate>(page, `/api/financial-line-items/${candidate.id}`);
  expect(latest.value).toBe(12000);
  expect(latest.updated_at).not.toBe(changed.updated_at);
  // Reopen the inspected version before the second reviewer changes it.
  // An edit during the page read is guarded separately below.
  await row.getByRole("link", {name: "Link to candidate " + candidate.id, exact: true}).click();
  await page.reload();
  await expect(row).toContainText("12,000");
  await expect(page.getByRole("button", {name: "Promote Reviewed Candidates"})).toBeEnabled();
  await backendData(page, `/api/financial-line-items/${candidate.id}/override`, {method: "PATCH",
    data: {value: 13000, unit: candidate.unit, expected_updated_at: latest.updated_at}});
  await page.getByRole("button", {name: "Promote Reviewed Candidates"}).click();
  await expect(page.getByRole("alert").filter({hasText: "Reviewed candidates changed"})).toBeVisible();
  expect(await backendData<unknown[]>(page, `/companies/${company.id}/financial-periods`)).toHaveLength(0);
  await page.getByRole("button", {name: "Reload candidates (discard unsaved correction)"}).click();
  await expect(row).toContainText("13,000");
  await row.getByRole("button", {name: "Confirm period end", exact: true}).click();
  await row.getByLabel("Exact period end").fill(`${candidate.fiscal_year}-03-31`);
  await row.getByLabel("Source location and explanation").fill("Mock Data test assumption: March 31 year end for this synthetic fixture.");
  await row.getByRole("button", {name: "Save period confirmation", exact: true}).click();
  await expect(row).toContainText(`Confirmed end ${candidate.fiscal_year}-03-31`);
  await page.getByRole("button", {name: "Promote Reviewed Candidates"}).click();
  await expect(page.getByRole("status").filter({hasText: "Successfully promoted 1 candidates."})).toBeVisible();
  const periods = await backendData<Array<{metrics: Array<{metric_name: string; value: number}>}>>(
    page, `/companies/${company.id}/financial-periods`);
  expect(periods).toHaveLength(1);
  expect(periods[0].metrics).toEqual(expect.arrayContaining([expect.objectContaining({metric_name: "revenue", value: 13000})]));
  await page.reload();
  const plan = page.getByRole("region", {name: "Financial review plan", exact: true});
  await expect(plan.getByText("Source linked", {exact: true})).toBeVisible();
  await plan.getByLabel("Review track", {exact: true}).selectOption("bank_equity");
  await plan.getByRole("button", {name: "Update review plan", exact: true}).click();
  await expect(plan.getByRole("columnheader", {name: "Input", exact: true}).first()).toBeVisible();
  await expect(plan.getByRole("rowheader", {name: "Book equity", exact: true}).first()).toBeVisible();
  await expect(plan.getByRole("rowheader", {name: "Debt", exact: true})).toHaveCount(0);
  expect(await backendData(page, `/companies/${company.id}/financial-periods`)).toEqual(periods);
  await page.setViewportSize({width: 390, height: 844});
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
  await page.screenshot({path: test.info().outputPath("financial-review-recovery-mobile.png"), fullPage: true});
});

test("a dated financial scenario keeps the historical gap and leaves the company unchanged", async ({page}) => {
  await signIn(page);
  const ticker = `FS${Date.now().toString().slice(-7)}`;
  const company = await createCompany(page, {ticker, local_symbol: ticker, name: "Mock Data dated scenario", currency: "USD"});
  const companyApi = `/companies/${company.id}`;
  const cutoff = "2026-11-12";
  const historicalInputs = `${companyApi}/dated-inputs?valuation_date=${cutoff}`;
  const before = await backendData(page, historicalInputs);
  await page.goto(`${companyApi}/fundamentals?valuation_date=${cutoff}`);
  // A streamed replacement can briefly contain a hidden copy outside main.
  const panel = page.getByRole("main").locator("#financial-scenario");
  await panel.locator("summary").click();
  await panel.getByLabel("Period end for the amount").fill("2025-12-31");
  await panel.getByLabel("Scenario knowledge date").fill("2026-11-20");
  await panel.getByLabel("Date of scenario evidence or judgment").fill("2026-11-15");
  await panel.getByLabel("Source and locator").fill("Mock Data analyst note, page 1");
  await panel.getByLabel("Assumption and calculation").fill("Mock Data sum of two hypothetical debt balances.");
  const amount = panel.getByLabel("Conditional amount in full USD");
  await amount.fill("123.5");
  const compare = panel.getByRole("button", {name: "Compare input"});
  await compare.click();
  const result = panel.getByRole("status");
  await expect(result).toContainText("Historical evidence as of 2026-11-12");
  await expect(result.locator("dd").first()).toContainText("Withheld");
  await expect(result).toContainText("Assumption-based scenario as of 2026-11-20");
  await expect(result.locator("dd").last()).toContainText("123.5 USD");
  await expect(result).toContainText("Uses evidence dated after the historical cutoff.");

  await amount.fill("0");
  await expect(result).toHaveCount(0);
  await compare.click();
  await expect(result.locator("dd").last()).toContainText("0 USD");
  await expect(result.locator("dd").first()).toContainText("Withheld");
  expect(await backendData(page, historicalInputs)).toEqual(before);
  expect(await backendData(page, `${companyApi}/financial-periods`)).toEqual([]);
  expect(await backendData(page, `${companyApi}/valuation-drafts/current`)).toBeNull();
});

test("source confirmation moves reviewed matches out of Needs review without promoting them", async ({page}) => {
  await signIn(page);
  const companies = await backendData<{id: number; ticker: string}[]>(page, "/companies");
  const {id} = companies.find(c => c.ticker === "E2EBATCH")!;
  const inbox = (state: string) => backendData<{total: number}>(page,
    `/review-queue?domain=financial&company_id=${id}&state=${state}`);
  expect((await inbox("needs_review")).total).toBe(2);
  await page.goto(`/companies/${id}/fundamentals`);
  const main = page.getByRole("main");
  await expect(main.getByLabel("Review group")).toHaveValue("exceptions");
  await expect(main.getByText("All pending values matched retained evidence.",{exact:true})).toBeVisible();
  await expect(main.getByRole("button",{name:"Accept",exact:true})).toHaveCount(0);
  await main.getByRole("button", {name: "Show 2 source matches"}).click();
  await expect(main.getByLabel("Review group")).toHaveValue("matches");
  await page.setViewportSize({width:390,height:844});
  const mobile = main.getByRole("region",{name:"Extracted financial candidates"});
  await expect(mobile.getByRole("button",{name:"Accept",exact:true}).first()).toBeVisible();
  expect(await mobile.evaluate(el => el.scrollWidth <= el.clientWidth+1)).toBe(true);
  const action = mobile.getByRole("button",{name:"Override"}).first();
  await action.click();
  await expect(mobile.getByLabel("Corrected value")).toBeVisible();
  expect(await mobile.evaluate(el => el.scrollWidth <= el.clientWidth+1)).toBe(true);
  await mobile.getByRole("button",{name:"Cancel",exact:true}).click();
  await page.setViewportSize({width:1440,height:900});
  await main.getByRole("button", {name: "Check retained sources"}).click();
  await main.getByRole("button", {name: "Select 2 visible matches"}).click();
  await main.getByRole("button", {name: "Review 2 selected"}).click();
  const preview = main.getByRole("region", {name: "Review preview"});
  await expect(preview).toContainText("2 rows will move from Needs review to In progress");
  await expect(preview.getByRole("link")).toHaveCount(2);
  expect((await inbox("needs_review")).total).toBe(2);
  let saves = 0;
  page.on("request", req => {if (req.method() === "POST" && req.url().endsWith("/review-batch")) saves++;});
  await preview.getByRole("button", {name: "Confirm review of 2 without promotion"}).evaluate(button => {
    (button as HTMLButtonElement).click(); (button as HTMLButtonElement).click();
  });
  await expect(main.getByText("2 reviewed. Promotion is a separate step.")).toBeVisible();
  expect(saves).toBe(1);
  expect((await inbox("needs_review")).total).toBe(0);
  expect((await inbox("in_progress")).total).toBe(2);
  expect(await backendData(page, `/companies/${id}/financial-periods`)).toEqual([]);
  await page.reload();
  await expect(main.getByRole("button", {name: "Promote Reviewed Candidates"})).toBeEnabled();
});

test("Today preserves the financial inbox page and opens the exact candidate", async ({page}) => {
  await signIn(page);
  const suffix = Date.now().toString().slice(-7);
  const company = await createCompany(page, {ticker: `Q${suffix}`, local_symbol: `Q${suffix}`,
    name: "Mock Data inbox", market: "IN", primary_exchange: "NSE", country: "India", currency: "INR"});
  const upload = await page.request.post(`/api/backend/api/companies/${company.id}/filings/pdf`, {
    headers: {origin: new URL(page.url()).origin}, multipart: {document_type: "annual_report",
      title: "Mock Data inbox", published_at: "2026-05-31T00:00:00Z",
      file: {name: "mock-review.pdf", mimeType: "application/pdf", buffer: readFileSync(
        path.resolve(process.cwd(), "..", "backend", "tests", "fixtures", "financial_statement_table.pdf"))}}});
  expect(upload.ok()).toBeTruthy();
  await page.goto("/?review_state=needs_review&review_domain=financial");
  const nav = page.getByRole("navigation",{name:"Review pages"});
  await nav.getByRole("link",{name:"Next"}).click();
  await expect(page).toHaveURL(/review_page=2/);
  const url = page.url();
  const target = page.getByRole("link",{name:"Inspect financial candidates"}).first();
  const hash = (await target.getAttribute("href"))!.split("#")[1];
  expect(hash).toMatch(/^candidate-\d+$/);
  await target.click();
  await expect(page.locator("#" + hash)).toBeVisible();
  await page.getByRole("link",{name:"Return to review"}).click();
  await expect(page).toHaveURL(url);
});

test("retained filings separate comparative revisions from annual movement", async ({page}) => {
  await signIn(page);
  const companies = await backendData<{id: number; ticker: string}[]>(page, "/companies");
  const {id} = companies.find(c => c.ticker === "E2EDIFF")!;
  await page.setViewportSize({width:390,height:844});
  await page.goto("/companies/"+id+"/fundamentals");
  await page.getByRole("main").getByText("Filing changes · 2 differences", {exact:false}).filter({visible:true}).click();
  const revision = page.getByRole("listitem").filter({hasText:"Same-period revision"});
  await expect(revision).toContainText("2023-12-31 · 80 → 2023-12-31 · 83");
  await expect(revision).toContainText("+3 USD");
  await expect(page.getByRole("listitem").filter({hasText:"Annual change"})).toContainText("+20 USD");
  await expect(page.getByRole("link",{name:/10-K filed/})).toHaveCount(2);
});


test("a late or unavailable history request cannot replace a different company's evidence", async ({page}) => {
  await signIn(page);
  const companies = await backendData<{id:number; ticker:string}[]>(page, "/companies");
  const [first, second] = ["E2EBATCH","E2EDIFF"].map(symbol => companies.find(row => row.ticker === symbol)!.id);
  const panel = page.getByRole("region", {name:"Reviewed financial history", exact:true});
  const open = panel.getByRole("button", {name:"Show reviewed history"});
  let finish!: () => void;
  const blocked = new Promise<void>(resolve => {finish = resolve;});
  const historyPath = (id: number) => "**/companies/" + id + "/source-facts/history*";
  await page.route(historyPath(first), async route => {
    await blocked;
    await route.fulfill({json:{items:[], candidates:[], as_of:"2026-01-01T00:00:00Z", total:777}}).catch(() => {});
  });
  await page.goto("/companies/"+first+"/fundamentals");
  await open.click();
  await expect(panel.getByRole("status")).toContainText("Loading reviewed history");
  await page.route(historyPath(second), route => route.abort("timedout"), {times:1});
  await page.goto("/companies/"+second+"/fundamentals");
  await open.click();
  await expect(panel.getByText(/could not be loaded/)).toBeVisible();
  await expect(page.getByRole("main").getByText(/Filing changes · 2 differences/).filter({visible:true})).toBeVisible();
  finish();
  await panel.getByRole("button", {name:"Restart history"}).click();
  await expect(panel.getByRole("status")).toContainText("Page 1");
  await expect(panel).not.toContainText("777 reviewed records");
});

test("a saved position survives reload, a stale tab cannot defer and a deferral is reversible", async ({page}) => {
  await signIn(page);
  const url = "/?review_state=needs_review&review_domain=financial&review_view=records";
  await page.goto(url);
  const second = await page.context().newPage();
  await second.goto(url);
  const first = page.locator(".review-queue-list > li").first();
  const stale = second.locator(".review-queue-list > li").first();
  const id = await first.getAttribute("id");
  await first.getByRole("button", {name:"Save position"}).click();
  const resume = page.getByRole("link",{name:"Resume saved position"});
  await expect(resume).toHaveAttribute("href", new RegExp("#" + id + "$"));
  await page.reload();
  await expect(resume).toBeVisible();
  await stale.getByRole("button",{name:"Defer", exact:true}).click();
  await stale.getByLabel("Reason").fill("Mock Data stale");
  await stale.getByRole("button",{name:"Save deferral"}).click();
  await expect(stale.getByRole("alert")).toContainText("Refresh list");
  await second.close();
  await first.getByRole("button",{name:"Defer", exact:true}).click();
  await first.getByLabel("Reason").fill("Mock Data awaiting evidence");
  await first.getByRole("button",{name:"Save deferral"}).click();
  await expect(first.getByText("Saving…")).toHaveCount(0);
  await page.reload();
  await resume.click();
  const row = page.locator("#" + id);
  await expect(row).toContainText("Mock Data awaiting evidence");
  await row.getByRole("button",{name:"Resume now"}).click();
  await expect(page.getByText("Saving…")).toHaveCount(0);
  await page.goto(url);
  await expect(first).toHaveAttribute("id", id!);
  await expect(first).not.toContainText("Mock Data awaiting evidence");
  await first.getByRole("link",{name:"Next item"}).press("Enter");
  await expect(page.locator(".review-queue-list > li").nth(1)).toBeFocused();
});

test("candidate details use a bounded request and clear the prior page on failure", async ({page}) => {
  await signIn(page);
  const companies = await backendData<{id: number; ticker: string}[]>(page, "/companies");
  const {id} = companies.find(c => c.ticker === "E2EDIFF")!;
  const review = page.getByRole("main").locator("#financial-candidate-review").filter({visible:true});
  let fail = true;
  const batches: number[] = [];
  await page.route("**/financial-statements/extracted?candidate_id=*", async route => {
    batches.push(new URL(route.request().url()).searchParams.getAll("candidate_id").length);
    if (fail) return route.abort();
    return route.continue();
  });
  await page.goto("/companies/"+id+"/fundamentals");
  await review.getByLabel("Review group").selectOption("all");
  const retry = review.getByRole("button",{name:"Retry this page"});
  await expect(retry).toBeVisible();
  await expect(review.locator("tr[id^=candidate-]")).toHaveCount(0);
  await expect(review.getByRole("button",{name:"Promote Reviewed Candidates"})).toBeDisabled();
  fail=false;
  await retry.click();
  await expect(review.locator("tr[id^=candidate-]").first()).toBeVisible();
  expect(batches.length).toBeGreaterThanOrEqual(2);
  expect(batches.every(n=>n>0 && n<=12)).toBe(true);
});

test("Today can preview and confirm one exact company batch without promotion", async ({page}) => {
  await signIn(page);
  const companies = await backendData<{id:number;ticker:string}[]>(page, "/companies");
  const {id} = companies.find(c=>c.ticker==="E2EDESK")!;
  const pending = () => backendData<{total:number}>(page,
    "/review-queue?state=needs_review&domain=financial&company_id="+id);
  const main = page.getByRole("main");
  await page.goto("/?review_state=needs_review&review_view=decisions&review_domain=financial");
  await main.getByText(/Review source matches by company/).filter({visible:true}).click();
  const preview = main.getByRole("button",{name:"Preview 2 matches for E2EDESK"});
  await preview.click();
  const region=main.getByRole("region",{name:"E2EDESK review preview"});
  await expect(region.getByRole("link")).toHaveCount(2);
  await region.getByRole("button",{name:"Cancel"}).click();
  expect((await pending()).total).toBe(2);
  await preview.click();
  const confirm=region.getByRole("button",{name:"Confirm 2 for E2EDESK without promotion"});
  await confirm.click();
  await expect.poll(async()=>(await pending()).total).toBe(0);
  await expect(region).toHaveCount(0);
  await expect(main.getByRole("heading",{name:"Continue your research"})).toBeVisible();
  await expect(main.getByText(/Preview 2 matches for E2EDESK/)).toHaveCount(0);
  expect(await backendData(page, "/companies/"+id+"/financial-periods")).toEqual([]);
  const current=await backendData<{total:number}>(page, "/review-queue?state=in_progress&company_id="+id);
  expect(current.total).toBe(2);
});

test("a changed figure during a detail read blocks promotion until the reviewer reloads", async ({page}) => {
  const {company, candidate} = await uploadedCandidate(page);
  const endpoint = "/api/financial-line-items/" + candidate.id + "/override";
  const override = (value: number, version: string) => backendData<FinancialExtractionCandidate>(
    page, endpoint, {method: "PATCH", data: {value, unit: candidate.unit, expected_updated_at: version}});
  const initial = await override(12000, candidate.updated_at);
  const details = "**/financial-statements/extracted?candidate_id=*";
  let correction: Promise<FinancialExtractionCandidate> | undefined;
  await page.route(details, async route => {
    // Both the incoming page and any re-render must observe the same correction.
    correction ??= override(13000, initial.updated_at);
    await correction;
    await route.continue();
  });
  await page.goto(`/companies/${company.id}/fundamentals#candidate-${candidate.id}`);
  const review = page.getByRole("main").locator("#financial-candidate-review").filter({visible:true});
  await expect(review.getByRole("alert")).toContainText("Financial evidence changed");
  await expect(review.getByRole("button",{name:"Promote Reviewed Candidates"})).toBeDisabled();
  await expect(review.locator("#candidate-" + candidate.id)).toHaveCount(0);
  expect(await backendData<unknown[]>(page, `/companies/${company.id}/financial-periods`)).toHaveLength(0);
  await page.unroute(details);
  await review.getByRole("button",{name:"Reload candidates",exact:true}).click();
  await expect(review.locator("#candidate-" + candidate.id)).toContainText("13,000");
  await expect(review.getByRole("button",{name:"Promote Reviewed Candidates"})).toBeEnabled();
});
