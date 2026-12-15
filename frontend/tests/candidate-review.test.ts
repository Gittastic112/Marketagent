import test from "node:test";
import assert from "node:assert/strict";
import { verifyCandidateDetails, candidatePage, checkedCandidates, inReviewGroup } from "../lib/candidate-review.ts";
import type { FinancialExtractionCandidate } from "../lib/api/financials.ts";
import type { SourceChecks } from "../lib/api/financial-review.ts";

test("checks expire on candidate version, company or pending population changes", () => {
  const row = {id: 5, company_id: 2, updated_at: "v1", review_status: "needs_review"} as FinancialExtractionCandidate;
  const report = {company_id: 2, items: [{id: 5, updated_at: "v1", eligible: false, historical: true, kind: "amendment"}]} as SourceChecks;
  assert.equal(checkedCandidates([row], {} as SourceChecks), null);
  const check = checkedCandidates([row], report)?.get(5);
  assert.ok(inReviewGroup(check, "exceptions") && inReviewGroup(check, "history"));
  assert.equal(inReviewGroup(check, "matches"), false);
  assert.equal(inReviewGroup({...check!,eligible:true}, "matches"), true);
  assert.equal(inReviewGroup(undefined, "exceptions"), false);
  assert.ok(!inReviewGroup(check, "recent") && !inReviewGroup(check, "statement"));
  assert.equal(checkedCandidates([{...row, updated_at: "v2"}], report), null);
  assert.equal(checkedCandidates([{...row, company_id: 1}], report), null);
  assert.equal(checkedCandidates([], report), null);
});


test("review pages cover every row and deep links open the page containing the target", () => {
  const rows = Array.from({length: 35}, (_, i) => ({id: i + 1}));
  const first = candidatePage(rows, null);
  const second = candidatePage(rows, first.next);
  const third = candidatePage(rows, second.next);
  assert.deepEqual([...first.rows, ...second.rows, ...third.rows], rows);
  assert.equal(third.next, null);
  assert.equal(candidatePage(rows, third.previous).start, second.start);
  assert.deepEqual(candidatePage(rows, 35).rows, third.rows);
  assert.equal(candidatePage(rows, 300).start, 0);
  assert.equal(candidatePage([], 300).next, null);
});

test("details must match every index entry and the exact issuer, version and status", () => {
  const index=[1,2].map(id=>({id,company_id:3,review_status:"needs_review",updated_at:"v1",fiscal_year:2026}));
  const rows = index.map(r=>({...r, value:r.id, source_text:"Mock Data"} as FinancialExtractionCandidate));
  assert.deepEqual(verifyCandidateDetails(3,index,rows),rows);
  for (const broken of [rows.slice(1),[...rows].reverse(),[rows[0],rows[0]],
    ...[{review_status:"promoted"},{updated_at:"v2"},{company_id:4},{fiscal_year:2025}]
      .map(change=>[rows[0],{...rows[1],...change}])]) {
    assert.throws(()=>verifyCandidateDetails(3,index,broken),/changed/);
  }
  assert.throws(()=>verifyCandidateDetails(4,index,rows),/changed/);
});
