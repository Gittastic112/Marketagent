import {expect, test} from "@playwright/test";
import { signIn, openResearchPanel } from "./helpers";

test("dated issuer evidence separates split mechanics, dividends and the publication cutoff", async ({page}) => {
  await signIn(page);
  await page.goto("/research-lab");
  const eventsPanel = await openResearchPanel(page, "Issuer actions and market interruptions");
  await eventsPanel.getByLabel("Listing ticker", {exact:true}).fill("NVDA");
  await eventsPanel.getByLabel("Listing MIC", {exact:true}).fill("XNAS");
  await eventsPanel.getByLabel("Events from").fill("2024-06-01");
  await eventsPanel.getByLabel("Events through").fill("2024-06-30");
  await eventsPanel.getByLabel("Sources public by").fill("2024-06-30");
  const find = page.getByRole("button", {name:"Find market evidence"});
  await find.click();
  const result = page.getByRole("region", {name:"Dated market evidence"});
  await expect(result.getByRole("heading", {name:"10 for 1 share split"})).toBeVisible();
  await expect(result.getByRole("heading", {name:/USD 0\.01.*dividend per share/})).toBeVisible();
  await expect(result.getByText("2024-06-28", {exact:true})).toBeVisible();
  const issuerLink = result.getByRole("link").first();
  await expect(issuerLink).toHaveAttribute("href", /^https:\/\//);
  await eventsPanel.getByLabel("Sources public by").fill("2024-05-01");
  await find.click();
  await expect(result.getByText("No reviewed event matches this listing and date range.")).toBeVisible();
});

test("market interruption retains halt and resumption within a trading session", async ({page}) => {
  await signIn(page);
  await page.goto("/research-lab");
  const eventsPanel = await openResearchPanel(page, "Issuer actions and market interruptions");
  await eventsPanel.getByLabel("Listing ticker", {exact:true}).fill("NVDA");
  await eventsPanel.getByLabel("Listing MIC", {exact:true}).fill("XNAS");
  await eventsPanel.getByLabel("Events from").fill("2013-08-22");
  await eventsPanel.getByLabel("Events through").fill("2013-08-22");
  await eventsPanel.getByLabel("Sources public by").fill("2013-09-30");
  await page.getByRole("button", {name:"Find market evidence"}).click();
  const result = page.getByRole("region", {name:"Dated market evidence"});
  await expect(result.getByRole("heading", {name:"Trading interruption · 2013-08-22"})).toBeVisible();
  await expect(result.getByText("All affected symbols halted by")).toBeVisible();
  await expect(result.getByText("General resumption")).toBeVisible();
  await expect(result.getByRole("link").first()).toHaveAttribute("href", /nasdaqtrader\.com|nasdaq\.com/);
});

test("historical regime context excludes undated inputs and opens without current input controls", async ({page}) => {
  await signIn(page);
  await page.goto("/portfolio/regime");
  await page.getByLabel("Market context as of").filter({visible:true}).fill("2020-04-01");
  await page.getByRole("button", {name:"View dated market context"}).click();
  await expect(page).toHaveURL(/as_of=2020-04-01/);
  await expect(page.locator("main p:visible").filter({hasText:"Market context as of 2020-04-01. Missing historical inputs stay excluded."})).toBeVisible();
  await expect(page.getByRole("heading", {name:"Submit Metric Data"})).toHaveCount(0);
  await page.getByRole("link", {name:"Return to current market context"}).click();
  await expect(page.getByRole("heading", {name:"Submit Metric Data"})).toBeVisible();
});
