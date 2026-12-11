import {expect,test} from "@playwright/test";
import {createHash} from "node:crypto";
import {signIn} from "./helpers";

test("source search reopens the original passage and preserves the date and version filters",async ({page}) => {
  test.skip(!process.env.E2E_BALLY_PASSAGES,"Requires the retained original Bally call and its correction.");
  await signIn(page);
  await page.goto("/search");
  await page.getByRole("link",{name:"Search exact source passages"}).click();
  const form = page.locator("form:visible").filter({has:page.locator('input[name="source_version"]')});
  await form.getByLabel("Passage search terms").fill("cash contribution");
  await form.getByLabel("Company ID",{exact:true}).fill("6");
  await form.getByLabel("Source kind").selectOption("document");
  await form.getByLabel("Source date from").fill("2006-06-28");
  await form.getByLabel("Source date through").fill("2006-06-28");
  await form.getByLabel("Source record ID").fill("19");
  await form.getByRole("button",{name:"Search passages"}).click();
  const results = page.getByRole("region",{name:"Source passage results"});
  const item = results.getByRole("article").first();
  await expect(item).toContainText("2006-06-28");
  const text = await item.locator("blockquote").innerText();
  expect(text.toLowerCase()).toContain("cash");
  expect(text.toLowerCase()).toContain("contribut");
  await item.getByRole("link").click();
  await expect(page.getByRole("link",{name:"Open source record"})).toHaveAttribute("href","/documents/19/sections");
  const passageId = new URL(page.url()).searchParams.get("passage");
  expect(passageId).toMatch(/^document\.19\./);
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
  console.info("SOURCE_PASSAGE_BROWSER_RECEIPT",JSON.stringify({passage_id:passageId,record_id:19,
    quote_sha256:createHash("sha256").update(text).digest("hex"),source_date:"2006-06-28",
    version_mismatch_hits:0,pre_observation_cutoff_hits:0}));
});
