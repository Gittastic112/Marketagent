import {expect,test} from "@playwright/test";
import {signIn} from "./helpers";

test("review and retain a quarterly claim without an external check or thesis write",async({page})=>{
  await page.setViewportSize({width:1440,height:900});
  await signIn(page);
  await page.goto("/daily-brief");
  const area=page.getByRole("region",{name:"Earnings monitor"});
  await expect(area).toContainText("Manual checks only");
  const holding=area.locator("details").filter({has:page.locator("summary strong",{hasText:"E2EUSD"})}).first();
  await holding.locator("summary").first().click();
  await holding.getByText(/Review claim ·/).click();
  await holding.getByLabel("USD",{exact:true}).fill("123456");
  await holding.getByLabel("Expiry").fill("2027-09-30");
  await holding.getByLabel("Reason",{exact:true}).fill("Mock Data claim check");
  await holding.getByRole("button",{name:"Create claim"}).click();
  await expect(holding).toContainText("Mock Data claim check");
  await expect(holding).toContainText("insufficient evidence");
  await holding.getByRole("button",{name:"Save earnings draft"}).click();
  await expect(holding).toContainText("Saved earnings drafts · 1");
  await page.reload();
  await expect(holding).toContainText("Mock Data claim check");
  await expect(holding).toContainText("Saved earnings drafts · 1");
});

test("holdings default to manual and private draft settings persist without SEC calls",async({page})=>{
  await signIn(page);
  await page.goto("/daily-brief");
  const holding=page.getByRole("region",{name:"Earnings monitor"}).locator("details").filter({
    has:page.locator("summary strong",{hasText:"E2EUSD"})}).first();
  const control=holding.getByLabel("Earnings automation for E2EUSD");
  const summary=holding.locator("summary").first();
  const automaticDrafts=summary.getByText("Automatic drafts",{exact:true});
  const expand=()=>summary.click();
  await expand();
  await expect(control).toHaveValue("off");
  await expect(control.locator("option[value=check]")).toHaveJSProperty("disabled",true);
  await control.selectOption("draft");
  await holding.getByRole("button",{name:"Save automation"}).click();
  await expect(automaticDrafts).toBeVisible();
  await page.reload();
  await expand();
  await expect(control).toHaveValue("draft");
  await control.selectOption("off");
  await holding.getByRole("button",{name:"Save automation"}).click();
  await expect(automaticDrafts).toHaveCount(0);
  await page.reload();
  await expand();
  await expect(control).toHaveValue("off");
  await expect(automaticDrafts).toHaveCount(0);
});
