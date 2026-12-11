import { expect, test } from "@playwright/test";
import { signIn } from "./helpers";

test("read a corrected security symbol as known on two dates and trace a special session", async ({ page }) => {
  await signIn(page);
  await page.goto("/research-lab");
  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Historical security identity" }).click();
  await page.getByLabel("Security identifier", { exact: true }).fill("SEVCF");
  await page.getByLabel("Trading date").fill("2024-04-25");
  await page.getByLabel("Evidence public by").fill("2024-04-25");
  await page.getByRole("button", { name: "Look up security history" }).click();
  const identity = page.getByRole("region", { name: "Historical security result" });
  await expect(identity.getByRole("heading")).toHaveText("No reviewed match");
  await page.getByLabel("Evidence public by").fill("2024-04-26");
  await page.getByRole("button", { name: "Look up security history" }).click();
  await expect(identity.getByRole("heading")).toHaveText("One matching security");
  await expect(identity.getByText(/SEVCF · Venue unverified/)).toBeVisible();
  await identity.getByText("Earlier versions of matching records").click();
  await expect(identity.getByText(/SEVC · Venue unverified/)).toBeVisible();
  await expect(identity.getByRole("link").first()).toHaveAttribute("href", /sec\.gov/);

  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Market, identity and calendar adapters" }).click();
  await page.getByLabel("Data action").selectOption("calendar");
  await page.getByLabel("Exchange calendar", { exact: true }).selectOption("XNSE");
  await page.getByLabel("Requested start date").fill("2026-11-08");
  await page.getByLabel("Requested end date").fill("2026-11-08");
  await page.getByLabel("Exchange notices public by (optional)").fill("2026-01-01");
  const submit = page.getByRole("button", { name: "Run exchange calendar" });
  await submit.click();
  const calendar = page.getByRole("region", { name: "Exchange notice coverage" });
  await expect(calendar.getByText(/2026-11-08 · times pending/)).toBeVisible();
  await page.getByLabel("Exchange notices public by (optional)").fill("2026-11-08");
  await submit.click();
  await expect(calendar.getByRole("link", { name: "NSE/CMTR/76941" })).toHaveAttribute("href", /CMTR76941\.pdf$/);
  await expect(calendar.getByText(/2026-11-08 · scheduled/)).toBeVisible();
});

test("separate same-symbol listings by venue at mobile width", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page);
  await page.goto("/research-lab");
  await page.getByRole("main").locator("summary:visible").filter({ hasText: "Historical security identity" }).click();
  await page.getByLabel("Security identifier", { exact: true }).fill("INFY");
  await page.getByLabel("Trading date").fill("2026-12-07");
  await page.getByLabel("Evidence public by").fill("2026-12-07");
  const submit = page.getByRole("button", { name: "Look up security history" });
  const result = page.getByRole("region", { name: "Historical security result" });
  await submit.click();
  await expect(result.getByRole("heading", { name: "Multiple matches" })).toBeVisible();
  for (const venue of ["XNYS", "XNSE", "XBOM"]) {
    await expect(result.getByText(new RegExp("INFY · " + venue))).toBeVisible();
  }
  await page.getByLabel("Market identifier code (optional)").fill("XNYS");
  await submit.click();
  await expect(result.getByRole("heading", { name: "One matching security" })).toBeVisible();
  await expect(result.getByText(/INFY · XNYS/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
