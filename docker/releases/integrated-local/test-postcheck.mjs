import assert from "node:assert/strict";
import test from "node:test";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { project, roles, sha, volume } from "./preservation-journal.mjs";
import { currentPool, verifyInstalled } from "./verify-installed.mjs";

const stage = dirname(fileURLToPath(import.meta.url));
const realReviews = resolve(stage, "../../../data/reviews");
const publicRelease = "@PUBLIC_RELEASE@";
const oldReceipt = "integrated-installed-preservation-20261206.json";
const candidate = JSON.parse(readFileSync(join(realReviews,publicRelease)));
const baseline = JSON.parse(readFileSync(join(realReviews,oldReceipt))).baseline;
const mockTableNames = Array.from({length:baseline.tables},(_,i)=>"mock_table_"+i);
const operation = "maintenance-complete-20261207T082000Z-101";
const historicalSha = sha(readFileSync(join(realReviews,oldReceipt)));
const put = (dir,file,body) => writeFileSync(join(dir,file),body);
const get = (dir,file) => readFileSync(join(dir,file),"utf8");
const id = label => sha(label);
function fixture(t) {
  const base = mkdtempSync(join(tmpdir(),"marketagent-postcheck-fixture-"));
  t.after(() => rmSync(base,{recursive:true,force:true}));
  const dir = join(base,"output/milestones/integrated-local-repaired-20261206");
  const reviews = join(base,"data/reviews");
  const lock = join(base,"output/milestones/financial-automation-20261206/activation.lock");
  for (const path of [dir,reviews,dirname(lock)]) mkdirSync(path,{recursive:true});
  for (const file of [oldReceipt,publicRelease]) copyFileSync(join(realReviews,file),join(reviews,file));
  const files = ["activate.command","postgres-maintenance.sh","runtime-images.previous.yml","runtime-images.candidate.yml",
    ...Object.keys(candidate.installation.postcheck_file_sha256)];
  for (const file of files) copyFileSync(join(stage,file),join(dir,file));
  const fixtureRelease = structuredClone(candidate);
  fixtureRelease.installation.reviewed_schema_table_names_sha256 = sha(JSON.stringify([...mockTableNames].sort()));
  for (const path of [join(dir,"verification.json"),join(reviews,publicRelease)]) writeFileSync(path,JSON.stringify(fixtureRelease));

  const inventory = [
    {kind:"database",postgres_major:16,revisions:[baseline.schema]},
    ...mockTableNames.map(name => ({kind:"table",name,rows:5,sha256:id(name+" mock values changed since December 6")})),
    {kind:"asset_store",name:"brief_sources",present:true,count:0,content_bytes:0},
    {kind:"asset_store",name:"document_assets",present:true,count:1,content_bytes:3},
    {kind:"asset",store:"document_assets",id:"mock",size_bytes:3,sha256:id("abc")}
  ].map(r=>JSON.stringify(r)).join("\n")+"\n";
  const binaries = candidate.checks.maintenance_helper.unchanged_postgres_engine_bytes.join("\n");
  const cluster = [baseline.cluster_system_identifier,baseline.server_version_num,"/var/lib/postgresql/data",baseline.schema,"false"].join("|");
  const live = {cluster,volume,binaries,readonly_data_mount:true,backend_ready:true,frontend_ready:true,roles:{},observation:{at_utc:"2026-12-07T08:23:00Z",database_bytes:9852}};
  function makeJournal(name,reverse=false) {
    const j = join(dir,name); mkdirSync(j);
    const source = reverse ? candidate.selector_sha256 : candidate.rollback_selector_sha256;
    const target = reverse ? candidate.rollback_selector_sha256 : candidate.selector_sha256;
    for (const [file,value] of Object.entries({from:source,to:target,phase:"validated",cluster,"binaries.before":binaries,"binaries.after":binaries})) put(j,file,value+"\n");
    for (const name of ["before.jsonl","rechecked.jsonl","after.jsonl"]) put(j,name,inventory);
    for (const role of roles) {
      const img = candidate[role==="frontend"||role==="postgres"?role:"backend"][reverse?"rollback_id":"id"];
      const selected = id(name+role+"-selected");
      put(j,role+".original-id",id(name+role+"-prior")+"\n");
      put(j,role+".selected-id",selected+"\n");
      put(j,role+".selected-image",img+"\n");
      const port = {postgres:5432,backend:8000,frontend:3000}[role];
      live.roles[role] = {id:selected,image:img,project,service:role,state:"running",restarting:false,restart_policy:"unless-stopped",
        health:port?"healthy":"",binding:port?port+"/tcp=127.0.0.1:"+port:"",worker_present:!port};
    }
    seal(j); return j;
  }
  function seal(j) {
    put(j,"verified.sha256",readdirSync(j).filter(f=>f!=="verified.sha256").sort().map(f=>sha(readFileSync(join(j,f)))+"  "+f).join("\n")+"\n");
  }
  const journal = makeJournal(operation);
  const run = observe => verifyInstalled(dir,observe||(()=>live));
  const publications = () => readdirSync(reviews).filter(f=>f!==publicRelease && f!==oldReceipt);
  const unchanged = () => {assert.equal(sha(readFileSync(join(reviews,oldReceipt))),historicalSha); assert.deepEqual(publications(),[]);};
  return {dir,journal,live,reviews,lock,run,seal,makeJournal,publications,unchanged};
}

test("quiesced contents admit earlier and later normal writes; repeat retains first receipt", t => {
  const f=fixture(t); const first=f.run(); const file=join(f.reviews,f.publications()[0]);
  const text=readFileSync(file,"utf8"), report=JSON.parse(text);
  assert.equal(report.preservation.quiesced_inventory.total_rows,5*baseline.tables);
  assert.deepEqual(report.preservation.quiesced_inventory.private_asset_stores.map(a=>a.count),[0,1]);
  assert.equal(report.preservation.selected_roles.postgres.selected_id,f.live.roles.postgres.id);
  f.live.observation.database_bytes+=2000; f.live.observation.at_utc="2026-12-07T09:00:00Z";
  assert.deepEqual(f.run(),first);assert.equal(readFileSync(file,"utf8"),text);
  assert.equal(sha(readFileSync(join(f.reviews,oldReceipt))),historicalSha);assert.equal(f.publications().length,1);
});

for (const [label,change,pattern] of [
  ["unsealed content corruption",f=>put(f.journal,"after.jsonl","corrupt\n"),/hash differs/],
  ["resealed mismatching frozen data",f=>{put(f.journal,"after.jsonl",get(f.journal,"after.jsonl").replace('"rows":5','"rows":8'));f.seal(f.journal);},/quiesced switch/],
  ["backup-time drift",f=>{put(f.journal,"rechecked.jsonl","drift");f.seal(f.journal);},/preparing recovery/],
  ["unrecognized table/PDF inventory",f=>{for(const p of ["before.jsonl","rechecked.jsonl","after.jsonl"])put(f.journal,p,"{}\n");f.seal(f.journal);},/0 !== 1/],
  ["missing PDF bytes",f=>{for(const p of ["before.jsonl","rechecked.jsonl","after.jsonl"])put(f.journal,p,get(f.journal,p).split("\n").filter(l=>!l.includes('"kind":"asset"')).join("\n"));f.seal(f.journal);},/1 !== 0/],
  ["latest operation is rollback even when old apply exists",f=>f.makeJournal("maintenance-complete-20261207T083000Z-123",true),/did not install the candidate/],
  ["active journal after successful switch",f=>mkdirSync(join(f.dir,"maintenance-active")),/in progress/],
  ["no-op without successful journal",f=>renameSync(f.journal,join(f.dir,"mock-removed")),/No completed/],
  ["active maintenance lock",f=>mkdirSync(f.lock),/in progress/],
  ["stale container ID after legitimate recreation",f=>{f.live.roles.backend.id=id("legitimate recreation");},/separate installation evidence/],
  ["foreign live image",f=>{f.live.roles.backend.image=candidate.backend.rollback_id;},/Unexpected live image/],
  ["foreign image pinned in journal",f=>{put(f.journal,"backend.selected-image",candidate.backend.rollback_id+"\n");f.seal(f.journal);},/journal image pin/],
  ["foreign project",f=>{f.live.roles.frontend.project="other";},/Expected values to be strictly equal/],
  ["wrong cluster",f=>{f.live.cluster="foreign cluster";},/PostgreSQL identity/],
  ["wrong named volume",f=>{f.live.volume="foreign volume";},/Expected values to be strictly equal/],
  ["wrong PostgreSQL tool binary",f=>{f.live.binaries="other";},/live PostgreSQL binaries/],
  ["unready backend",f=>{f.live.backend_ready=false;},/backend database and schema/],
  ["unconfigured frontend",f=>{f.live.frontend_ready=false;},/authentication configuration/],
  ["unhealthy pool member",f=>{f.live.roles.postgres.health="starting";},/Expected values to be strictly equal/],
  ["source worker not ready",f=>{f.live.roles.source_scheduler.worker_present=false;},/worker process/],
  ["non-loopback binding",f=>{f.live.roles.postgres.binding="5432\/tcp=0.0.0.0:5432";},/Expected values to be strictly equal/],
  ["changed selector pin",f=>put(f.dir,"runtime-images.candidate.yml","changed\n"),/published release hash/],
  ["changed verifier",f=>put(f.dir,"verify-installed.mjs","changed\n"),/released postcheck changed/],
  ["conflicting journal timestamps",f=>f.makeJournal("maintenance-complete-20261207T082000Z-102"),/Ambiguous/],
]) test(label+" leaves both historical and prospective evidence untouched",t=>{const f=fixture(t);change(f);assert.throws(()=>f.run(),pattern);f.unchanged();});

test("transient failure retries, no-op repetition and subsequent rollback/reapply preserve separate evidence",t=>{
  const f=fixture(t);
  f.live.frontend_ready=false;assert.throws(()=>f.run(),/authentication/);f.unchanged();
  f.live.frontend_ready=true;f.run(); const [first]=f.publications();
  const saved=get(f.reviews,first);
  f.run();assert.deepEqual(f.publications(),[first]);
  f.makeJournal("maintenance-complete-20261207T083000Z-103",true);
  assert.throws(()=>f.run(),/did not install the candidate/);assert.deepEqual(f.publications(),[first]);
  f.makeJournal("maintenance-complete-20261207T084000Z-104");f.run();
  assert.equal(f.publications().length,2);assert.equal(get(f.reviews,first),saved);
  assert.equal(sha(readFileSync(join(f.reviews,oldReceipt))),historicalSha);
});

test("late checks before publication and after first receipt still fail on stale/unready services",t=>{
  const f=fixture(t);
  const late=()=>{throw new Error("late postcheck query failed");};
  assert.throws(()=>f.run(late),/late postcheck/);f.unchanged();assert.equal(existsSync(f.lock),false);
  f.run(); const file=f.publications()[0], saved=get(f.reviews,file);
  f.live.roles.scheduler.worker_present=false;assert.throws(()=>f.run(),/worker process/);
  assert.equal(get(f.reviews,file),saved);assert.equal(existsSync(f.lock),false);
});

test("normal read-only runtime probes feed a successful postcheck; HTTP 200 with unconfigured local auth fails",t=>{
  const f=fixture(t), observed=[];
  let configured=true, replacing=false;
  function mockRuntime(command,args) {
    observed.push([command,...args].join(" "));
    if(command==="curl"){
      if(args.at(-1)==="http://127.0.0.1:3000/api/auth/readiness")return JSON.stringify({mode:"local_single_user",configured});
      assert.equal(args.at(-1),"http://127.0.0.1:8000/api/readiness");
      return JSON.stringify({data:{status:"ready",database_status:"ready",schema_status:"ready"}});
    }
    if(args[0]==="container"){
      assert.deepEqual(args.slice(0,3),["container","inspect","-f"]);
      const format=args[3], reference=args[4];
      if(reference.startsWith("market_intel_")){
        const role=reference.slice("market_intel_".length),r=f.live.roles[role];
        if(format==="{{.Id}}")return replacing && role==="backend" ? id("replaced concurrently") : r.id;
        assert.ok(format.includes("com.docker.compose.service")&&format.includes(".State.Restarting"));
        return [project,role,r.id,r.image,"running","false","unless-stopped",r.health,0].join("|");
      }
      const found=Object.values(f.live.roles).find(r=>r.id===reference);assert.ok(found);
      if(format.includes("PortBindings"))return found.binding;
      if(format.includes("/workspace/data"))return "bind false";
      assert.ok(format.includes("/var/lib/postgresql/data"));return "volume|"+volume+"|true";
    }
    assert.equal(args[0],"exec");
    if(args.includes("python")){
      assert.ok(args[3]==="-c" && args[4].includes("cmdline"));
      assert.ok(["app.workers.daily_brief_scheduler","app.workers.valuation_source_scheduler"].includes(args.at(-1)));
      return "";
    }
    if(args.includes("sha256sum"))return f.live.binaries;
    if(args.includes("df"))return "Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/mock 1000 120 880 12% /mock";
    assert.ok(args.includes("PGOPTIONS=-c default_transaction_read_only=on -c statement_timeout=10000"));
    assert.ok(args.includes("psql"));
    if(args.at(-1).includes("pg_database_size"))return "4200";
    assert.ok(args.at(-1).includes("pg_control_system"));return f.live.cluster;
  }
  const read=base=>currentPool(base,mockRuntime);
  configured=false;assert.throws(()=>f.run(read),/authentication configuration/);f.unchanged();
  configured=true;replacing=true;assert.throws(()=>f.run(read),/recreated during the live postcheck/);f.unchanged();
  replacing=false;f.run(read);
  const report=JSON.parse(get(f.reviews,f.publications()[0]));
  assert.equal(report.current_observation.database_bytes,4200);
  assert.equal(report.current_observation.postgres_filesystem.available_bytes,880*1024);
  assert.ok(observed.every(call=>!call.includes(".Config.Env") && !call.includes("SELECT *")));
  assert.equal(observed.filter(call=>call.includes("app.workers.valuation_source_scheduler")).length,3);
});
