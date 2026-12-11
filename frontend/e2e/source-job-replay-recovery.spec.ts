import { expect, test, type Page } from "@playwright/test";
import { backendData, signIn } from "./helpers";

/** Let the server commit, then simulate a network failure before the client can see the receipt. */
async function loseFirstReply(page: Page, pattern: string, keyField: string, resultField: string) {
  const attempts: Array<{ key: string; id: number }> = [];
  await page.route(pattern, async route => {
    const response = await route.fetch();
    expect(response.ok()).toBeTruthy();
    attempts.push({ key: route.request().postDataJSON()[keyField], id: (await response.json()).data[resultField] });
    if (attempts.length === 1) await route.abort("failed");
    else await route.fulfill({ response });
  });
  return attempts;
}

test("retry a committed lookup after reloading and follow the open job to completion", async ({ page }) => {
  await signIn(page);
  await page.goto("/research-lab");
  const attempts = await loseFirstReply(page, "**/api/data-adapters/jobs/openfigi", "idempotency_key", "id");
  const submit = async () => {
    await page.getByRole("main").locator("summary:visible").filter({ hasText: "Queued OpenFIGI lookups" }).click();
    await page.getByLabel("Ticker to queue").fill("INFY");
    await page.getByRole("button", { name: "Queue lookup" }).click();
  };
  await submit();
  await expect(page.getByRole("alert").filter({ hasText: /fetch|network/i })).toBeVisible();
  await page.reload();
  await submit();
  await expect.poll(() => attempts.length).toBe(2);
  expect(attempts[1]).toEqual(attempts[0]);
  const id = attempts[0].id;
  await page.getByLabel("Saved job number").fill(String(id));
  await page.getByRole("button", { name: "Open saved job" }).click();
  const detail = page.getByRole("region", { name: "Saved source job" });
  await expect(detail).toContainText("queued");
  await backendData(page, `/api/data-adapters/jobs/${id}/cancel`, { method: "POST", data: {} });
  await expect(detail).toContainText("cancelled", { timeout: 15_000 });
  await expect(detail.getByRole("button", { name: "Cancel saved job" })).toHaveCount(0);
});

test("retry a committed preset replay after a reload without creating another run", async ({ page }) => {
  await signIn(page);
  const original = await backendData<{ run_id: number; manifest: { input_sha256: string } }>(
    page, "/api/research-lab/simulation", { method: "POST", data: {
      dataset: { base_currency: "USD", return_basis: "price_return", source_label: "Mock Data for recovery",
        assets: [{ key: "A", ticker: "A", currency: "USD" }],
        observations: [
          { start_date: "2025-01-02", end_date: "2025-01-03", returns: { A: 0.01 } },
          { start_date: "2025-01-03", end_date: "2025-01-06", returns: { A: 0.02 } },
        ] },
      initial_weights: { A: 1 }, weight_decision_date: "2025-01-02",
    } });
  const name = `Recovery ${original.run_id}`;
  const preset = await backendData<{ id: number }>(page, "/api/research-lab/presets", {
    method: "POST", data: { name, run_id: original.run_id, input_sha256: original.manifest.input_sha256 },
  });
  const attempts = await loseFirstReply(page, `**/api/research-lab/presets/${preset.id}/replay`, "request_key", "run_id");
  await page.goto("/research-lab");
  const submit = async () => {
    await page.getByRole("main").locator("summary:visible").filter({ hasText: "Named research presets" }).click();
    await page.getByRole("button", { name: `Replay ${name} v1`, exact: true }).click();
  };
  await submit();
  await expect(page.getByRole("alert").filter({ hasText: /fetch|network/i })).toBeVisible();
  await page.reload();
  await submit();
  await expect(page.getByRole("region", { name: "Preset replay comparison" })).toContainText("Output hashes match");
  expect(attempts).toHaveLength(2);
  expect(attempts[1]).toEqual(attempts[0]);
});
