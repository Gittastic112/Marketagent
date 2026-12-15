import AxeBuilder from "@axe-core/playwright";
import {expect, test} from "@playwright/test";
import {readFileSync} from "node:fs";
import path from "node:path";
import {backendData, createCompany, signIn} from "./helpers";

test.use({viewport:{width:1366,height:850}});

test("Today to a dated note, failed source, explicit retry, history and opt-in replay",async({page})=>{
  await signIn(page);
  const companies=await backendData<{id:number;ticker:string}[]>(page,"/companies");
  const id=companies.find(c=>c.ticker==="E2EFIRST")!.id;
  const path="/workspace/"+id;
  const before=await backendData<{notes:unknown[]}>(page,path);
  const prior=await backendData<{personal_days:number}>(page,"/workspace/sessions");
  await page.goto("/?review_state=needs_review&review_domain=financial");
  await page.getByRole("link",{name:"Research workspace",exact:true}).click();
  const company=page.getByRole("combobox",{name:"Company",exact:true});
  await company.selectOption(String(id));
  await page.getByRole("button",{name:"Apply",exact:true}).click();
  await expect(page).toHaveURL(new RegExp("workspace\\?.*company_id="+id+"(&|$)"));
  const area=page.getByRole("region",{name:"Dated evidence"});
  const open=area.getByRole("button",{name:"Inspect source",exact:true});
  await area.getByRole("combobox",{name:"Show"}).selectOption("changes");
  await expect(area).toContainText("Mock Data");
  await expect(area.getByRole("button",{name:"Inspect prior source"})).toBeVisible();
  const route="**/api/backend/workspace/"+id+"/source/**";
  await page.route(route,r=>r.abort());
  await open.focus();
  await page.keyboard.press("Enter");
  const drawer=page.getByRole("dialog",{name:"Source evidence"});
  await expect(drawer.getByRole("alert")).toContainText("Source unavailable");
  await page.unroute(route);
  await drawer.getByRole("button",{name:"Try again"}).click();
  await expect(drawer).toContainText("Observed locally");
  const popup=page.waitForEvent("popup");
  await drawer.getByText("Full-page evidence").click();
  const detail=await popup;
  await expect(detail.getByRole("heading",{name:"Source evidence"})).toBeVisible();
  await detail.close();
  await page.keyboard.press("Escape");
  await expect(open).toBeFocused();
  await page.reload();
  await expect(area.getByRole("combobox",{name:"Show"})).toHaveValue("changes");
  await page.getByRole("main").locator("summary:visible").filter({hasText:"Optional research study"}).click();
  await expect(page.getByRole("button",{name:"Start timer"})).toBeDisabled();
  await page.getByRole("checkbox",{name:"I consent to recording this task locally"}).check();
  await page.getByRole("combobox",{name:"Task",exact:true}).selectOption("correction");
  await page.getByRole("button",{name:"Start timer"}).click();
  await page.getByRole("button",{name:"Mark first material issue"}).click();
  const note=page.getByRole("region",{name:"Decision note"});
  await note.getByRole("checkbox",{name:/Keep a draft/}).check();
  await note.getByRole("button",{name:"Keep assumption"}).click();
  await note.getByLabel("Working assumption").fill("Mock Data retained assumption");
  await note.getByLabel("Why keep").fill("PRIVATE DRAFT");
  await note.getByLabel("Portfolio implication").fill("Check exposure separately");
  await note.getByLabel("What would").fill("Recheck next filing");
  await note.getByRole("combobox",{name:"Contrary evidence"}).selectOption({index:1});
  await page.reload();
  await note.getByRole("button",{name:"Restore tab draft"}).click();
  await expect(note.getByLabel("Why keep")).toHaveValue("PRIVATE DRAFT");
  await page.getByRole("main").locator("summary:visible").filter({hasText:"Optional research study"}).click();
  await expect(page.getByText("Timer started",{exact:true})).toBeVisible();
  await expect(page.getByText(/First issue at/)).toBeVisible();
  await page.getByLabel("Interruptions",{exact:true}).fill("2");
  await page.getByLabel("Repeated decisions",{exact:true}).fill("3");
  await note.getByRole("button",{name:"Preview note"}).click();
  const preview=page.getByRole("article",{name:"Note preview"});
  await expect(preview).toContainText("PRIVATE DRAFT");
  await expect(preview).toContainText("Local note only");
  await expect(preview.getByRole("button",{name:"Export note CSV"})).toHaveCount(0);
  expect(page.url()).not.toContain("PRIVATE");
  const save="**/api/backend/workspace/"+id+"/notes";
  await page.route(save,async route=>{await route.fetch();await route.abort();});
  await page.getByRole("button",{name:"Save dated note"}).click();
  await expect(note).toContainText("Could not confirm");
  await page.unroute(save);
  await page.getByRole("button",{name:"Save dated note"}).click();
  await expect(note).toContainText("Note saved");
  expect((await backendData<{notes:unknown[]}>(page,path)).notes.length).toBe(before.notes.length+1);
  await page.getByRole("button",{name:"Finish and record"}).click();
  await expect(page.getByRole("status").filter({hasText:prior.personal_days+" personal days recorded"})).toBeVisible();
  await expect(page.getByRole("region",{name:"Task outcomes and defect ledger"})).toContainText("correction");
  await expect(page.getByRole("region",{name:"Research week"})).toContainText("2 interruptions · 3 repeated decisions");
  const history=page.getByRole("region",{name:"Note history"});
  await expect(history).toContainText("Next test · Recheck next filing");
  const savedUrl=new URL((await history.getByRole("link").first().getAttribute("href"))!,page.url());
  expect(savedUrl.searchParams.get("on")).toBe(await page.getByRole("main").getByLabel("Research date",{exact:true}).filter({visible:true}).inputValue());
  await page.reload();
  await expect(page.getByRole("article",{name:"Saved research note"})).toContainText("PRIVATE DRAFT");
  await expect(note.getByRole("button",{name:"Restore tab draft"})).toHaveCount(0);
  await page.getByRole("navigation",{name:"Breadcrumb"}).getByText("Today").click();
  await expect(page).toHaveURL(/review_domain=financial/);
});

test("onboarding, quiet research date, private source and limited laptop width",async({page})=>{
  await signIn(page);
  const companies=await backendData<{id:number;ticker:string}[]>(page,"/companies");
  const id=companies.find(c=>c.ticker==="BRIEFCMP")!.id;
  await page.goto("/research/workspace?company_id="+id);
  const evidence=page.getByRole("region",{name:"Dated evidence"});
  await evidence.getByRole("combobox",{name:"Show"}).selectOption("private");
  const opener=evidence.getByRole("button",{name:"Inspect source",exact:true});
  const source=page.getByRole("dialog",{name:"Source evidence"});
  await opener.click();
  await expect(source).toContainText("Local inspection only");
  await page.keyboard.press("Escape");
  await expect(source).toBeHidden();
  await expect(opener).toBeFocused();
  await page.setViewportSize({width:960,height:700});
  await page.evaluate(()=>{document.documentElement.style.zoom="1.25";});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1);
  const researchDate=page.getByRole("main").getByLabel("Research date",{exact:true}).filter({visible:true});
  await researchDate.fill("2020-01-01");
  await page.getByRole("button",{name:"Apply",exact:true}).click();
  await expect(researchDate).toHaveValue("2020-01-01");
  await expect(evidence).toContainText("No matching evidence");
  await expect(evidence).not.toContainText("comparison source");
  await expect(page.getByRole("button",{name:"Preview note"})).toBeDisabled();
  await page.goBack();
  await expect(evidence).toContainText("Mock Data");
});

test("PDF candidate has an accessible highlighted passage and no upload export",async({page})=>{
  await signIn(page);
  const ticker="PDF"+Date.now().toString().slice(-6);
  const company=await createCompany(page,{ticker,local_symbol:ticker,name:"Mock Data long issuer label ".repeat(5)});
  const response=await page.request.post("/api/backend/api/companies/"+company.id+"/filings/pdf",{
    headers:{origin:new URL(page.url()).origin},multipart:{document_type:"annual_report",
      title:"Mock Data dated PDF",published_at:"2026-05-31T00:00:00Z",file:{name:"mock.pdf",mimeType:"application/pdf",
      buffer:readFileSync(path.resolve(process.cwd(),"..","backend","tests","fixtures","financial_statement_table.pdf"))}}});
  expect(response.ok()).toBe(true);
  await page.goto("/research/workspace?company_id="+company.id+"&filter=facts");
  const area=page.getByRole("region",{name:"Dated evidence"});
  await area.getByRole("combobox",{name:"Show"}).selectOption("facts");
  await area.getByRole("button",{name:"Inspect source",exact:true}).click();
  const dialog=page.getByRole("dialog",{name:"Source evidence"});
  await expect(dialog).toContainText(/Page [0-9]+/);
  await expect(dialog.locator("mark")).toBeVisible();
  const audit=await new AxeBuilder({page}).include("dialog[open]").withTags(["wcag2a","wcag2aa","wcag21aa"]).analyze();
  expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([]);
  await expect(dialog).toContainText("Local inspection only");
  await dialog.getByRole("button",{name:"Close panel"}).click();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1);
});

test("saved-version comparison labels changed currency inputs and preserves display precision",async({page})=>{
  await signIn(page);
  const ticker="CMP"+Date.now().toString().slice(-6);
  const company=await createCompany(page,{ticker,local_symbol:ticker,name:"Mock Data comparison"});
  const model=await backendData<{id:number}>(page,"/companies/"+company.id+"/valuation-models",{
    method:"POST",data:{company_id:company.id,name:"Mock Data version comparison",model_type:"fcff_dcf"}});
  const path="/valuation-models/"+model.id+"/assumptions";
  const first=await backendData<{id:number;updated_at:string}>(page,path,{method:"POST",data:{
    scenario:"Base",story_text:"Mock Data first version",projection_years_count:5,starting_revenue:1000,
    current_operating_margin:0.2,target_operating_margin:0.22,tax_rate:0.25,
    revenue_growth_years_json:{1:0.05,2:0.05,3:0.05,4:0.05,5:0.05},
    sales_to_capital_ratio:2.5,starting_invested_capital:600,wacc_start:0.1,wacc_terminal:0.09,
    terminal_growth_rate:0.02,terminal_roic:0.12,cash:10,debt:0,diluted_shares:10,
    cash_flow_currency:"EUR",discount_rate_currency:"EUR"}});
  const second=await backendData<{id:number}>(page,path,{method:"POST",data:{
    base_assumption_set_id:first.id,base_assumption_set_updated_at:first.updated_at,
    cash:12.111119,current_operating_margin:-0.125,story_text:"Mock Data "+"long input ".repeat(55)}});
  await page.goto("/research/workspace?company_id="+company.id+"&version="+second.id);
  const modelArea=page.getByRole("region",{name:"Model inputs"});
  await modelArea.getByRole("button",{name:/Compare .* changes/}).click();
  const drawer=page.getByRole("dialog",{name:"Changed assumptions"});
  await expect(drawer).toContainText("Changed");
  await expect(drawer).toContainText("EUR");
  await expect(drawer).toContainText("-0.125");
  await expect(drawer).toContainText("12.111119");
  await page.keyboard.press("Escape");
  await modelArea.locator("summary").filter({hasText:"All saved inputs"}).click();
  await expect(modelArea).toContainText("≈ 12.1111");
  await modelArea.getByRole("button",{name:"Expand precision"}).click();
  await page.reload();
  await modelArea.locator("summary").filter({hasText:"All saved inputs"}).click();
  await expect(modelArea.getByRole("button",{name:"Compact values"})).toBeVisible();
  await expect(modelArea).toContainText("12.111119");
  const audit=await new AxeBuilder({page}).include(".research-flow").withTags(["wcag2a","wcag2aa","wcag21aa"]).analyze();
  expect(audit.violations.map(v=>[v.id,v.nodes.map(n=>n.target)])).toEqual([]);
  await backendData(page,"/brief-sources",{method:"POST",data:{company_id:company.id,
    title:"Mock Data comparison source",text:"Mock Data. Operating margin declined in the second quarter."}});
  const view="/research/workspace?company_id="+company.id+"&version=";
  await page.goto(view+first.id);
  const note=page.getByRole("region",{name:"Decision note"});
  await note.getByRole("button",{name:"Keep assumption"}).click();
  await note.getByLabel("Working assumption").fill("Mock Data margin estimate");
  await note.getByLabel("Why keep").fill("Await a complete quarter");
  await note.getByLabel("Portfolio implication").fill("Review exposure separately");
  await note.getByLabel("What would").fill("Compare the updated margin");
  await note.getByRole("button",{name:"Preview note"}).click();
  await page.getByRole("button",{name:"Save dated note"}).click();
  await expect(note).toContainText("Note saved");
  await page.goto(view+second.id);
  const revisit=page.getByRole("region",{name:"Revisit saved notes"});
  await revisit.locator("summary").filter({hasText:"Different model version selected"}).click();
  await expect(revisit).toContainText("Compare the updated margin");
  const next=page.waitForEvent("popup");
  await revisit.getByRole("link",{name:/Open saved note/}).click();
  const saved=await next;
  await expect(saved.getByRole("article",{name:"Saved research note"})).toContainText("Version #"+first.id+" · Base");
  expect(new URL(saved.url()).searchParams.get("version")).toBe(String(second.id));
  await saved.close();
  await page.goto(view+first.id);
  await expect(page.getByRole("region",{name:"Revisit saved notes"})).toHaveCount(0);
  expect(await backendData<unknown[]>(page,path)).toHaveLength(2);
});
