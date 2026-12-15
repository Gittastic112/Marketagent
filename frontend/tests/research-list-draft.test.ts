import assert from "node:assert/strict";
import test from "node:test";
import { moveMember, readListDraft } from "../lib/research-list-draft.ts";

test("a tab draft keeps the original expected version and exact company ordering", () => {
  const draft = {id: 2, version: 4, name: "Sources", companyIds: [42, 3, 7]};
  assert.deepEqual(readListDraft(JSON.stringify(draft)), draft);
  assert.deepEqual(moveMember(draft.companyIds, 2, -1), [42, 7, 3]);
  assert.deepEqual(moveMember(draft.companyIds, 0, 1), [3, 42, 7]);
  assert.deepEqual(moveMember(draft.companyIds, 0, -1), draft.companyIds);
  assert.deepEqual(draft.companyIds, [42, 3, 7]);
});

test("damaged draft data cannot supply stale versions or duplicate membership", () => {
  const newList = {id: null, version: 0, name: "", companyIds: []};
  assert.deepEqual(readListDraft(JSON.stringify(newList)), newList);
  for (const changed of [{id: 1}, {id: -1}, {version: 5}, {companyIds: [1, 1]}, {companyIds: ["3"]}]) {
    assert.throws(() => readListDraft(JSON.stringify({...newList, ...changed})));
  }
});
