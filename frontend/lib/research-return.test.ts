import assert from "node:assert/strict";
import test from "node:test";
import {pinSourceLink, priceChartRange, researchReturn, withResearchReturn} from "./research-return.ts";

test("holding and filtered Today return links retain only their recognized context", () => {
  assert.equal(researchReturn("/portfolio/2"), "/portfolio/2");
  const today = "/?review_state=new_source&portfolio_id=2";
  assert.equal(researchReturn("/?portfolio_id=2&review_state=new_source"), today);
  const pin = withResearchReturn("/thesis-notes/3?view=history#price-pin-5", today, priceChartRange("90"));
  const link = new URL(pin, "https://example.invalid");
  assert.equal(link.searchParams.get("return_to"), today);
  assert.equal(link.hash, "#price-pin-5");
  assert.equal(link.searchParams.get("price_range"), "90");
  assert.equal(priceChartRange("14"), 0);
  const source = new URL(pinSourceLink(20, 4, 5, {key:"series",date:"2026-11-03"}, today, 90), "https://example.invalid");
  assert.equal(source.pathname, "/documents/20/sections");
  assert.equal(source.searchParams.get("pin"), "5");
  assert.equal(source.searchParams.get("price_date"), "2026-11-03");
  assert.equal(source.searchParams.get("return_to"), today);
  for (const unsafe of ["//other.invalid", "https://other.invalid", "/?review_state=all&review_state=new_source", "/portfolio/2/../../admin", "/?review_state=all&next=//other", ["/portfolio/2"]]) {
    assert.equal(researchReturn(unsafe), null);
  }
});
