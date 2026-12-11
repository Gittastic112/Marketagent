import {expect,test} from "@playwright/test";
import {signIn} from "./helpers";

test("reruns the packaged source-review evaluation and reopens the saved report",async ({page}) => {
  await signIn(page);
  const historyPath = "**/api/backend/evaluations/runs";
  await page.route(historyPath, route => route.fulfill({status:503, json:{detail:"Controlled history outage"}}));
  await page.goto("/evaluations");
  await expect(page.getByRole("alert").filter({hasText:"Saved evaluation history is unavailable"})).toBeVisible();
  await expect(page.getByText("No saved financial evaluation runs.")).toHaveCount(0);
  await expect(page.getByText("No saved AI evaluation runs.")).toHaveCount(0);
  await expect(page.getByRole("button",{name:"Load source basis"})).toBeEnabled();
  const execute = page.getByRole("button",{name:"Run source review evaluation"});
  const saved = page.waitForResponse(response => response.request().method()==="POST" &&
    new URL(response.url()).pathname.endsWith("/evaluations/ai/brief-source/runs"));
  await execute.click();
  const response = await saved;
  expect(response.status()).toBe(201);
  const receipt = (await response.json()).data;
  const report = page.getByRole("region",{name:"Saved AI evaluation report"});
  await expect(report).toContainText("brief-source-v3");
  await expect(report).toContainText("brief-source-offline-v1");
  const results = report.getByRole("region",{name:"Source review evaluation cases"});
  await expect(results).toContainText("retained public input");
  await expect(results).toContainText("controlled fixture");
  await expect(results).toContainText("retained mock input");
  await expect(results.getByRole("row")).toHaveCount(receipt.report_json.counts.total + 1);
  expect(receipt.report_json.cases.filter((row:{original_prompt_matches:boolean|null})=>row.original_prompt_matches)).toHaveLength(6);
  await report.getByText("Evaluation fingerprints and limitations").click();
  const hashes = report.locator("details").filter({has:page.getByText("Evaluation fingerprints and limitations",{exact:true})}).locator("code");
  const digest = await hashes.last().innerText();
  expect(digest).toMatch(/^[a-f0-9]{64}$/);
  expect(digest).toBe(receipt.report_json.report_sha256);
  const selection = page.getByRole("combobox",{name:/^Saved AI evaluation/});
  const id = await selection.inputValue();
  expect(id).toBe(String(receipt.id));
  await page.unroute(historyPath);
  const restored = page.waitForResponse(response => response.request().method()==="GET" &&
    new URL(response.url()).pathname.endsWith("/evaluations/runs"));
  await page.getByRole("button",{name:"Retry saved history"}).click();
  expect((await restored).status()).toBe(200);
  await expect(page.getByText("Saved evaluation history is unavailable.",{exact:false})).toHaveCount(0);
  await expect(selection).toHaveValue(id);
  await page.reload();
  await selection.selectOption(id);
  await report.getByText("Evaluation fingerprints and limitations").click();
  await expect(hashes.last()).toHaveText(digest);
  console.info("AI_EVALUATION_BROWSER_RECEIPT", JSON.stringify({id:receipt.id,suite_sha256:receipt.report_json.suite_sha256,
    report_sha256:digest,counts:receipt.report_json.counts,new_external_calls:receipt.report_json.new_external_calls,
    controlled_history_outage:503,recovered_history_status:200}));
});
