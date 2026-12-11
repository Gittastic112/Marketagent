import { expect, test } from "@playwright/test";
import { backendData, signIn } from "./helpers";

test("queue and cancel an owned lookup through Research Lab", async ({ page }) => {
  await signIn(page);
  await page.goto("/research-lab");
  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Queued OpenFIGI lookups" }).click();
  await page.getByLabel("Ticker to queue").fill("INFY");
  await page.getByLabel("Listing MIC (optional)").fill("XNYS");
  const submitted = page.waitForResponse(r => r.url().endsWith("/api/data-adapters/jobs/openfigi") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Queue lookup" }).click();
  const response = await submitted;
  expect(response.ok()).toBeTruthy();
  const {data: job} = await response.json();
  expect(job.status).toBe("queued");
  await page.getByRole("button", { name: `Cancel job ${job.id}`, exact: true }).click();
  await expect(page.getByText(`Job #${job.id} · INFY · cancelled`)).toBeVisible();
  await page.reload();
  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Queued OpenFIGI lookups" }).click();
  await expect(page.getByText(`Job #${job.id} · INFY · cancelled`)).toBeVisible();
});

test("save a named preset, then replay the same inputs after reopening the app", async ({ page }) => {
  await signIn(page);
  const original = await backendData<{run_id: number; manifest: {input_sha256: string; output_sha256: string}}>(
    page, "/api/research-lab/simulation", { method: "POST", data: {
      dataset: {base_currency:"USD", periods_per_year:252, return_basis:"price_return",
        source_label:"Mock Data for preset replay qualification",
        assets:[{key:"EXAMPLE",ticker:"EXAMPLE",currency:"USD"}],
        observations:[{start_date:"2025-01-02",end_date:"2025-01-03",returns:{EXAMPLE:0.02}},
          {start_date:"2025-01-03",end_date:"2025-01-06",returns:{EXAMPLE:-0.01}}]},
      initial_weights:{EXAMPLE:1}, weight_decision_date:"2025-01-02",
    }});
  const name = `Replay check ${original.run_id}`;
  await page.goto("/research-lab");
  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Saved research runs" }).click();
  await page.getByRole("button", { name: `Open run ${original.run_id}`, exact: true }).click();
  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Named research presets" }).click();
  await page.getByLabel("New preset name").fill(name);
  await page.getByRole("button", { name: `Save run ${original.run_id} as a new preset` }).click();
  await expect(page.getByRole("button", {name: `Replay ${name} v1`, exact:true})).toBeVisible();
  await page.reload();
  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Named research presets" }).click();
  await page.getByRole("button", {name: `Replay ${name} v1`, exact:true}).click();
  const comparison = page.getByRole("region", {name:"Preset replay comparison"});
  await expect(comparison.getByText(/Output hashes match/)).toBeVisible();
  await expect(comparison.getByText(original.manifest.input_sha256)).toBeVisible();
  await comparison.getByRole("button", {name:/Open replay run/}).click();
  await expect(page.getByRole("region", {name:"Saved research result"})).toBeVisible();
  await expect(page.getByRole("region", {name:"Saved replay provenance"}).getByText(/Output hashes match/)).toBeVisible();
});
