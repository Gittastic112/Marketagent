import assert from "node:assert/strict";
import test from "node:test";
import { ApiError } from "../lib/api/contract.ts";
import { runPendingResearchAction } from "../lib/pending-research-action.ts";

test("lost responses survive interleaved requests and terminal retries get a fresh key", async () => {
  const requests: string[] = [];
  const run = (id: string, error?: Error) => runPendingResearchAction("preset-replay", id, async key => {
    requests.push(key);
    if (error) throw error;
    return key;
  });
  await assert.rejects(run("141", new TypeError("connection interrupted")));
  await run("142");
  await assert.rejects(run("141", new ApiError("running", 409, { code: "RESEARCH_REPLAY_IN_PROGRESS" })));
  await assert.rejects(run("141", new ApiError("unconfirmed", 409, { code: "RESEARCH_REPLAY_OUTCOME_UNKNOWN" })));
  await run("141");
  assert.equal(requests[0], requests[2]);
  assert.equal(requests[0], requests[3]);
  assert.notEqual(requests[0], requests[1]);
  assert.notEqual(requests[0], requests[4]);
});
