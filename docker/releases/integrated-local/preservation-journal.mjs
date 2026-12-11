import assert from "node:assert/strict";
import { hash, randomUUID } from "node:crypto";
import { existsSync, linkSync, lstatSync, readFileSync, readdirSync, unlinkSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export const roles = ["postgres", "backend", "frontend", "scheduler", "source_scheduler"];
export const sha = value => hash("sha256", value);
export const project = "market-intelligence-review-20261112-financial-history";
export const volume = "market-intelligence-md-filescopy_marketintel_postgres_data";
const fingerprint = /^[a-f0-9]{64}$/;
const volumePath = "/var/lib/postgresql/data";

function regular(path) {
  assert.ok(lstatSync(path).isFile(), "Expected a regular evidence file: " + path);
  return readFileSync(path);
}

export function latestJournal(dir) {
  const entries = readdirSync(dir);
  assert.ok(!entries.includes("maintenance-active"), "Maintenance is in progress. Retry after it completes.");
  const journals = entries.filter(name => name.startsWith("maintenance-complete-")).sort().reverse();
  assert.ok(journals.length, "No completed maintenance journal. A no-op selection cannot prove an installation.");
  for (const name of journals) {
    assert.match(name, /^maintenance-complete-\d{8}T\d{6}Z-\d+$/);
    assert.ok(lstatSync(join(dir, name)).isDirectory(), "Invalid completed journal directory.");
  }
  const stamp = name => name.split("-")[2];
  assert.ok(journals.length === 1 || stamp(journals[0]) !== stamp(journals[1]), "Ambiguous latest completed maintenance.");
  return journals[0];
}

const journalFiles = ["from", "to", "phase", "cluster", "binaries.before", "binaries.after", "before.jsonl", "rechecked.jsonl", "after.jsonl",
  ...roles.flatMap(role => [role + ".original-id", role + ".selected-id", role + ".selected-image"])];

function loadJournal(dir) {
  const manifest = regular(join(dir, "verified.sha256"));
  const recorded = new Map();
  for (const line of manifest.toString().trimEnd().split("\n")) {
    const match = /^([0-9a-f]{64})  ([a-z_.-]+)$/.exec(line);
    assert.ok(match && journalFiles.includes(match[2]) && !recorded.has(match[2]), "Invalid completed evidence manifest.");
    recorded.set(match[2], match[1]);
  }
  const files = {};
  for (const name of journalFiles) {
    const bytes = regular(join(dir, name));
    assert.equal(sha(bytes), recorded.get(name), "Completed journal hash differs for " + name);
    files[name] = bytes.toString();
  }
  return {files, digest: sha(manifest)};
}

function inventorySummary(raw, schema, expectedCount, namesHash) {
  const rows = raw.trimEnd().split("\n").map(line => JSON.parse(line));
  const tableRows = rows.filter(r => r.kind === "table");
  const stores = rows.filter(r => r.kind === "asset_store").sort((a,b) => a.name.localeCompare(b.name));
  const assets = rows.filter(r => r.kind === "asset");
  const database = rows.filter(r => r.kind === "database");
  assert.equal(database.length, 1);
  assert.equal(database[0].postgres_major, 16);
  assert.deepEqual(database[0].revisions, [schema]);
  assert.equal(rows.length, tableRows.length + stores.length + assets.length + 1);
  const names = tableRows.map(r => r.name).sort();
  assert.equal(names.length, expectedCount);
  assert.equal(new Set(names).size,names.length);
  assert.equal(sha(JSON.stringify(names)), namesHash, "Quiesced table coverage differs from the reviewed schema.");
  const count = n => Number.isSafeInteger(n) && n >= 0;
  for (const t of tableRows) assert.ok(count(t.rows) && fingerprint.test(t.sha256), "Invalid table fingerprint.");
  assert.deepEqual(stores.map(r => r.name), ["brief_sources", "document_assets"]);
  assert.equal(new Set(assets.map(a => a.store + "/" + a.id)).size, assets.length);
  for (const a of assets) assert.ok(stores.some(s => s.name === a.store) && typeof a.id === "string" && a.id && count(a.size_bytes) && fingerprint.test(a.sha256), "Invalid asset fingerprint.");
  for (const s of stores) {
    const items = assets.filter(a => a.store === s.name);
    assert.equal(s.present, true);
    assert.equal(s.count, items.length);
    assert.equal(s.content_bytes, items.reduce((n,a) => n + a.size_bytes, 0));
  }
  return {sha256: sha(raw), table_count: tableRows.length, total_rows: tableRows.reduce((n,t) => n + t.rows, 0),
    private_asset_stores: stores.map(({name,count,content_bytes}) => ({name,count,content_bytes}))};
}

export function verifyEvidence(dir, release, baseline, live) {
  const journal = latestJournal(dir);
  const {files, digest} = loadJournal(join(dir, journal));
  const get = name => files[name].trim();
  assert.equal(get("to"), release.selector_sha256, "The latest completed maintenance did not install the candidate.");
  assert.equal(get("from"), release.rollback_selector_sha256, "Latest maintenance did not start from the published rollback selection.");
  assert.equal(get("phase"), "validated");
  assert.equal(files["before.jsonl"], files["rechecked.jsonl"], "Content changed while preparing recovery.");
  assert.equal(files["before.jsonl"], files["after.jsonl"], "Table or PDF content changed across the quiesced switch.");
  const inventory = inventorySummary(files["before.jsonl"], baseline.schema, baseline.tables, release.installation.reviewed_schema_table_names_sha256);

  const binaries = release.checks.maintenance_helper.unchanged_postgres_engine_bytes.join("\n");
  assert.equal(get("binaries.before"), binaries, "The source database binaries differ from the freeze.");
  assert.equal(get("binaries.after"), binaries, "The target database binaries differ from the freeze.");
  assert.equal(live.binaries, binaries, "The live PostgreSQL binaries differ from the release.");
  const [id, version, path, schema, recovery] = get("cluster").split("|");
  assert.ok(["f","false"].includes(recovery));
  assert.deepEqual([id,version,path,schema], [baseline.cluster_system_identifier,baseline.server_version_num,volumePath,baseline.schema]);
  assert.equal(live.cluster, get("cluster"), "Live PostgreSQL identity, version, data directory, recovery state or schema differs.");
  assert.equal(live.volume, volume);
  assert.equal(baseline.volume, volume);
  assert.equal(baseline.postgres_image, release.postgres.rollback_id);
  assert.equal(live.readonly_data_mount, true);
  assert.equal(live.backend_ready, true, "The current backend database and schema readiness probe failed.");
  assert.equal(live.frontend_ready, true, "Local authentication configuration is unavailable.");
  const selected = {};
  for (const role of roles) {
    const p = role === "postgres" || role === "frontend" ? role : "backend";
    const sourceId = get(role + ".original-id"), selectedId = get(role + ".selected-id"), pin = get(role + ".selected-image");
    assert.match(sourceId, fingerprint);
    assert.match(selectedId, fingerprint);
    assert.notEqual(selectedId, sourceId, "The selected container was not replaced for " + role);
    assert.equal(pin, release[p].id, "The journal image pin differs for " + role);
    const r = live.roles[role];
    assert.equal(r.project, project);
    assert.equal(r.service, role);
    assert.equal(r.image, pin, "Unexpected live image selection for " + role);
    assert.equal(r.id, selectedId, "The current " + role + " container differs from the completed switch. A later recreation needs separate installation evidence. Its identity alone does not establish data loss.");
    assert.equal(r.state, "running");
    assert.equal(r.restarting, false);
    assert.equal(r.restart_policy, "unless-stopped");
    if (["postgres","backend","frontend"].includes(role)) {
      assert.equal(r.health, "healthy");
      const port = {postgres:5432,backend:8000,frontend:3000}[role];
      assert.equal(r.binding, port + "/tcp=127.0.0.1:" + port);
    } else {
      assert.equal(r.binding, "");
      assert.equal(r.worker_present, true, "Expected worker process is unavailable for " + role);
    }
    selected[role] = {original_id: sourceId, selected_id: selectedId, image: pin};
  }
  return {journal, journal_manifest_sha256: digest, source_selector_sha256: get("from"), target_selector_sha256: get("to"),
    original_cluster_identifier:id, server_version_num:version, schema, named_volume:volume,
    postgres_binaries_sha256:sha(files["binaries.after"]), selected_roles:selected, quiesced_inventory:inventory};
}

export function publishProof(reviews, proof, observation, historicalSha) {
  const name = "integrated-installed-preservation-" + proof.journal.slice("maintenance-complete-".length) + ".json";
  const primary = join(reviews, name);
  const value = {
    scope:"Evidence for the maintenance interval before writers restarted. Live readiness and disk figures were sampled at the later postcheck.",
    historical_receipt:"integrated-installed-preservation-20261206.json", historical_receipt_sha256:historicalSha,
    preservation:proof, current_observation:observation
  };
  const verifyExisting = () => {
    const existing = JSON.parse(regular(primary));
    assert.equal(existing.historical_receipt_sha256, historicalSha);
    assert.deepEqual(existing.preservation, proof, "This operation has a different existing receipt. Inspect the retained evidence.");
  };
  if (existsSync(primary)) { verifyExisting(); return name; }
  const temporary = primary + ".pending-" + randomUUID();
  writeFileSync(temporary, JSON.stringify(value, null, 2) + "\n", {flag:"wx"});
  try {
    try { linkSync(temporary, primary); }
    catch (err) { if (err.code !== "EEXIST") throw err; verifyExisting(); }
  } finally { unlinkSync(temporary); }
  return name;
}
