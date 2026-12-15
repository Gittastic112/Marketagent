import assert from "node:assert/strict";
import test from "node:test";
import {closeHref,closeSource} from "../lib/api/portfolio-close.ts";
test("price citations keep HTTPS links and reject malformed targets",()=>{
  assert.equal(closeSource("https://example.org/time"),"https://example.org/time");
  for(const url of ["//example.org","javascript:alert(1)",null,"https://abc@example.org/"]) assert.equal(closeSource(url),null);
});
test("a price replay keeps the portfolio, session and basis in UTC without carrying private input",()=>{
  const earlier=closeHref(12,"2026-12-10","total_return","2026-12-14T12:39:00+00:00");
  const url=new URL(earlier,"https://example.org");
  assert.equal(url.pathname,"/portfolio/12");
  assert.deepEqual(Object.fromEntries(url.searchParams),{
    tab:"close",session:"2026-12-10",basis:"total_return",cutoff:"2026-12-14T12:39",
  });
  const latest=closeHref(12,"2026-12-10","total_return");
  assert.equal(latest,"/portfolio/12?tab=close&session=2026-12-10&basis=total_return");
});
