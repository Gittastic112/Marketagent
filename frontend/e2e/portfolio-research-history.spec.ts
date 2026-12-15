import {expect, test, type Page} from "@playwright/test";
import {signIn} from "./helpers";

const portfolio = process.env.E2E_SAMPLE_RESEARCH_PORTFOLIO;
const cutoff = process.env.E2E_SAMPLE_RESEARCH_KNOWN_AT;
test.skip(!portfolio || !cutoff, "Requires the staged four-company Sample and its evidence cutoff.");

async function openSample(page:Page, known = cutoff!) {
  await signIn(page);
  await page.goto(`/portfolio/${portfolio}`);
  await page.getByRole("link",{name:"Research portfolio history"}).click();
  await expect(page.getByLabel("Portfolio history source")).toHaveValue(portfolio!);
  await page.getByLabel("History start").fill("2026-12-03");
  await page.getByLabel("History end").fill("2026-12-07");
  const localValue = known.replace(/(?:Z|\+00:00)$/, "").replace(/(T\d\d:\d\d):00$/, "$1");
  await page.getByLabel("Evidence known by").fill(localValue);
  await page.getByRole("button",{name:"Inspect portfolio history"}).click();
  return page.getByRole("region",{name:"Portfolio history preview"});
}

test("recorded Sample cash and holdings reproduce both intervals and the frozen report", async ({page}) => {
  const preview = await openSample(page);
  const intervals = preview.getByRole("region",{name:"Portfolio valuation intervals"});
  await expect(intervals.getByText(/44,341\.4086 to 43,299\.1099/)).toBeVisible();
  await expect(intervals.getByText(/43,299\.1099 to 43,492\.3852/)).toBeVisible();
  await expect(intervals.getByText("Benchmark Unavailable", {exact:false}).first()).toBeVisible();
  await preview.getByText("Price and FX originals (12)").click();
  const sources = preview.getByRole("region",{name:"Portfolio price and FX source rows"});
  await expect(sources.getByRole("row")).toHaveCount(13);
  await expect(sources.getByRole("link").first()).toHaveAttribute("href",/^https:/);
  await preview.getByText("Input fingerprint and notes").click();
  const fingerprint = await preview.locator("code").innerText();
  await preview.getByRole("button",{name:"Save portfolio research run"}).click();
  const saved = page.getByRole("region",{name:"Saved research result"});
  await expect(saved.getByText("Recorded sample portfolio NAV and cash activity",{exact:true})).toBeVisible();
  await expect(saved.getByRole("region",{name:"Portfolio calculation basis"}).locator("code")).toHaveText(fingerprint);
  const metric = saved.getByRole("row",{name:/total return/});
  await expect(metric).toContainText("-1.91%");
  await saved.getByText("Saved period contributions").click();
  await expect(saved.getByRole("region",{name:"Saved portfolio contributions"}).getByRole("row")).toHaveCount(3);
  const url = await saved.getByRole("link",{name:/Download saved inputs/}).getAttribute("href");
  const download = await page.request.get(url!);
  expect(download.ok()).toBeTruthy();
  expect(await download.text()).toContain(fingerprint);
  await page.reload();
  await expect(page.getByLabel("History start")).toHaveValue("2026-12-03");
  await expect(page.getByLabel("Evidence known by")).toHaveValue(/^2026-12-/);
});

test("hypothetical runs keep the decision date and require permission to use retrospective weights",async ({page}) => {
  const preview = await openSample(page);
  const saved = page.getByRole("region",{name:"Saved research result"});
  const calculate = preview.getByRole("button",{name:"Save portfolio research run"});
  await preview.getByLabel("Portfolio calculation").selectOption("allocation");
  await calculate.click();
  await expect(saved.getByText("Calculation held")).toBeVisible();
  await expect(saved.getByText("opening weights first observed later")).toBeVisible();
  await preview.getByLabel("Allocation basis").selectOption("equal_weight");
  await preview.getByText("Set allocation limits",{exact:true}).click();
  const cap = preview.getByRole("spinbutton",{name:/Maximum weight for /}).first();
  const cappedAsset = (await cap.getAttribute("aria-label"))!.slice("Maximum weight for ".length);
  await cap.fill("10");
  await calculate.click();
  await expect(saved.getByText("Calculated",{exact:true})).toBeVisible();
  const allocation = saved.getByRole("region",{name:"Hypothetical allocation weights"});
  await expect(allocation.getByRole("row").filter({has:page.getByRole("rowheader",{name:cappedAsset,exact:true})})).toContainText("10%");
  await preview.getByLabel("Portfolio calculation").selectOption("simulation");
  await preview.getByLabel("Allocation basis").selectOption("opening_weights");
  await preview.getByLabel("Allow a retrospective reconstruction").check();
  await calculate.click();
  await expect(saved.getByRole("heading",{name:/Saved simulation run/})).toBeVisible();
  await expect(saved.getByText("Hypothetical reconstruction using recorded opening weights",{exact:true})).toBeVisible();
});

test("evidence cutoff preceding the captures holds the report",async ({page}) => {
  const preview = await openSample(page,"2026-12-07T21:00:00Z");
  await preview.getByRole("button",{name:"Save portfolio research run"}).click();
  const saved = page.getByRole("region",{name:"Saved research result"});
  await expect(saved.getByText("Calculation held")).toBeVisible();
  await expect(saved.getByRole("row",{name:/total return/})).toHaveCount(0);
});

test("retry after a lost browser reply recovers the originally saved report",async ({page}) => {
  const preview = await openSample(page);
  const endpoint = "**/api/backend/api/research-lab/portfolio-history/*/runs";
  let savedId:number | undefined;
  await page.route(endpoint,async route => {
    const response = await route.fetch();
    expect(response.ok()).toBeTruthy();
    savedId = (await response.json()).data.run_id;
    await route.abort();
  },{times:1});
  const save = preview.getByRole("button",{name:"Save portfolio research run"});
  await save.click();
  await expect.poll(() => savedId ?? 0).toBeGreaterThan(0);
  await expect(page.getByText(/networkerror|failed to fetch|network request|could not be saved|unable to connect/i).filter({visible:true}).first()).toBeVisible();
  await save.click();
  await expect(page.getByRole("heading",{name:"Saved report run #" + savedId,exact:true})).toBeVisible();
});
