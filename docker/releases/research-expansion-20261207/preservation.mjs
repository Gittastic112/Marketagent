import {createHash} from "node:crypto";
import {createReadStream} from "node:fs";
import {lstat, readFile} from "node:fs/promises";
import {join} from "node:path";

export const OLD_HEAD = "x6x6x6x6x6x6";
export const NEW_HEAD = "ad04jobcount";
export const ADDED = ["company_research_list_members", "company_research_lists", "research_preset_revisions",
  "research_replay_requests", "reviewed_financial_period_revisions", "source_jobs", "source_worker_heartbeats",
  "transcript_passage_reviews", "transcript_poll_schedules"].sort();
const INV_SHA = "243fdfb3c8ecfe8f6685ac487246213cb0067634265e2ef0a1786b26c33ec76a";
const DDL_SHA = "064ad3b65503fd1e9ef4ce8c56dad5fe0eed4d53cb2968fbfe5508182ccbad93";
export const sha = data => createHash("sha256").update(data).digest("hex");
export function expect(condition, message) { if (!condition) throw new Error(message); }
export function allowOriginalRestart(phase, committedHead, predecessorSelectorActive) {
  return ["quiescing","migrating"].includes(phase) && committedHead===OLD_HEAD && predecessorSelectorActive;
}
export function canonical(value) {
  if (Array.isArray(value)) return value.map(canonical);
  if (!value || typeof value !== "object") return value;
  return Object.fromEntries(Object.keys(value).sort().map(k => [k, canonical(value[k])]));
}
export const normalize = records => records.map(o => JSON.stringify(canonical(o))).sort().join("\n");
export const readJson = async p => JSON.parse(await readFile(p, "utf8"));
async function fileHash(path) {
  expect((await lstat(path)).isFile(), "Recovery evidence must be a regular file.");
  const hash = createHash("sha256");
  for await (const data of createReadStream(path)) hash.update(data);
  return hash.digest("hex");
}
export async function verifiedRecovery(dir, receiptPath, candidateId) {
  expect((await lstat(dir)).isDirectory(), "Recovery directory must be a regular directory.");
  const p = n => join(dir, n);
  const manifestSha = await fileHash(p("manifest.json"));
  const complete = await readJson(p("COMPLETE")), m = await readJson(p("manifest.json")), receipt = await readJson(receiptPath);
  expect(complete.format_version === 3 && complete.manifest_sha256 === manifestSha && m.format_version === 3
    && m.verification_basis === "restored_dump" && m.fingerprint_algorithm === "postgres16-jsonb-sorted-row-sha256-v1"
    && m.postgres_major === 16 && JSON.stringify(m.alembic_revisions) === JSON.stringify([OLD_HEAD]), "Recovery marker, restored-dump basis or revision differs.");
  const files = ["database.dump","record_counts.tsv","content_inventory.json","manifest.json"];
  const entries = (await readFile(p("checksums.sha256"), "utf8")).trim().split("\n").map(line => line.split("  "));
  expect(entries.length === files.length && entries.every(e => e.length === 2 && files.includes(e[1]))
    && new Set(entries.map(e => e[1])).size === files.length, "Checksum coverage differs.");
  for (const [expected,name] of entries) expect(await fileHash(p(name)) === expected, "A recovery checksum differs.");
  const rawHash = await fileHash(p("inventory.raw.jsonl"));
  const raw = (await readFile(p("inventory.raw.jsonl"),"utf8")).trim().split("\n").map(line => JSON.parse(line));
  expect(normalize(raw) === normalize(await readJson(p("content_inventory.json"))), "Recovery inventory variants differ.");
  const originals = raw.filter(x => x.kind === "table" && x.name !== "alembic_version");
  expect(receipt.verified === true && receipt.original_assets_verified === true && receipt.from_head === OLD_HEAD
    && receipt.to_head === NEW_HEAD && receipt.candidate_backend_id === candidateId
    && receipt.backup_manifest_sha256 === manifestSha && receipt.original_inventory_sha256 === rawHash
    && receipt.unchanged_original_tables === originals.length && Array.isArray(receipt.added_tables)
    && JSON.stringify([...receipt.added_tables].sort()) === JSON.stringify(ADDED), "Rehearsal does not certify this backup, image and full migration.");
  expect(originals.length > 0 && raw.some(x => x.kind === "asset" && x.store === "document_assets")
    && raw.filter(x => x.kind === "asset_store").length === 2, "Recovery evidence lacks original tables or PDF stores.");
  return {raw, manifestSha, rawHash};
}
export function compareAfter(old, after) {
  const expected = old.filter(x=>x.kind!=="database" && !(x.kind==="table" && x.name==="alembic_version"));
  const actual = after.filter(x=>x.kind!=="database" && !(x.kind==="table" && (x.name==="alembic_version" || ADDED.includes(x.name))));
  const fresh=after.filter(x=>x.kind==="table" && ADDED.includes(x.name));
  expect(normalize(expected)===normalize(actual) && fresh.length===ADDED.length && fresh.every(x=>x.rows===0 && x.sha256===sha(""))
    && after.some(x=>x.kind==="database" && x.postgres_major===16 && JSON.stringify(x.revisions)===JSON.stringify([NEW_HEAD])),
    "Original data, source bytes, expected new tables or installed head differ.");
}
export function checkedInventory(sql) {
  expect(sha(sql)===INV_SHA, "The inventory SQL differs from the reviewed recovery algorithm.");
  return sql;
}
export function migrationSQL(ddl, inventory, rows) {
  checkedInventory(inventory);
  expect(sha(ddl)===DDL_SHA, "The candidate migration SQL differs from the reviewed released expansion.");
  const body=ddl.trim().slice("BEGIN;".length,-"COMMIT;".length);
  const tables=rows.filter(x=>x.kind==="table").map(x=>x.name).sort();
  expect(tables.includes("alembic_version") && tables.every(t=>/^[a-z_][a-z0-9_]*$/.test(t)), "Invalid source table identity.");
  const locks=tables.map(t=>'public."'+t+'"').join(", ");
  const data=Buffer.from(JSON.stringify(rows)).toString("base64");
  const compute=inventory.slice(inventory.indexOf("SET LOCAL TIME ZONE"),inventory.indexOf("SELECT payload::text FROM mi_recovery_inventory"));
  const added=ADDED.map(x=>"'"+x+"'").join(",");
  // Compare full inventories with EXCEPT ALL in both directions, including both original-byte stores.
  const check=(actual,expected)=>`DO $$ BEGIN IF EXISTS( ( ${actual} EXCEPT ALL ${expected} ) UNION ALL ( ${expected} EXCEPT ALL ${actual} ) )
    THEN RAISE EXCEPTION 'Original inventory mismatch'; END IF; END $$;`;
  const expected="SELECT payload FROM expected_inventory";
  const actual="SELECT payload FROM mi_recovery_inventory";
  const oldOnly=" WHERE payload->>'kind' <> 'database' AND NOT (payload->>'kind'='table' AND payload->>'name'='alembic_version')";
  return `\\set ON_ERROR_STOP on
BEGIN;
SET LOCAL lock_timeout='10s';
SET LOCAL statement_timeout='180s';
DO $$ BEGIN IF NOT pg_try_advisory_xact_lock(736218042) THEN RAISE EXCEPTION 'Worker active'; END IF; END $$;
LOCK TABLE ${locks} IN SHARE ROW EXCLUSIVE MODE;
CREATE TEMP TABLE expected_inventory ON COMMIT DROP AS SELECT value AS payload FROM jsonb_array_elements(convert_from(decode('${data}','base64'),'UTF8')::jsonb);
${compute}
${check(actual,expected)}
DROP TABLE pg_temp.mi_recovery_inventory;
${body}
${compute}
${check(actual+oldOnly+" AND NOT (payload->>'kind'='table' AND payload->>'name' IN ("+added+"))", expected+oldOnly)}
DO $$ BEGIN IF (SELECT array_agg(version_num::text) FROM alembic_version) IS DISTINCT FROM ARRAY['${NEW_HEAD}']::text[]
  OR (SELECT count(*) FROM mi_recovery_inventory WHERE payload->>'kind'='table' AND payload->>'name' IN (${added}) AND payload->>'rows'='0' AND payload->>'sha256'='${sha("")}') <> ${ADDED.length}
  THEN RAISE EXCEPTION 'Unexpected candidate head or new-table contents'; END IF; END $$;
COMMIT;
`;
}
