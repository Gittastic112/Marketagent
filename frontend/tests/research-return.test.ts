import assert from "node:assert/strict";
import test from "node:test";
import {pinSourceLink, priceChartRange, researchReturn, withResearchReturn} from "../lib/research-return.ts";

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

test("a review origin retains its selected category and page with no arbitrary destinations", () => {
  const url = "/?review_state=needs_review&portfolio_id=3&review_domain=financial&review_page=2";
  assert.equal(researchReturn(url), url);
  for (const bad of [url + "&review_page=3", url.replace("financial","unknown"), url.replace("page=2","page=-1")])
    assert.equal(researchReturn(bad), null);
});

test("a return cursor must be paired to one known view and have a valid shape", () => {
  const base = "/?review_state=needs_review&review_domain=financial&review_page=2";
  const cursor = "&review_cursor=1234567890123456-" + "c".repeat(32);
  const valid = base + "&review_view=decisions" + cursor;
  assert.equal(researchReturn(valid), valid);
  for (const bad of [base + cursor, valid + cursor, valid + "&review_view=records", valid + "1",
    valid.replace("decisions", "hidden"), valid.replace("12345","123x5")]) assert.equal(researchReturn(bad), null);
});
