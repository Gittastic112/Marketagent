import {test, expect} from "@playwright/test";
import {backendData, signIn} from "./helpers";

test("saved cash and debt stay distinct from missing filing balances", async ({page}) => {
  await signIn(page);
  const companies = await backendData<{id:number; ticker:string}[]>(page, "/companies");
  const company = companies.find(c => c.ticker === "E2EDIFF")!;
  const model = await backendData<{id:number}>(page,`/companies/${company.id}/valuation-models`,{method:"POST",data:{
    company_id:company.id,name:"Mock Data cash comparison",model_type:"fcff_dcf"}});
  const basis = await backendData<{id:number;updated_at:string}>(page,`/valuation-models/${model.id}/assumptions`,{method:"POST",data:{
    scenario:"Base",story_text:"Mock Data assumptions, not approved financials",projection_years_count:5,
    starting_revenue:1000,current_operating_margin:0.2,target_operating_margin:0.22,tax_rate:0.25,
    revenue_growth_years_json:{1:0.05,2:0.05,3:0.05,4:0.05,5:0.05},sales_to_capital_ratio:2.5,
    starting_invested_capital:600,wacc_start:0.1,wacc_terminal:0.09,terminal_growth_rate:0.02,terminal_roic:0.12,
    cash:0,debt:0,diluted_shares:10,net_income:100,book_value_of_equity:500,cash_flow_currency:"USD",discount_rate_currency:"USD"}});
  await page.goto("/companies/"+company.id+"/valuation/"+model.id);
  const panel = page.getByRole("region", {name:"Financial impact"});
  await panel.getByRole("button", {name:"Inspect filing and model inputs"}).click();
  await panel.getByText("Compare saved cash and debt · USD").click();
  await expect(panel.getByText(/Saved 0 · filing Unavailable · difference Unavailable/)).toHaveCount(4);
  await panel.getByText(/Operating input checklist/).click();
  await expect(panel.getByLabel("Show only open inputs")).toBeChecked();
  await panel.getByLabel("Show only open inputs").uncheck();
  await expect(panel.getByRole("link",{name:"Review financial evidence"})).toHaveAttribute("href",
    "/companies/"+company.id+"/fundamentals#financial-candidate-review");
  const versions = await backendData<{id:number}[]>(page, "/valuation-models/"+model.id+"/assumptions");
  expect(versions.map(v=>v.id)).toEqual([basis.id]);
});
