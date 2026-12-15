import {expect,test,type Page} from "@playwright/test";
import {backendData,signIn} from "./helpers";

const path = process.env.E2E_RESEARCH_MODEL_PATH;
test.skip(!path,"Requires the isolated two-version Alphabet model and retained ICICI annual report.");

async function modelVersions(page: Page) {
  const modelId = path!.split("/").at(-1);
  const rows = await backendData<{id: number}[]>(page, `/valuation-models/${modelId}/assumptions`);
  expect(rows).toHaveLength(2);
  return {latest:rows[0].id, historical:rows[1].id};
}

test("draft edits survive navigation only for the same saved version",async ({page}) => {
  await signIn(page);
  await page.goto(path!);
  const field = page.getByLabel("Reason for this version").filter({visible:true});
  await expect(field).toBeEditable();
  await field.fill("Verify independent cash flow evidence");
  await expect(page.getByText("Unsaved changes retained in this tab.",{exact:false})).toBeVisible();
  await page.getByRole("link",{name:/Back to Models/}).click();
  await expect(page).toHaveURL(path!.replace(/\/\d+$/,""));
  const {historical} = await modelVersions(page);
  await page.goto(path!+"?version="+historical);
  await expect(page.getByRole("main").getByText(/Viewing historical version/)).toBeVisible();
  await expect(page.getByLabel("Reason for this version")).toHaveCount(0);
  await page.getByRole("link",{name:"Return to latest version"}).click();
  await expect(page).toHaveURL(path!);
  await expect(field).toHaveValue("Verify independent cash flow evidence");
  await expect(page.getByText(/Restored unsaved changes for this version/)).toBeVisible();
  await page.getByRole("button",{name:"Discard unsaved changes"}).click();
  await expect(field).toHaveValue("");
});

test("saved-model panes resize, retain their width and stack on mobile",async ({page}) => {
  await signIn(page);
  await page.setViewportSize({width:1500,height:900});
  await page.goto(path!);
  const summary = page.getByText("Compare saved model, peers and sources",{exact:true}).filter({visible:true});
  await summary.click();
  const model = page.getByRole("region",{name:"Selected model version"});
  const width = (await model.boundingBox())!.width;
  const slider = page.getByRole("slider",{name:"Model pane width"});
  await slider.focus();
  await slider.press("End");
  expect((await model.boundingBox())!.width).toBeGreaterThan(width);
  await page.reload();
  await summary.click();
  await expect(slider).toHaveValue("65");
  const {latest} = await modelVersions(page);
  await expect(model).toContainText("assumption set #"+latest);
  await page.setViewportSize({width:390,height:840});
  const peers = page.getByRole("region",{name:"Saved model peer comparison"});
  await expect(slider).toBeHidden();
  expect((await peers.boundingBox())!.y).toBeGreaterThan((await model.boundingBox())!.y);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
});

test("retained original opens at its actual page and an out-of-range page is withheld",async ({page}) => {
  await signIn(page);
  const companyId = Number(process.env.E2E_RESEARCH_PDF_COMPANY);
  const model = await backendData<{id:number}>(page,`/companies/${companyId}/valuation-models`,{
    method:"POST",data:{company_id:companyId,name:"Mock Data source navigation",model_type:"fcff_dcf"}
  });
  await backendData(page,`/valuation-models/${model.id}/assumptions`,{method:"POST",
    data:{scenario:"Base",story_text:"Mock Data for original-page navigation",projection_years_count:5,starting_revenue:1000,
      current_operating_margin:.2,target_operating_margin:.22,tax_rate:.25,revenue_growth_years_json:{1:.05,2:.05,3:.05,4:.05,5:.05},
      sales_to_capital_ratio:2.5,starting_invested_capital:600,wacc_start:.1,wacc_terminal:.09,terminal_growth_rate:.02,
      terminal_roic:.12,cash:0,debt:0,diluted_shares:10,minority_interests:0,preferred_stock:0,employee_options_value:0,
      cash_flow_currency:"INR",discount_rate_currency:"INR"}});
  await page.goto(`/companies/${companyId}/valuation/${model.id}`);
  await page.getByText("Compare saved model, peers and sources",{exact:true}).filter({visible:true}).click();
  const source = page.getByRole("region",{name:"Saved model sources"});
  await source.getByText("Browse company filings").click();
  const filing = source.getByRole("option",{name:/ICICI Bank FY2026 financial statements/});
  await source.getByLabel("Company filing").selectOption(await filing.getAttribute("value") as string);
  const number = source.getByLabel("Original PDF page");
  await number.fill("140");
  const original = source.getByRole("link",{name:"Open original PDF at page 140"});
  await expect(original).toHaveAttribute("href",/\/asset\/content#page=140$/);
  const image = source.getByRole("img",{name:/Page 140 of/});
  await image.scrollIntoViewIfNeeded();
  await expect.poll(() => image.evaluate(el => (el as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
  await number.fill("212");
  await expect(source.getByText("Choose a page from 1 to 211.")).toBeVisible();
  await expect(original).toHaveCount(0);
});

test("Alphabet peer comparison ties its class, fiscal period and prices to the saved version",async ({page}) => {
  await signIn(page);
  await page.goto(path!);
  const summary = page.getByText("Compare saved model, peers and sources",{exact:true}).filter({visible:true});
  await summary.click();
  const peers = page.getByRole("region",{name:"Published peer comparison",exact:true});
  await expect(peers.getByText("Peer median 27.70×")).toBeVisible();
  await expect(peers.getByRole("row",{name:/GOOGL \(target\)/})).toContainText("26.59×");
  await peers.getByText("GOOGL sources",{exact:true}).click();
  await expect(peers.getByText(/10\.82 per diluted share/).first()).toBeVisible();
  await expect(peers.getByRole("link",{name:"Annual filing"}).first()).toHaveAttribute("href",/^https:\/\//);
  const {historical} = await modelVersions(page);
  await page.goto(path!+"?version="+historical);
  await summary.click();
  await expect(peers).toContainText("2026-12-06");
  await expect(peers.getByText(/Peer median/)).toHaveCount(0);
});
