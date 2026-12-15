import assert from "node:assert/strict";
import test from "node:test";
import { savedSnapshotPrices, snapshotReplayLabel } from "../lib/portfolio-replay.ts";

test("saved price evidence preserves original dates and IDs without filling missing legacy fields", () => {
  assert.deepEqual(savedSnapshotPrices(undefined), []);
  assert.deepEqual(savedSnapshotPrices({payload_json: {holdings: {ticker: "EXAMPLE"}}}), []);
  assert.deepEqual(savedSnapshotPrices({payload_json: {holdings: [null, {ticker: 7}, {
    ticker: "EXAMPLE", market_price: 0, market_price_id: 19, market_price_as_of: "2026-11-09",
  }]}}), [{ticker: "EXAMPLE", market_price: 0, market_price_id: 19, market_price_as_of: "2026-11-09", market_price_provider: null, market_price_date_basis: null}]);
});

test("legacy and incomplete snapshots cannot appear reconciled", () => {
  assert.equal(snapshotReplayLabel({ payload_json: null }), "Legacy history: replay unverified");
  assert.equal(snapshotReplayLabel({ payload_json: { replay_basis: { method: "future-method", status: "complete" } } }), "Legacy history: replay unverified");
  assert.equal(snapshotReplayLabel({ payload_json: { replay_basis: { method: "recorded-portfolio-replay-v1", status: "complete" } } }), "Incomplete recorded history");
  assert.equal(snapshotReplayLabel({ payload_json: { replay_basis: { method: "recorded-portfolio-replay-v1", status: "complete", input_sha256: "mock-input-hash", source_transaction_ids: [1] } } }), "Recorded activity reconciled");
});
