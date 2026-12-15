import {expect, test} from "@playwright/test";
import {backendData, openResearchPanel, signIn} from "./helpers";

test("corrected issuer remarks retain the original, private review and adjustable worker schedule", async ({page}) => {
  const company = process.env.E2E_BALLY_TRANSCRIPT_COMPANY;
  test.skip(!company, "Requires the four retained SEC exhibits for Bally's two public calls.");
  await signIn(page);
  const path = `/api/companies/${company}/source-adapters/transcript-research`;
  const stored = await backendData<{schedule:{enabled:boolean; overlap_days:number}}>(page, path);
  expect(stored.schedule.enabled, "Run against a disposable account with polling off.").toBe(false);
  await page.goto("/research-lab");
  const sourcePanel = await openResearchPanel(page, "Source and document adapters");
  await sourcePanel.getByLabel("Source action").selectOption("transcript");
  await sourcePanel.getByLabel("Company for source evidence").selectOption(company!);
  const panel = sourcePanel.getByRole("region", {name:"Issuer transcript editions"});
  await panel.getByLabel("Filing cutoff").fill("2007-03-16");
  await panel.getByLabel("Days to recheck").fill("365");
  await panel.getByLabel("Replay stored originals").check();
  await panel.getByLabel("Publication time cutoff in UTC (optional)").fill("17:00:00");
  await panel.getByRole("button", {name:"Check issuer transcript filings"}).click();
  await expect(panel.getByText(/Showing editions public by 2007-03-16T17:00/)).toBeVisible();
  const march = panel.locator("details").filter({has:page.locator("summary").filter({hasText:"2007-03-15"})}).first();
  await march.locator(":scope > summary").click();
  await expect(march.getByRole("region", {name:"Transcript edition 1",exact:true})).toBeVisible();
  await expect(march.getByRole("region", {name:"Transcript edition 2",exact:true})).toHaveCount(0);

  await panel.getByLabel("Publication time cutoff in UTC (optional)").fill("21:00:00");
  await panel.getByRole("button", {name:"Check issuer transcript filings"}).click();
  await expect(panel.getByText(/Showing editions public by 2007-03-16T21:00/)).toBeVisible();
  if (!(await march.evaluate((el:HTMLDetailsElement) => el.open))) await march.locator(":scope > summary").click();
  const corrected = march.getByRole("region", {name:"Transcript edition 2",exact:true});
  const passage = corrected.locator("details").filter({has:page.locator("p").filter({hasText:"two underperforming clubs"})}).first();
  await passage.locator(":scope > summary").click();
  await passage.getByLabel("Passage classification").selectOption("historical");
  await passage.getByLabel("Review note (optional)").fill("Checked the corrected number against the retained issuer filing.");
  await passage.getByRole("button", {name:"Save passage review"}).click();
  await expect(panel.getByText("Review saved for this passage and edition.")).toBeVisible();
  const history = await backendData<{reviews:{classification:string; note:string; numeric_assumption_allowed:boolean}[]}>(page,path);
  expect(history.reviews.some(r => r.classification === "historical" && r.note.startsWith("Checked the corrected number") && r.numeric_assumption_allowed === false)).toBe(true);
  await panel.getByText("Compare passages across calls", {exact:true}).click();
  await expect(panel.getByRole("link", {name:"Earlier passage"}).first()).toHaveAttribute("href", /#transcript-/);
  try {
    await panel.getByLabel("Enable transcript polling").check();
    await panel.getByRole("button", {name:"Save transcript schedule"}).click();
    await expect(panel.getByText(/Next scheduled check/)).toBeVisible();
  } finally {
    await panel.getByLabel("Enable transcript polling").uncheck();
    await panel.getByRole("button", {name:"Save transcript schedule"}).click();
    await expect.poll(async () => (await backendData<typeof stored>(page,path)).schedule.enabled).toBe(false);
  }
});
