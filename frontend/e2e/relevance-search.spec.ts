import {expect,test} from "@playwright/test";
import {backendData,createCompany,signIn} from "./helpers";

test("local phrase suggestions cite source text and preserve empty answers",async({page})=>{
  await signIn(page);
  await page.setViewportSize({width:1440,height:900});
  const company=await createCompany(page,{ticker:"RELQ",local_symbol:"RELQ",name:"Mock Data lookup"});
  const text="Mock Data. Capital expenditures expanded in Rotterdam.";
  await backendData(page,"/brief-sources",{method:"POST",data:{company_id:company.id,title:"Mock Data investment",text}});
  const search="/search?mode=passages&related=true&company_id="+company.id+"&q=";
  await page.goto(search+"capital+spending+Rotterdam");
  const results=page.getByRole("region",{name:"Source passage results"});
  await expect(results).toContainText("local_phrase_equivalent_v1");
  await expect(results).toContainText("Exact terms · capital, rotterdam");
  await expect(results).toContainText(text);
  await page.goto(search+"forestry+concessions+Oslo");
  await expect(results).toContainText("No matching evidence");
});
