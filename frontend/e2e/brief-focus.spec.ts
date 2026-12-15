import { expect, test } from "@playwright/test";
import { backendData, signIn } from "./helpers";

test("personal brief links a holding to its evidence without replacing the daily snapshot", async ({page}) => {
  await signIn(page);
  await page.setViewportSize({width:390,height:844});
  // The existing daily endpoint creates the first saved snapshot on its first read.
  const current = await backendData<{id:number}>(page, "/daily-brief");
  const history = await backendData<unknown[]>(page, "/daily-brief-history");
  expect(history).toEqual(expect.arrayContaining([expect.objectContaining({id:current.id})]));
  const portfolios = await backendData<{id:number;name:string}[]>(page, "/portfolios");
  const id = portfolios.find(p=>p.name==="Mock Data Multi-Currency Portfolio")!.id;
  await page.goto("/?portfolio_id="+id);
  await page.getByRole("link",{name:"Open daily brief",exact:true}).first().click();
  const focus = page.getByRole("region",{name:"Your research priorities"});
  await expect(focus).toContainText("Selected holdings");
  const link = focus.getByRole("link",{name:/Mock Data earnings revision/});
  await expect(link).toHaveAttribute("href", /\/events\/\d+\/evidence-resolution/);
  await expect(focus).toContainText("Holding · Priority 85");
  expect(await backendData(page,"/daily-brief-history")).toEqual(history);
  await focus.getByRole("link",{name:"Include all my research"}).click();
  await expect(focus).toContainText("Holdings, active theses and research lists");
});

test("local feedback previews relevance while standard order and source scores persist", async ({page}) => {
  await signIn(page);
  const companies = await backendData<{id:number; ticker:string}[]>(page,"/companies");
  const company_id = companies.find(c=>c.ticker==="E2EUSD")!.id;
  async function add(kind:string, priority_score:number, rating?:string) {
    const event = await backendData<{id:number}>(page,"/events",{method:"POST", data:{
      company_id, title:"Mock Data "+kind+(rating?" prior":""), event_type:kind, information_speed:"fast", priority_score}});
    if (rating) await backendData(page,"/alerts",{method:"POST",data:{
      company_id,event_id:event.id,alert_type:"manual",title:"Mock Data ranking feedback", review_status:rating}});
    return event.id;
  }
  for (let i=0;i<3;i++) {
    await add("guidance",10,"useful");
    await add("promotion",10,"not_useful");
  }
  const higher = await add("promotion",79);
  await add("guidance",74);
  await page.goto("/daily-brief");
  const focus = page.getByRole("region",{name:"Your research priorities"});
  const order = focus.getByRole("link",{name:/Mock Data (promotion|guidance)$/});
  await expect(order.first()).toContainText("promotion");
  await focus.getByText(/Standard order ·/).click();
  await expect(focus.getByRole("button",{name:"Enable learned order"})).toBeDisabled();
  await expect(focus).toContainText("Proposed");
  await expect(focus).toContainText("30 more complete days");
  await expect(focus).toContainText("No randomized comparison available");
  const entry=order.first().locator("..");
  await entry.getByRole("button",{name:"useful",exact:true}).click();
  await expect(entry).toContainText("Latest · useful");
  await page.reload();
  await expect(order.first()).toContainText("promotion");
  await expect(entry).toContainText("Latest · useful");
  await entry.getByRole("button",{name:"Undo rating"}).click();
  await expect(entry).toContainText("Latest · withdraw");
  expect((await backendData<{priority_score:number}>(page,"/events/"+higher)).priority_score).toBe(79);
});

test("randomized review resumes the next card and keeps corrections reachable on laptop", async({page})=>{
  await signIn(page);
  // Mock Data response exercises presentation without manufacturing a qualifying personal rating.
  const cards=[1,2,3,4,5].map(id=>({id,title:"Mock Data card "+id,ticker:"E2EUSD",
    href:"/events/"+id+"/evidence-resolution",judged:id===1,rating:id===1?"useful":null,rated_at:null}));
  await page.route("**/daily-brief/relevance",async route=>{
    if(route.request().method()!=="POST" || route.request().postDataJSON().action!=="expose")return route.continue();
    return route.fulfill({json:{data:{id:18,review_id:11,sample:cards.map(c=>c.id),
      comparisons:[{id:11,cutoff:"2026-12-10T21:00:00Z",expires:"2026-12-17T21:00:00Z",remaining:4,items:cards}]},
      meta:{is_mock:true},errors:[]}});
  });
  await page.goto("/daily-brief");
  const focus=page.getByRole("region",{name:"Your research priorities"});
  await focus.getByText(/Standard order ·/).click();
  await focus.getByText("Comparison from 2026-12-10 · 4 of 5 remaining").click();
  const cardsOnPage=focus.getByRole("link",{name:/Mock Data card/});
  await expect(cardsOnPage).toHaveCount(1);
  await expect(cardsOnPage.first()).toHaveText(/card 2/);
  await focus.getByRole("button",{name:"Show all and edit ratings"}).click();
  await expect(cardsOnPage).toHaveCount(5);
  await expect(focus.getByRole("button",{name:"Exclude this assisted trial"})).toBeVisible();
  await expect(focus.getByText(/assisted trials excluded/)).toBeVisible();
  await expect(focus.getByRole("button",{name:"Enable learned order"})).toBeDisabled();
});
