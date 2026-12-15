import {expect,test} from "@playwright/test";
import {backendData,signIn} from "./helpers";
import type {CaseFile,Catalog} from "../lib/api/cases";

for(const width of [1280,1440])test("Mock Data idea, retry and correction at "+width,async({page})=>{
  await page.setViewportSize({width,height:900});
  await signIn(page);
  await page.getByRole("link",{name:"New idea",exact:true}).click();
  const question="Mock Data repeat sales "+Date.now();
  const start=Date.now();
  await page.getByLabel("What do you want to find out?").fill(question);
  await page.getByLabel("What caught your attention?").fill("Mock Data renewals declined");
  await page.getByLabel("Where did you see it?").fill("Mock Data note");
  await page.getByRole("button",{name:"Save idea"}).click();
  await expect(page.getByRole("heading",{name:question,exact:true})).toBeVisible();
  const select=page.getByLabel("Research decision");
  await expect(select).toHaveValue("");
  const decision=width===1280?"pass":"watch";
  await select.selectOption(decision);
  await page.getByLabel("Your reasoning").fill("Mock Data margin is uncertain");
  if(decision==="watch"){
    await page.getByLabel("Review date").fill(new Date().toISOString().slice(0,10));
    await page.getByLabel("Next test").fill("Check renewal rates");
    await page.route("**/cases/*/confirm",async route=>{
      await route.fetch();
      await route.abort("failed");
    },{times:1});
  }
  await page.getByRole("button",{name:"Preview decision"}).click();
  const save=page.getByRole("button",{name:"Confirm decision"});
  await save.click();
  if(decision==="watch"){
    await expect(page.getByRole("alert").filter({hasText:/retry/i})).toBeVisible();
    await save.click();
  }
  await expect(page.getByText(/Saved revision 2/)).toBeVisible();
  expect(Date.now()-start).toBeLessThan(120000);
  await page.reload();
  await expect(page.getByText("Mock Data margin is uncertain",{exact:true})).toBeVisible();
  const catalog=await backendData<Catalog>(page,"/cases");
  const found=catalog.items.filter(i=>i.question===question);
  expect(found).toHaveLength(1);
  expect(found[0].due_now).toBe(decision==="watch");
  const snapshot=await backendData<CaseFile>(page,"/cases/"+found[0].id);
  expect(snapshot.history).toHaveLength(2);
  expect(snapshot.company_id).toBeNull();
  await select.selectOption("pass");
  await page.getByLabel("Your reasoning").fill("Mock Data revised reasoning");
  await page.getByRole("button",{name:"Preview decision"}).click();
  await save.click();
  await expect(page.getByText(/Saved revision 3/)).toBeVisible();
  expect((await backendData<CaseFile>(page,"/cases/"+found[0].id)).history[1]).toEqual(snapshot.history[1]);
  await page.locator("body").evaluate(el=>el.style.zoom="1.25");
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
  await page.goto("/");
  const resume=page.getByRole("region",{name:"Investment cases"}).getByRole("link",{name: new RegExp(question)});
  await expect(resume).toBeVisible();
  expect(await resume.evaluate(el=>el.getBoundingClientRect().height)).toBeGreaterThanOrEqual(36);
  await resume.click();
  await expect(page.getByRole("heading",{name:question,exact:true})).toBeVisible();
  await expect(page.getByText("Mock Data revised reasoning",{exact:true})).toBeVisible();
});

import type {Page} from "@playwright/test";
import type {Workspace} from "../lib/api/workspace";
import {randomUUID} from "node:crypto";

async function listedIdea(page:Page,topic:string,book=false){
  await signIn(page);
  const catalog=await backendData<Catalog>(page,"/cases?choices=true");
  const issuer=catalog.companies.find(c=>c.ticker==="AAPL");
  test.skip(!issuer,"Requires the isolated held-company restore.");
  const desk=await backendData<Workspace>(page,"/workspace/"+issuer!.id);
  const row=desk.evidence.find(c=>c.metric==="revenue"&&c.period==="annual"&&c.unit==="USD"&&c.published);
  test.skip(!row,"Requires dated annual financial evidence.");
  const item=await backendData<CaseFile>(page,"/cases",{method:"POST",data:{
    request_id:randomUUID(),observation:"Mock Data rehearsal",origin:"Stored evidence",
    observed_on:catalog.today,portfolio_id:book?catalog.portfolios.find(b=>b.id===2)?.id:null,question:"Mock Data "+topic+" "+Date.now(),company_id:issuer!.id}});
  await page.goto("/cases?id="+item.id);
  await expect(page.getByRole("heading",{name:item.question})).toBeVisible();
  return {item,desk,row:row!};
}

test("S11 baseline, preview and keyboard return from original source",async({page})=>{
  const {row}=await listedIdea(page,"claim");
  await page.getByText(/Business and claims/).click();
  const panel=page.locator("details[open]").filter({hasText:"Define a test"}).first();
  await panel.getByLabel("Baseline disclosure").selectOption(row.key);
  await panel.getByRole("button",{name:"Inspect source"}).click();
  await expect(page.getByRole("dialog")).toContainText(row.locator);
  await page.keyboard.press("Escape");
  await expect(panel.getByRole("button",{name:"Inspect source"})).toBeFocused();
  await expect(panel.getByLabel("Metric code")).toHaveValue("revenue");
  for(const [name,value] of Object.entries({business:"Contracts",peers:"No suitable peer",thesis:"Repeat revenue",
      alternative:"Demand timing",target:"12",expires:"2030-10-01",counter:"Renewals drop"}))
    await panel.locator('[name="'+name+'"]').fill(value);
  await panel.getByLabel("Business driver").selectOption("revenue");
  await panel.getByRole("button",{name:"Preview claim"}).click();
  await panel.getByRole("button",{name:"Confirm claim"}).click();
  await expect(page.getByText(/Business and claims · 1 active/)).toBeVisible();
});

test("S12 exception list and separate review preview",async({page})=>{
  await listedIdea(page,"financial review");
  await page.getByText("Financial review · exceptions first").click();
  await expect(page.getByLabel("Review filter")).toBeVisible();
  await page.getByRole("button",{name:"Preview matched figures"}).click();
  await expect(page.getByRole("button",{name:"Confirm review only"})).toBeVisible();
  await page.getByLabel("Review filter").selectOption("all");
  await expect(page.getByRole("link",{name:/Review exact row/}).first()).toBeVisible();
});

test("S13 compare paths without changing the model",async({page})=>{
  const {desk}=await listedIdea(page,"valuation");
  test.skip(!desk.model,"Needs the saved model on the isolated restore");
  await page.getByText("Forecasts and valuation",{exact:true}).click();
  await expect(page.locator("form.case-form[method=get]")).toHaveCount(0);
  await page.getByLabel("Base model").selectOption(String(desk.model!.id));
  await page.getByLabel("Why should these drivers differ from history?").fill("Mock Data churn");
  await page.getByLabel("How could the business or funding fail?").fill("Mock Data funding stress");
  for(const [k,v] of [["stress","-0.01"],["favorable","0.01"]]){
    await page.getByText(k+" path",{exact:true}).click();
    await page.getByLabel(k+" · Annual growth shift").fill(v);
  }
  await page.getByRole("button",{name:"Preview forecast"}).click();
  await expect(page.getByText(/per diluted share ·/).first()).toBeVisible();
  expect(page.url()).not.toContain("reason=");
  await page.getByRole("button",{name:"Confirm forecast"}).click();
  await expect(page.getByText(/Saved revision 2/)).toBeVisible();
});

test("S14 compare funded amounts against the frozen book",async({page})=>{
  const {item}=await listedIdea(page,"allocation",true);
  expect(item.capital?.hold).toBeNull();
  await page.getByText(/Compare uses of capital/).click();
  for(const [name,v] of Object.entries({days:90,amount:100,appreciation:10,income:2,cash_rate:1,fee:2})){
    await page.locator("input[name="+name+"]").fill(String(v));
  }
  await page.getByLabel("Replacement source").selectOption({index:1});
  await page.getByLabel("Holding total return").fill("3");
  await page.getByRole("button",{name:"Preview comparison"}).click();
  await expect(page.getByText(/Cash · Insufficient funding/)).toBeVisible();
  await expect(page.getByText(/Replacement · Change vs unchanged 6.94/)).toBeVisible();
  await page.getByRole("button",{name:"Confirm comparison"}).click();
  await expect(page.getByText(/Saved revision 2/)).toBeVisible();
});

test("S15 compare and download the original memo",async({page})=>{
  const {item}=await listedIdea(page,"memo",true);
  for(const reason of ["original reasoning","updated reasoning"]){
    await page.getByLabel("Research decision").selectOption("pass");
    await page.getByLabel("Your reasoning").fill(reason);
    await page.getByRole("button",{name:"Preview decision"}).click();
    await page.getByRole("button",{name:"Confirm decision"}).click();
    await expect(page.getByText(reason,{exact:true})).toBeVisible();
  }
  await page.getByText(/Reopen a decision/).click();
  await page.getByRole("button",{name:/Open #2/}).click();
  await expect(page.getByRole("heading",{name:/Latest decision.*3/})).toBeVisible();
  const pending=page.waitForEvent("download");
  await page.getByText("Download private JSON").click();
  const stream=await (await pending).createReadStream();
  let body="";
  for await(const part of stream)body+=part.toString();
  const memo=JSON.parse(body);
  expect(memo.decision.reason).toBe("original reasoning");
  expect(memo.case_id).toBe(item.id);
  expect(memo.decision.positions).toHaveLength(1);
  expect(body).not.toContain("updated reasoning");
});

async function withClaim(page:Page,topic:string){
  const {item,row}=await listedIdea(page,topic);
  const action={kind:"claim",business:"Mock Data",peers:"None",thesis:"Mock Data contracts",
    alternative:"Cyclical",driver:"revenue",metric:"revenue",unit:"USD",period:"annual",
    target:12,expires:"2030-10-01",counter:"Renewals",baseline:row.key};
  const path="/cases/"+item.id;
  const data={revision:item.revision,action};
  const proof=await backendData<{fingerprint:string}>(page,path+"/preview",{method:"POST",data});
  await backendData(page,path+"/confirm",{method:"POST",data:{...data,request_id:randomUUID(),fingerprint:proof.fingerprint}});
  await page.reload();
  return item;
}

test("S16 local consent and revocation stay separate from SEC",async({page})=>{
  const item=await withClaim(page,"monitor");
  await page.getByText(/Monitor claims/).click();
  await page.getByLabel("Claim to monitor").selectOption("2");
  await page.getByLabel("Exact reporting period end").fill("2029-12-31");
  await page.getByRole("combobox",{name:/Condition/}).selectOption("at_least");
  await page.getByRole("button",{name:"Preview local watch"}).click();
  await expect(page.getByText(/Separate held SEC setting · off/)).toBeVisible();
  await page.getByRole("button",{name:"Confirm local watch"}).click();
  await page.getByText(/Monitor claims · 1 active/).click();
  await page.getByRole("combobox",{name:/Response/}).selectOption("revoke");
  await page.getByLabel("Why this response?").fill("End rehearsal");
  await page.getByRole("button",{name:"Preview watch review"}).click();
  await page.getByRole("button",{name:"Confirm watch review"}).click();
  await expect(page.getByText(/Monitor claims · 0 active/)).toBeVisible();
  expect((await backendData<CaseFile>(page,"/cases/"+item.id)).checks).toEqual([]);
});

test("S17 record a lesson independently of a negative outcome",async({page})=>{
  const {item}=await listedIdea(page,"checkpoint");
  await page.getByLabel("Research decision").selectOption("pass");
  await page.getByLabel("Your reasoning").fill("Mock Data original view");
  await page.getByRole("button",{name:"Preview decision"}).click();
  await page.getByRole("button",{name:"Confirm decision"}).click();
  await expect(page.getByText(/Saved revision 2/)).toBeVisible();
  await page.getByText(/Review outcomes ·/).click();
  await page.getByLabel("Decision to review").selectOption("2");
  await page.getByRole("combobox",{name:/Business evidence/}).selectOption("supported");
  await page.getByLabel("What changed in the evidence?").fill("Contracts renewed");
  await page.getByLabel("One lesson").fill("Recheck the starting multiple");
  await page.getByLabel("Add a financial outcome").check();
  await page.getByLabel("Outcome source").fill("Mock Data");
  for(const [name,value] of Object.entries({opening:100,ending:80,flows:0,distributions:1,costs:2})){
    await page.locator("input[name="+name+"]").fill(String(value));
  }
  await page.getByRole("button",{name:"Preview checkpoint"}).click();
  await expect(page.getByText(/Net change -21/)).toBeVisible();
  await expect(page.getByText(/Hypothetical ·/)).toBeVisible();
  await page.getByRole("button",{name:"Confirm checkpoint"}).click();
  await expect(page.getByText(/Saved revision 3/)).toBeVisible();
  await page.reload();
  await page.getByText(/Review outcomes ·/).click();
  await page.getByText(/Checkpoint #3/).click();
  await expect(page.getByText(/Lesson · Recheck/)).toBeVisible();
  expect((await backendData<CaseFile>(page,"/cases/"+item.id)).history).toHaveLength(3);
});

test("One case joins a portfolio after research and keeps every earlier basis",async({page})=>{
  const {id}=await withClaim(page,"full lifecycle");
  await page.getByText("Connect a portfolio",{exact:true}).click();
  await page.getByLabel("Portfolio for this case").selectOption("2");
  await page.getByRole("button",{name:"Preview portfolio link"}).click();
  await page.getByRole("button",{name:"Confirm portfolio link"}).click();
  await expect(page.getByText(/Listing unassigned/)).toHaveCount(0);
  await expect(page.getByText(/· Held ·/).first()).toBeVisible();
  const path="/cases/"+id;
  let entry=await backendData<CaseFile>(page,path);
  expect(entry.history[0].portfolio_id).toBeNull();
  async function save(action:Record<string,unknown>){
    const data={revision:entry.revision,action};
    const proof=await backendData<{fingerprint:string}>(page,path+"/preview",{method:"POST",data});
    entry=await backendData<CaseFile>(page,path+"/confirm",{method:"POST",data:{...data,request_id:randomUUID(),fingerprint:proof.fingerprint}});
  }
  const day=new Date().toISOString().slice(0,10);
  await save({kind:"policy",name:"Mock Data research",effective:day,horizon:90});
  await save({kind:"forecast",version:14,reason:"Mock Data churn",claim:2,central:{},stress:{growth_shift:-0.02},
    favorable:{growth_shift:0.01},failure:"Demand falls"});
  await save({kind:"allocation",amount:100,days:90,currency:"USD",fee:2,appreciation:10,income:2,cash_rate:1,
    replace:entry.capital!.lines.find(c=>c.company_id!==entry.company_id)!.company_id,foregone_total:3});
  await save({kind:"decision",choice:"watch",reason:"Review renewal evidence",due:day,next_test:"Check the next filing",version:14});
  await save({kind:"watch",scope:"held",claim:2,end:"2029-12-31",threshold:12,direction:"at_least"});
  await save({kind:"checkpoint",on:day,decision:7,assessment:"uncertain",reasoning:"Too early",lesson:"Wait for a full period"});
  await page.reload();
  await page.getByText(/Reopen a decision/).click();
  await page.getByRole("button",{name:/Open #7/}).click();
  await page.getByText("Original forecast #5",{exact:true}).click();
  await expect(page.getByText(/per diluted share/).first()).toBeVisible();
  await page.getByText("Original allocation #6",{exact:true}).click();
  await expect(page.getByText(/Replacement · Change vs unchanged 6.94/).filter({visible:true})).toBeVisible();
  expect(entry.revision).toBe(9);
  expect(entry.history[6].references).toEqual([2,5,6]);
  expect(entry.scores.count).toBe(0);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
});
