import { test } from "node:test";
import assert from "node:assert/strict";
import { comparableTasks, evidenceTime, isDay, validId, workspaceUrl, valueText } from "../lib/workspace-context.ts";

test("workspace links preserve only signed-in research context",()=>{
  const back="/?review_state=needs_review&portfolio_id=4&review_domain=financial";
  const url=new URL(workspaceUrl({company_id:5,source:"fact.27",version:42,on:"2026-11-01",return_to:back}),"https://example.invalid");
  assert.equal(url.searchParams.get("return_to"),back);
  assert.equal(url.searchParams.get("version"),"42");
  const unsafe={company_id:1,source:"document.2&private",return_to:"//example.invalid",judgment:"sensitive"};
  assert.equal(workspaceUrl(unsafe),"/research/workspace?company_id=1");
  assert.equal(isDay("2026-02-29"),false);
  assert.equal(validId("2147483648"),false);
});
test("model view preserves negative amounts, zero, missing values and rounding disclosures",()=>{
  assert.equal(valueText(-0.000001,false),"≈ -0");
  assert.equal(valueText(-0.000001,true),"-0.000001");
  assert.equal(valueText(0,false),"0");
  assert.equal(valueText(null,false),"Missing");
  assert.equal(valueText(12345.67891,false),"≈ 12,345.6789");
  assert.equal(valueText({years:[-2,0,7]},true),'{"years":[-2,0,7]}');
});

test("research timing groups require the same input, task and mode and keep misses visible",()=>{
  const a={mode:"personal",task:"close",inputs:"set",elapsed_ms:1200,misses:0,outcome:"completed"};
  const groups=comparableTasks([a,{...a,elapsed_ms:2400},{...a,outcome:"blocked",misses:2},
    {...a,mode:"assisted"},{...a,task:"return"},{...a,inputs:"other"}]);
  assert.equal(groups.length,1);
  assert.equal(groups[0].median,1.8);
  assert.equal(groups[0].misses,2);
  assert.equal(groups[0].completed,2);
  assert.equal(evidenceTime("2026-11-01"),"2026-11-01");
  assert.equal(evidenceTime("2026-11-01T20:01:00-05:00"),"2026-11-02 01:01 UTC");
});
