import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import { backendData, signIn, openResearchPanel } from "./helpers";

type Candidate = {id: number; raw_document_id: number; period_type: string; metric_code: string;
  source_cell_reference: string | null; extraction_method: string; review_status: string; value: number};

test("Apple quarter is traceable from retained SEC extraction through review and dated history", async ({page}) => {
  const company = process.env.E2E_APPLE_PERIOD_COMPANY;
  const document = process.env.E2E_APPLE_PERIOD_DOCUMENT;
  test.skip(!company || !document, "Requires retained Apple FY2024 Q3 SEC originals in a disposable database.");
  await signIn(page);
  await page.goto("/research-lab");
  const sourcePanel = await openResearchPanel(page, "Source and document adapters");
  await sourcePanel.getByLabel("Company for source evidence").selectOption(company!);
  await sourcePanel.getByLabel("SEC reporting period").selectOption("quarterly");
  await sourcePanel.getByLabel("SEC accession number").fill("0000320193-24-000081");
  await sourcePanel.getByLabel("Reporting period start").fill("2024-03-31");
  await sourcePanel.getByLabel("Reporting period end").fill("2024-06-29");
  await sourcePanel.getByLabel("As-of cutoff (optional)").fill("2024-08-02");
  await sourcePanel.getByLabel("Stored SEC document ID", {exact:false}).fill(document!);
  const pending = page.waitForResponse(r => r.url().endsWith("/source-adapters/sec-facts") && r.request().method() === "POST");
  await page.getByRole("button", {name: "Run sec filing facts"}).click();
  const response = await pending;
  expect(response.status(), await response.text()).toBe(200);
  const {data: receipt} = await response.json();
  expect(receipt.duplicate_count).toBeGreaterThan(0);
  await expect(page.getByRole("region", {name:"Adapter execution receipt"})).toBeVisible();
  await sourcePanel.getByText("Inspect individual candidate evidence", {exact:true}).click();
  await expect(page.getByRole("link", {name:/Inspect candidate #/}).first()).toHaveAttribute("href", new RegExp(`/documents/${document}/sections\\?candidate_id=\\d+`));
  const rows = await backendData<Candidate[]>(page, `/api/companies/${company}/financial-statements/extracted?include_promoted=true`);
  const quarter = rows.find(r => r.metric_code === "revenue" && r.period_type === "quarterly" && r.raw_document_id === Number(document));
  expect(quarter?.value).toBe(85_777_000_000);
  expect(rows.find(r => r.metric_code === "revenue" && r.period_type === "ytd" && r.raw_document_id === Number(document))?.value).toBe(296_105_000_000);
  await page.goto(`/companies/${company}/fundamentals`);
  if (quarter!.review_status !== "promoted") {
    const row = page.getByRole("row").filter({has:page.locator(`a[href$="candidate_id=${quarter!.id}"]`)});
    if (quarter!.review_status === "needs_review") await row.getByRole("button", {name:"Accept", exact:true}).click();
    await expect(row.getByText("reviewed", {exact:true})).toBeVisible();
    await page.getByRole("button", {name:"Promote Reviewed Candidates"}).click();
    await expect(page.getByText(/Successfully promoted [1-9]/)).toBeVisible();
  }
  await page.getByRole("main").locator("summary:visible").filter({hasText:"Reviewed filing periods"}).click();
  const history = page.getByRole("region", {name:"Reviewed filing period revisions"});
  await expect(history.getByRole("link", {name:"Original filing 0000320193-24-000081"}).first()).toHaveAttribute("href", /sec\.gov\/Archives\/edgar\/data\/320193\//);
  await expect(history.getByText(/85,777,000,000 USD/)).toBeVisible();
  await page.getByLabel("Filing public by").fill("2024-08-01");
  await page.getByRole("button", {name:"Apply history cutoffs"}).click();
  await expect(page.getByText("No reviewed filing periods match these dates.")).toBeVisible();
});

test("continued ICICI cash flow statement can be checked against both PDF pages", async ({page}) => {
  const company = process.env.E2E_ICICI_COMPANY;
  const report = process.env.E2E_ICICI_REPORT;
  test.skip(!company || !report, "Requires the public FY2026 ICICI Bank financial statements.");
  await signIn(page);
  const pdf = await readFile(report!);
  expect(createHash("sha256").update(pdf).digest("hex")).toBe("a5cf4bddb070e47a10dff9b097ef2553bc2e95e75a7116afbacf03e7e9b1b225");
  const sourceUrl = "https://www.icici.bank.in/content/dam/icicibank/managed-assets/docs/investor/annual-reports/2026/icici-bank-2026-financial-statements.pdf";
  const candidatesPath = `/api/companies/${company}/financial-statements/extracted?include_promoted=true`;
  const library = await backendData<{items:{id:number; url:string | null}[]}>(page, `/raw-documents/library?company_id=${company}&limit=100`);
  let doc: number | undefined;
  for (const stored of library.items.filter(record => record.url === sourceUrl)) {
    const asset = await backendData<{sha256:string}>(page, `/api/raw-documents/${stored.id}/asset`);
    if (asset.sha256 === createHash("sha256").update(pdf).digest("hex")) {
      doc = stored.id;
      break;
    }
  }
  if (!doc) {
    const upload = await page.request.post(`/api/backend/api/companies/${company}/filings/pdf`, {
      headers:{origin:new URL(page.url()).origin}, multipart:{
        document_type:"annual_report", page_ranges:"13-14", title:"ICICI Bank FY2026 financial statements", source_url:sourceUrl,
        file:{name:"ICICIBANK-2026.pdf",mimeType:"application/pdf",buffer:pdf},
      },
    });
    expect(upload.status(), await upload.text()).toBe(201);
    doc = (await upload.json()).data.raw_document_id;
  }
  await page.goto("/research-lab");
  const sourcePanel = await openResearchPanel(page, "Source and document adapters");
  await sourcePanel.getByLabel("Source action").selectOption("extract");
  await sourcePanel.getByLabel("Company for source evidence").selectOption(company!);
  await sourcePanel.getByLabel("Stored source document").selectOption(String(doc));
  await sourcePanel.getByLabel("Pages (comma-separated, 1-based)").fill("13,14");
  await page.getByRole("button", {name:"Run stored pdf extraction"}).click();
  await expect(page.getByRole("region", {name:"Continued table checks"}).getByText("Page 14 · linked")).toBeVisible({timeout:45_000});
  const row = (await backendData<Candidate[]>(page, candidatesPath)).find(r => r.raw_document_id === doc && r.extraction_method === "pdf_camelot_adapter_v1" && r.source_cell_reference === "P14:T1:R10:C3");
  expect(row?.value).toBe(-45_726_342);
  await page.goto(`/documents/${doc}/financial-evidence?candidate_id=${row!.id}`);
  await expect(page.getByRole("link", {name:"Statement heading on page 13"})).toHaveAttribute("href", /#page=13$/);
  await expect(page.getByRole("link", {name:"Open source PDF"})).toHaveAttribute("href", /#page=14$/);
  const preview = page.getByRole("img", {name:/Rendered page 14/});
  await expect(preview).toBeVisible();
  await preview.evaluate((img:HTMLImageElement) => img.decode());
  await expect(page.locator(".financial-evidence-box")).toHaveCount(1);
});
