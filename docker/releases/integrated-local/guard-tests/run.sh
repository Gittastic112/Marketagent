#!/bin/bash
set -euo pipefail
root=$(mktemp -d "${TMPDIR:-/tmp}/marketagent-guard-fixture.XXXXXXXX")
trap 'rm -rf "$root"' EXIT
harness="$(cd "$(dirname "$0")" && pwd)/harness.sh"
cd "$(dirname "$harness")/../../../.."
invoke() { bash "$harness" "$case_dir" "$1"; }
try_run() {
    local wanted=$1 got=0
    invoke run > "$case_dir/last.log" 2>&1 || got=$?
    [[ "$got" == "$wanted" ]] || { cat "$case_dir/last.log"; echo "expected $wanted, got $got"; exit 2; }
}
phase_is() { [[ "$(cat "$case_dir/release/maintenance-active/phase")" == "$1" ]]; }
case_dir="$root/backup-retry"
invoke init
touch "$case_dir/state/backup-fail"
try_run 31
phase_is quiesce
[[ "$(cat "$case_dir/base/active")" == old-selector && ! -f "$case_dir/release/maintenance-active/backup" ]]
[[ "$(cat "$case_dir/state/postgres-status")" == running && "$(cat "$case_dir/state/backend-status")" == running ]]
[[ "$(cat "$case_dir/state/scheduler-status")" == running && "$(cat "$case_dir/state/source_scheduler-status")" == running ]]
mv "$case_dir/state/backup-fail" "$case_dir/state/backup-failed-once"
try_run 0
[[ "$(cat "$case_dir/base/active")" == new-selector && ! -d "$case_dir/release/maintenance-active" ]]
cp "$case_dir/state/events" "$case_dir/before-repeat"
try_run 0
cmp -s "$case_dir/state/events" "$case_dir/before-repeat"
echo 'PASS backup-failure retry on unchanged cluster and no-action final repeat'
node - "$case_dir/release" <<'JS'
const fs=require("node:fs"),p=require("node:path"),assert=require("node:assert/strict"),crypto=require("node:crypto");
const dir=process.argv[2],journals=fs.readdirSync(dir).filter(n=>n.startsWith("maintenance-complete-"));
assert.equal(journals.length,1);
const root=p.join(dir,journals[0]),lines=fs.readFileSync(p.join(root,"verified.sha256"),"utf8").trimEnd().split("\n");
assert.equal(lines.length,24);
for(const line of lines){
  const [,digest,file]=/^([0-9a-f]{64})  ([a-z_.-]+)$/.exec(line);
  assert.equal(crypto.hash("sha256",fs.readFileSync(p.join(root,file))),digest);
}
for(const role of ["postgres","frontend","backend","scheduler","source_scheduler"]){
  for(const field of ["original-id","selected-id","selected-image"])assert.ok(lines.some(l=>l.endsWith("  "+role+"."+field)));
}
console.log("PASS exact release helper sealed the quiesced inventories, selectors, databases and five role identities");
JS

case_dir="$root/switch-retry"
invoke init
echo 999 > "$case_dir/state/control-id"
try_run 41
phase_is switch
grep -q 'Offline PostgreSQL cluster identity differs' "$case_dir/last.log"
[[ "$(cat "$case_dir/state/postgres-status")" == exited && "$(cat "$case_dir/base/active")" == old-selector ]]
echo incorrect-mount > "$case_dir/state/mount"
try_run 41
grep -q 'PostgreSQL mount changed' "$case_dir/last.log"
echo 'market-intelligence-md-filescopy_marketintel_postgres_data' > "$case_dir/state/mount"
echo invalid-backup > "$case_dir/base/backups/mock-backup/inventory"
try_run 41
grep -q 'recorded pre-switch recovery set no longer validates' "$case_dir/last.log"
cp "$case_dir/state/inventory" "$case_dir/base/backups/mock-backup/inventory"
echo 101 > "$case_dir/state/control-id"
echo 'shut down in recovery' > "$case_dir/state/control-state"
try_run 41
grep -q 'did not report a clean shutdown' "$case_dir/last.log"
echo 'shut down' > "$case_dir/state/control-state"
cp "$case_dir/state/cluster" "$case_dir/old-cluster"
echo '101|160009|/var/lib/postgresql/data|other-head|false' > "$case_dir/state/cluster"
try_run 41
grep -q 'Cluster, server version, migration head or data directory changed' "$case_dir/last.log"
phase_is switch
[[ "$(cat "$case_dir/state/postgres-status")" == running && "$(cat "$case_dir/state/backend-status")" == exited ]]
cp "$case_dir/old-cluster" "$case_dir/state/cluster"
cp "$case_dir/state/inventory" "$case_dir/old-data"
echo changed-content > "$case_dir/state/inventory"
try_run 41
grep -q 'Table or PDF contents differ' "$case_dir/last.log"
cp "$case_dir/old-data" "$case_dir/state/inventory"
try_run 0
echo 'PASS switch retry rejects wrong original mount, offline cluster, dirty recovery state, mismatched backup, wrong online schema and changed table/PDF contents'
case_dir="$root/changed-quiesce"
invoke init
touch "$case_dir/state/backup-fail"
try_run 31
phase_is quiesce
cp "$case_dir/release/maintenance-active/cluster" "$case_dir/retained-cluster"
cp "$case_dir/release/maintenance-active/before.jsonl" "$case_dir/retained-data"
mv "$case_dir/state/backup-fail" "$case_dir/state/backup-failed-once"
echo '102|160009|/var/lib/postgresql/data|mock_head|false' > "$case_dir/state/cluster"
echo 102 > "$case_dir/state/control-id"
echo replaced-data > "$case_dir/state/inventory"
got=0
invoke run > "$case_dir/last.log" 2>&1 || got=$?
[[ $got -eq 41 ]]
grep -q 'original cluster identity changed' "$case_dir/last.log"
cmp -s "$case_dir/retained-cluster" "$case_dir/release/maintenance-active/cluster"
cmp -s "$case_dir/retained-data" "$case_dir/release/maintenance-active/before.jsonl"
cp "$case_dir/retained-cluster" "$case_dir/state/cluster"
echo 101 > "$case_dir/state/control-id"
echo changed > "$case_dir/state/binaries"
try_run 41
grep -q 'original PostgreSQL binary changed' "$case_dir/last.log"
echo mock-binary-A > "$case_dir/state/binaries"
touch "$case_dir/state/backend-replaced"
try_run 41
grep -q 'original service was replaced' "$case_dir/last.log"
mv "$case_dir/state/backend-replaced" "$case_dir/state/backend-was-replaced"
try_run 0
ls "$case_dir/release/maintenance-complete-"*/before-retry.*.jsonl >/dev/null
cmp -s "$case_dir/retained-data" "$case_dir/release/maintenance-complete-"*/before-retry.*.jsonl
cmp -s "$case_dir/state/inventory" "$case_dir/release/maintenance-complete-"*/after.jsonl
echo 'PASS quiesce retry retains original cluster, binaries, and role identities; renewed data preserves old inventory'
for subject in cluster binaries role; do
    case_dir="$root/auto-resume-$subject"; invoke init
    touch "$case_dir/state/backup-fail"; echo "$subject" > "$case_dir/state/change-during-backup"
    try_run 31
    grep -q 'Inspect the original services' "$case_dir/last.log"
    for role in frontend backend scheduler source_scheduler; do [[ "$(cat "$case_dir/state/$role-status")" == exited ]]; done
    ! grep -q '^start ' "$case_dir/state/events"
    echo "PASS auto-resume rejects changed $subject and starts zero roles"
done
