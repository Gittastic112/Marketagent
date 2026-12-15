import test from "node:test";
import assert from "node:assert/strict";
import { receiptUrl, receiptHistory } from "../lib/api/earnings.ts";

test("earnings links only navigate to an identified SEC document",()=>{
  const url="https://www.sec.gov/Archives/edgar/data/1531978/000119312524134185/d829713dex991.htm";
  assert.equal(receiptUrl(url),url);
  for(const other of [url+"?redirect",url.replace(".gov/",".gov.example/"),"javascript:alert(1)","//example.org"]) {
    assert.equal(receiptUrl(other),null);
  }
});

test("a corrected extraction retains both receipts without implying approval",()=>{
  assert.equal(receiptHistory({}),null);
  assert.equal(receiptHistory({reprocessed_by:25}),"Earlier extraction · see receipt #25 for the updated reading.");
  assert.equal(receiptHistory({reprocessed_from:7}),"Reprocessed from receipt #7 · same source file.");
});
