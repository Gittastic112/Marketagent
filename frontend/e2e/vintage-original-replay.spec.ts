import {expect, test} from "@playwright/test";
import {openResearchPanel, signIn} from "./helpers";

test("retained Chicago Fed observations expose partial and complete page coverage", async ({page}) => {
  const documentId = process.env.E2E_NFCI_VINTAGE_DOCUMENT;
  test.skip(!documentId, "Requires the retained December 2, 2026 NFCI vintage in a disposable database.");
  await signIn(page);
  await page.goto("/research-lab");
  const sourcePanel = await openResearchPanel(page, "Source and document adapters");
  await sourcePanel.getByLabel("Source action").selectOption("fred-vintage");
  await sourcePanel.getByLabel("FRED series ID").fill("NFCI");
  await sourcePanel.getByLabel("Public-information cutoff").fill("2026-12-02");
  await sourcePanel.getByLabel("Observation start").fill("2025-01-03");
  await sourcePanel.getByLabel("Observation end").fill("2026-11-27");
  await sourcePanel.getByLabel("Stored vintage document ID", {exact:false}).fill(documentId!);
  const report = sourcePanel.getByRole("region", {name:"Economic series basis"});
  for (const [pages, expected, status] of [[1,1000,"partial"], [10,3977,"success"]] as const) {
    await sourcePanel.getByLabel("Maximum pages").fill(String(pages));
    const response = page.waitForResponse(r => r.url().endsWith("/source-adapters/fred-vintage") && r.request().method() === "POST");
    await sourcePanel.getByRole("button", {name:"Run fred vintage observations"}).click();
    const reply = await response;
    expect(reply.ok(), await reply.text()).toBeTruthy();
    const {data} = await reply.json();
    expect(data.fetched_count).toBe(expected);
    expect(data.status).toBe(status);
    expect(data.details.pages_complete).toBe(pages === 10);
    await expect(report.getByText(/Source retrieved/)).toContainText(/Replayed/);
    if (pages === 1) await expect(report.getByText(/Incomplete page coverage/)).toBeVisible();
    else await expect(report.getByText(/100 numeric/)).toBeVisible();
  }
});

test("GDP advance estimate, later revision and pre-release absence match stored originals", async ({page}) => {
  const advance = process.env.E2E_GDP_ADVANCE_DOCUMENT;
  const revised = process.env.E2E_GDP_REVISED_DOCUMENT;
  const empty = process.env.E2E_GDP_PRERELEASE_DOCUMENT;
  test.skip(!advance || !revised || !empty, "Requires all three retained GDP vintages.");
  await signIn(page);
  await page.goto("/research-lab");
  const sourcePanel = await openResearchPanel(page, "Source and document adapters");
  await sourcePanel.getByLabel("Source action").selectOption("fred-vintage");
  await sourcePanel.getByLabel("FRED series ID").fill("GDP");
  await sourcePanel.getByLabel("Observation start").fill("2020-01-01");
  await sourcePanel.getByLabel("Observation end").fill("2020-01-01");
  await sourcePanel.getByLabel("Maximum pages").fill("1");
  const region = sourcePanel.getByRole("region", {name:"Economic series basis"});
  for (const [doc, mode, cutoff, reported] of [
    [advance!, "initial_release", "2020-06-30", "21537.94"],
    [revised!, "as_of", "2020-06-30", "21539.689"],
    [empty!, "as_of", "2020-04-01", ""],
  ]) {
    await sourcePanel.getByLabel("Vintage mode").selectOption(mode);
    await sourcePanel.getByLabel("Public-information cutoff").fill(cutoff);
    await sourcePanel.getByLabel("Stored vintage document ID", {exact:false}).fill(doc);
    await sourcePanel.getByRole("button", {name:"Run fred vintage observations"}).click();
    if (reported) {
      await region.getByText("Selected observations (1)",{exact:true}).click();
      await expect(region.getByRole("cell").filter({hasText:new RegExp("^" + reported.replace(".", "\\.") + "0*$")})).toBeVisible();
    } else {
      await expect(region.getByText("No observations are available for this selection.")).toBeVisible();
      await expect(sourcePanel.getByRole("region", {name:"Adapter execution receipt"}).getByRole("heading")).toHaveText(/unavailable/);
    }
  }
});

test("a holiday missing marker does not acquire a fabricated release date", async ({page}) => {
  const id = process.env.E2E_TREASURY_HOLIDAY_DOCUMENT;
  test.skip(!id, "Requires the retained Treasury holiday response.");
  await signIn(page);
  await page.goto("/research-lab");
  const sourcePanel = await openResearchPanel(page, "Source and document adapters");
  await sourcePanel.getByLabel("Source action").selectOption("fred-vintage");
  await sourcePanel.getByLabel("FRED series ID").fill("DGS10");
  await sourcePanel.getByLabel("Public-information cutoff").fill("2020-12-31");
  await sourcePanel.getByLabel("Observation start").fill("2020-12-25");
  await sourcePanel.getByLabel("Observation end").fill("2020-12-25");
  await sourcePanel.getByLabel("Maximum pages").fill("1");
  await sourcePanel.getByLabel("Stored vintage document ID", {exact:false}).fill(id!);
  await sourcePanel.getByRole("button", {name:"Run fred vintage observations"}).click();
  const region = sourcePanel.getByRole("region", {name:"Economic series basis"});
  await expect(region.getByText(/0 numeric.*1 missing/)).toBeVisible();
  await region.getByText("Selected observations (1)", {exact:true}).click();
  await expect(region.getByRole("cell", {name:"Missing",exact:true})).toBeVisible();
  await expect(region.getByRole("cell", {name:"Release date unavailable"})).toBeVisible();
});
