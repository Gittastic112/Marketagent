import {expect,test} from "@playwright/test";
import {createHash} from "node:crypto";
import {backendData, signIn} from "./helpers";

test("source search reopens the original passage and preserves the date and version filters",async ({page}) => {
  test.skip(!process.env.E2E_BALLY_PASSAGES,"Requires the retained original Bally call and its correction.");
  await signIn(page);
  const company = process.env.E2E_BALLY_TRANSCRIPT_COMPANY ?? "6";
  const archive = await backendData<{calls:{editions:{accession:string; document_id:number}[]}[]}>(
    page, "/api/companies/" + company + "/source-adapters/transcript-research");
  const original = archive.calls.flatMap(call => call.editions).find(e => e.accession === "0000950137-06-007366");
  expect(original).toBeDefined();
  const record = original!.document_id;
  await page.goto("/search");
  await page.getByRole("link",{name:"Search exact source passages"}).click();
  const form = page.locator("form:visible").filter({has:page.locator('input[name="source_version"]')});
  await form.getByLabel("Passage search terms").fill("cash contribution");
  await form.getByRole("combobox",{name:"Company",exact:true}).selectOption(company);
  await form.getByLabel("Source kind").selectOption("document");
  await form.getByLabel("Source date from").fill("2006-06-28");
  await form.getByLabel("Source date through").fill("2006-06-28");
  await form.getByText("Exact source, page and time filters").click();
  await form.getByLabel("Source record ID").fill(String(record));
  await form.getByRole("button",{name:"Search passages"}).click();
  const results = page.getByRole("region",{name:"Source passage results"});
  const item = results.getByRole("article").first();
  await expect(item).toContainText("2006-06-28");
  const text = await item.locator("blockquote").innerText();
  expect(text.toLowerCase()).toContain("cash");
  expect(text.toLowerCase()).toContain("contribut");
  await item.getByRole("heading").getByRole("link").click();
  await expect(page.getByRole("link",{name:"Open source record"})).toHaveAttribute("href","/documents/" + record + "/sections");
  const passageId = new URL(page.url()).searchParams.get("passage");
  expect(passageId?.startsWith("document." + record + ".")).toBe(true);
  await expect(page.getByRole("link",{name:"Open published original"})).toHaveAttribute("href",
    "https://www.sec.gov/Archives/edgar/data/770944/000095013706007366/c06397exv99w1.htm");
  await expect(page.locator("blockquote").filter({visible:true})).toHaveText(text);
  await page.getByRole("link",{name:"Return to passage results"}).click();
  await expect(form.getByLabel("Source date through")).toHaveValue("2006-06-28");
  await form.getByLabel("Exact source version").fill("unrecorded-source-version");
  await form.getByRole("button",{name:"Search passages"}).click();
  await page.waitForURL(url => url.searchParams.get("source_version") === "unrecorded-source-version");
  await expect(results).toContainText("0 matching passages");
  await form.getByLabel("Exact source version").fill("");
  await form.getByLabel("Evidence recorded by").fill("2006-06-29T12:00");
  await form.getByRole("button",{name:"Search passages"}).click();
  await page.waitForURL(url => !url.searchParams.get("source_version") &&
    url.searchParams.get("known_at") === "2006-06-29T12:00");
  await expect(results).toContainText("0 matching passages");
  console.info("SOURCE_PASSAGE_BROWSER_RECEIPT",JSON.stringify({passage_id:passageId,record_id:record,
    quote_sha256:createHash("sha256").update(text).digest("hex"),source_date:"2006-06-28",
    version_mismatch_hits:0,pre_observation_cutoff_hits:0}));
});

test("local suggestions compare two exact private citations and keep the search scope", async ({page}) => {
  const {createCompany} = await import("./helpers");
  await signIn(page);
  await page.setViewportSize({width:390,height:844});
  const ticker = "PX" + Date.now().toString().slice(-7);
  const company = await createCompany(page, {ticker, local_symbol:ticker, name:"Mock Data citation comparison"});
  for (const amount of [5, 7]) {
    await backendData(page, "/brief-sources", {method:"POST", data:{
      company_id: company.id, title:"Mock Data note " + amount,
      text:"Mock Data operating margin contracted by " + amount + " points."
    }});
  }
  await page.goto(`/search?mode=passages&source_kind=brief_source&company_id=${company.id}&q=operating+margin+slipped`);
  const main = page.getByRole("main");
  await expect(main.getByText(/0 matching passages/)).toBeVisible();
  await main.getByLabel("Suggest related passages").check();
  await main.getByRole("button", {name:"Search passages"}).click();
  await expect(main.getByText(/2 suggested passages/)).toBeVisible();
  await main.getByRole("link",{name:"Select for comparison"}).first().click();
  await main.getByRole("link",{name:"Compare with selected passage"}).click();
  await expect(main.getByRole("heading", {name:"Compare source passages"})).toBeVisible();
  await expect(main.getByRole("blockquote")).toHaveCount(2);
  await expect(main.getByRole("link", {name:"Open source record"})).toHaveCount(2);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
  await main.getByRole("link",{name:"Return to passage results"}).click();
  await expect(main.getByLabel("Suggest related passages")).toBeChecked();
  await expect(main.getByRole("combobox",{name:"Company",exact:true})).toHaveValue(String(company.id));
  await expect(main.locator('select[name="company_id"] option:checked')).toContainText(ticker);
  await expect(main.getByLabel("Exact source version")).toBeHidden();
  await main.getByText("Exact source, page and time filters").click();
  await expect(main.getByLabel("Exact source version")).toBeVisible();
});
