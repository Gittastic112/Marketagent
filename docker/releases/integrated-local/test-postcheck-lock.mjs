import assert from "node:assert/strict";
import { execFile, execFileSync, spawnSync } from "node:child_process";
import { existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, rmSync, unlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { setTimeout } from "node:timers/promises";
import { acquirePostcheckLock } from "./postcheck-lock.mjs";

const stage=dirname(fileURLToPath(import.meta.url)),base=resolve(stage,"../../..");
function fixture(t) {
  const root=mkdtempSync(join(tmpdir(),"marketagent-lock-proof-"));
  t.after(()=>rmSync(root,{recursive:true,force:true}));
  return {root,path:join(root,"activation.lock")};
}
test("a live postcheck prevents the exact installer's mkdir and releases its own regular file",t=>{
  const {root}=fixture(t);
  const harness=join(stage,"guard-tests/harness.sh");
  execFileSync("/bin/bash",[harness,root,"init"],{cwd:base});
  const path=join(root,"base/output/milestones/financial-automation-20261206/activation.lock");
  const lease=acquirePostcheckLock(path);
  assert.ok(lstatSync(path).isFile());
  const other=spawnSync("/bin/bash",[harness,root,"run"],{cwd:base,encoding:"utf8"});
  assert.equal(other.status,41);assert.match(other.stderr,/Another local activation holds the maintenance lock/);
  lease.assertHeld();lease.release();lease.release();assert.equal(existsSync(path),false);
  assert.equal(readFileSync(join(root,"base/active"),"utf8").trim(),"old-selector");
  assert.equal(existsSync(join(root,"release/maintenance-active")),false);
});
test("the running unmodified installer excludes the verifier until the guarded switch ends",async t=>{
  const {root}=fixture(t),harness=join(stage,"guard-tests/harness.sh");
  execFileSync("/bin/bash",[harness,root,"init"],{cwd:base});
  const path=join(root,"base/output/milestones/financial-automation-20261206/activation.lock");
  const backup=join(root,"base/scripts/backup_local.sh"),script=readFileSync(backup,"utf8");
  const waitScript='touch "$MOCK_STORAGE/test-entered-backup"\nfor i in {1..200}; do [[ -e "$MOCK_STORAGE/test-release" ]] && break; sleep 0.05; done';
  writeFileSync(backup,script.replace("set -eu","set -eu\n"+waitScript));
  const run=promisify(execFile)("/bin/bash",[harness,root,"run"],{cwd:base});
  // Attach a rejection handler immediately while awaiting the in-flight guard.
  run.catch(()=>{});
  try {
    for(let i=0;i<150 && !existsSync(join(root,"state/test-entered-backup"));i++) await setTimeout(50);
    assert.ok(existsSync(join(root,"state/test-entered-backup")),"Mock guarded backup did not start.");
    assert.throws(()=>acquirePostcheckLock(path),/interrupted installer's directory/);
    assert.ok(lstatSync(path).isDirectory());
  } finally {
    writeFileSync(join(root,"state/test-release"),"done");
    await run;
  }
  assert.equal(existsSync(path),false);
  const lease=acquirePostcheckLock(path);lease.release();assert.equal(existsSync(path),false);
});
test("a hard-interrupted marker identifies its owner and survives a failed acquisition",t=>{
  const {path}=fixture(t);
  const marker="Marketagent postcheck pid=99999998 token=abcd-0123\n";
  writeFileSync(path,marker);
  assert.throws(()=>acquirePostcheckLock(path),/PID 99999998.*confirm that PID has exited.*remove only/);
  assert.equal(readFileSync(path,"utf8"),marker);
  writeFileSync(path,"");
  assert.throws(()=>acquirePostcheckLock(path),/interrupted before its owner was recorded.*confirm the same marker is abandoned/);
  assert.equal(readFileSync(path,"utf8"),"");
});
test("a verifier which lost its lock refuses publication and leaves a later verifier's marker",t=>{
  const {path}=fixture(t),first=acquirePostcheckLock(path);
  unlinkSync(path);const second=acquirePostcheckLock(path);
  assert.throws(()=>first.assertHeld(),/ownership changed/);
  first.release();second.assertHeld();second.release();assert.equal(existsSync(path),false);
});
test("late cleanup retains a replacement installer directory",t=>{
  const {path}=fixture(t),first=acquirePostcheckLock(path);
  unlinkSync(path);mkdirSync(path);assert.throws(()=>first.assertHeld(),/ownership changed/);
  first.release();assert.ok(lstatSync(path).isDirectory());
});
