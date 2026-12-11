import {spawnSync} from "node:child_process";
import {existsSync, readFileSync} from "node:fs";
import {mkdir, rename, rm, rmdir, writeFile} from "node:fs/promises";
import {dirname, join, resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {NEW_HEAD, OLD_HEAD, allowOriginalRestart, checkedInventory, compareAfter, expect, migrationSQL, normalize, readJson, sha, verifiedRecovery} from "./preservation.mjs";

const dir=dirname(fileURLToPath(import.meta.url)), root=resolve(dir,"../../..");
const active=join(root,"output/milestones/product-development-20261107/runtime-images.yml");
const base=join(root,"docker-compose.yml"), previous=join(dir,"runtime-images.previous.yml"), candidate=join(dir,"runtime-images.candidate.yml");
const project="market-intelligence-review-20261112-financial-history", prefix="market_intel_";
const net="market-intelligence-md-filescopy_default", volume="market-intelligence-md-filescopy_marketintel_postgres_data";
const stateDir=join(root,"output/milestones/research-expansion-20261207");
const journalPath=join(stateDir,"activation-state.json"), lock=join(root,"output/milestones/financial-automation-20261206/activation.lock");
const roles=["postgres","backend","frontend","scheduler","source_scheduler"];
const appRoles=["frontend","source_scheduler","scheduler","backend"];
const roleKey=role=>role.endsWith("scheduler")?"backend":role;
const oldIds={backend:"sha256:16c87fd6d06e8131a47fbf113f0bfac45e392f04115d414206e477ac122f9121",
  frontend:"sha256:a0e33a948c21421e37a3d817be7555a566361f32556e034ecd3fe37ae976d319",postgres:"sha256:028d536400ffde7e02b5468d670b8e7a861fccdbda7e68293e008e007476a4e4"};
const docker=process.env.DOCKER_BIN || (existsSync("/Applications/Docker.app/Contents/Resources/bin/docker")?"/Applications/Docker.app/Contents/Resources/bin/docker":"docker");
const opt=process.argv.slice(2), mode=opt.shift() || "--check";
expect(["--check","--apply"].includes(mode),"Usage: activate.command [--check|--apply] [--backup-dir PATH] [--rehearsal-receipt PATH]");
const args={}; while(opt.length){const k=opt.shift();expect(["--backup-dir","--rehearsal-receipt"].includes(k)&&opt[0]&&!args[k],"Invalid parameter.");args[k]=opt.shift();}
const backup=resolve(root,args["--backup-dir"] || "backups/20261208T021203Z-5015-market-intelligence");
const rehearsal=resolve(root,args["--rehearsal-receipt"] || "data/reviews/research-expansion-upgrade-rehearsal-20261207.json");
const manifest=await readJson(join(dir,"images.json"));
const inventory=checkedInventory(readFileSync(join(root,"scripts/recovery_inventory.sql"),"utf8"));
const format=value=>JSON.stringify(value);
function run(cmd, argv, label, input){
  const p=spawnSync(cmd,argv,{encoding:"utf8",input,timeout:300000,maxBuffer:32*1024*1024,stdio:["pipe","pipe","pipe"]});
  expect(p.status===0 && !p.error,label+" failed. Inspect the selected local service or operator setup.");
  return p.stdout;
}
function d(argv,label,input){return run(docker,argv,label,input);}
let composeDriver;
function compose(selector,argv,label){
  if(!composeDriver){
    if(spawnSync(docker,["compose","version"],{stdio:"ignore",timeout:10000}).status===0) composeDriver=[docker,["compose"]];
    else {
      const bundled="/Applications/Docker.app/Contents/Resources/cli-plugins/docker-compose";
      expect(existsSync(bundled) && spawnSync(bundled,["version"],{stdio:"ignore",timeout:10000}).status===0,"Docker Compose is unavailable.");
      composeDriver=[bundled,[]];
    }
  }
  return run(composeDriver[0],[...composeDriver[1],"--project-directory",root,"-p",project,"-f",base,"-f",selector,"--profile","automation",...argv],label);
}
function db(sql, id=prefix+"postgres"){return d(["exec","-i",id,"psql","-X","-w","-qAt","-v","ON_ERROR_STOP=1","-U","marketintel","-d","marketintel","-f","-"],"Database verification",sql);}
const sql=statement=>db("BEGIN READ ONLY; SET LOCAL statement_timeout='15s';\n"+statement+";\nCOMMIT;").trim();
const head=()=>sql("SELECT version_num FROM alembic_version");
const dbFingerprint=()=>db(inventory).trim().split("\n").map(line=>JSON.parse(line));
function service(role) {
  const keys=[".Id",".Image",".State.Status",".HostConfig.RestartPolicy.Name", 'index .Config.Labels "com.docker.compose.project"',
    'index .Config.Labels "com.docker.compose.service"', 'index .Config.Labels "com.docker.compose.project.config_files"',
    "json .HostConfig.PortBindings","json .Mounts","json .NetworkSettings.Networks"];
  const v=d(["container","inspect","--format",keys.map(key=>"{{"+key+"}}").join("\t"),prefix+role],"Service identity").trim().split("\t");
  const [id,image,state,restart,projectId,serviceName,files,bound,mounted,networks]=v;
  expect(projectId===project && serviceName===role && files===base+","+active && restart==="unless-stopped",role+" Compose binding differs.");
  const port=({postgres:"5432",backend:"8000",frontend:"3000"})[role];
  const bindings=JSON.parse(bound)||{}, target=port?{[port+"/tcp"]:[{HostIp:"127.0.0.1",HostPort:port}]}:{};
  expect(format(bindings)===format(target),role+" port binding differs.");
  const mounts=JSON.parse(mounted), networksObject=JSON.parse(networks);
  expect(Object.keys(networksObject).length===1 && net in networksObject,role+" network differs.");
  if(role==="postgres") expect(mounts.length===1 && mounts[0].Type==="volume" && mounts[0].Name===volume &&
      mounts[0].RW && mounts[0].Destination==="/var/lib/postgresql/data","Original PostgreSQL volume differs.");
  else if(role==="backend") expect(mounts.length===1 && mounts[0].Type==="bind" && mounts[0].Source===join(root,"data") &&
      !mounts[0].RW && mounts[0].Destination==="/workspace/data","Read-only source mount differs.");
  else expect(!mounts.length,role+" has an unexpected mount.");
  return {id,image,state};
}
function allServices() {
  const names=d(["ps","-a","--filter","label=com.docker.compose.project="+project,"--format","{{.Names}}"],"Installed roles").trim().split("\n").sort();
  expect(format(names)===format(roles.map(r=>prefix+r).sort()),"An unrecognized or duplicate project service exists.");
  return Object.fromEntries(roles.map(r=>[r,service(r)]));
}
function checkRunning(actual,installed){
  for(const role of roles)expect(actual[role].state==="running" && actual[role].image===(installed?manifest[roleKey(role)].id:oldIds[roleKey(role)]),role+" state or image differs.");
  for(const [role,module] of [["scheduler","daily_brief_scheduler"],["source_scheduler","valuation_source_scheduler"]]){
    expect(d(["container","inspect","-f",'{{.Path}} {{join .Args " "}}',actual[role].id],"Worker command").trim()==="python -m app.workers."+module,
      role+" is running an unexpected command.");
  }
}
function ready(currentHead){
  const get=path=>JSON.parse(run("curl",["-q","-fsS","--max-time","10",path],"Local readiness"));
  const api=get("http://127.0.0.1:8000/api/readiness").data, front=get("http://127.0.0.1:3000/api/auth/readiness");
  expect(api.status==="ready" && api.database_status==="ready" && api.schema_status==="ready" && api.expected_migration_head===currentHead &&
    format(api.current_migration_heads)===format([currentHead]) && front.configured===true && front.mode==="local_single_user","Installed schema/API/local sign-in is not ready.");
}
async function waitReady(currentHead) {
  const until=Date.now()+90000;
  do {
    try {ready(currentHead);return;}
    catch(error){if(Date.now()>=until)throw error;}
    await new Promise(resolve=>setTimeout(resolve,1000));
  } while(true);
}
function quiet(){
  expect(sql(`WITH clock AS (SELECT now() AT TIME ZONE 'America/New_York' AS local_now), financial AS (
      SELECT local_now,local_now::date+n AS due_day FROM clock CROSS JOIN generate_series(0,1) AS n)
    SELECT NOT EXISTS(SELECT FROM processing_runs WHERE status IN ('running','queued') AND run_type IN ('valuation_source_refresh','daily_brief_schedule'))
       AND NOT EXISTS(SELECT FROM daily_brief_schedules WHERE enabled AND (lease_expires_at>now() OR next_run_at<=now()+interval '15 minutes'))
       AND NOT EXISTS(SELECT FROM financial WHERE extract(isodow FROM due_day) BETWEEN 1 AND 5 AND due_day+time '07:00'<=local_now+interval '15 minutes'
          AND NOT EXISTS(SELECT FROM processing_runs WHERE run_type='valuation_source_refresh' AND metadata_json->>'user_id'='local-user' AND metadata_json->>'scheduled_for'=due_day::text))`)==="t","Scheduled work is running or due within 15 minutes.");
}
function pins() {
  expect(sha(readFileSync(base))==="f7665625fa4a82011d1858ef472742c35d5091f815ba25016b4375c714edf4e7" &&
    sha(readFileSync(previous))==="981eaa678fd7fc2e78dc481a96c9e74374b37745deda90f7dc1db51604c105b4" &&
    sha(readFileSync(previous))===manifest.previous_selector_sha256 && sha(readFileSync(candidate))===manifest.selector_sha256,"Base Compose or released selectors differ.");
  for(const role of ["backend","frontend","postgres"]){
    const item=manifest[role];expect(item.previous_id===oldIds[role] && /^sha256:[a-f0-9]{64}$/.test(item.id) &&
      d(["image","inspect","-f","{{.Id}}",item.tag],"Candidate pin").trim()===item.id &&
      d(["image","inspect","-f","{{.Id}}",item.previous_tag],"Prior pin").trim()===oldIds[role],role+" image identity differs.");
    if(role==="postgres"){expect(item.id===oldIds.postgres,"PostgreSQL replacement is outside this upgrade.");continue;}
    const digest=sha(readFileSync(join(dir,role+"-source.sha256")));
    expect(digest===item.source_manifest_sha256 && item.parent_image===oldIds[role] &&
      d(["image","inspect","-f",'{{index .Config.Labels "org.marketagent.release.inputs.sha256"}} {{index .Config.Labels "org.marketagent.runtime.parent"}}',item.id],"Image manifest").trim()===digest+" "+oldIds[role],role+" packaged source or runtime parent differs.");
  }
  let expected=readFileSync(previous,"utf8");
  for (const role of ["backend","frontend"]) expected=expected.replaceAll(manifest[role].previous_tag,manifest[role].tag);
  expect(expected===readFileSync(candidate,"utf8"),"Candidate selector changes settings outside the two released image tags.");
}
async function atomic(path,data){const tmp=path+"."+process.pid+".tmp"; await writeFile(tmp,data,{mode:0o600,flag:"wx"}); await rename(tmp,path);}
const save=journal=>atomic(journalPath,JSON.stringify(journal,null,2)+"\n");
async function installLock(){
  try { await mkdir(lock,{mode:0o700}); }
  catch(e) {
    if(e.code!=="EEXIST")throw e;
    // Serialize stale-owner recovery so competing retries cannot remove a new live lock.
    const reclaim=lock+".reclaim";
    await mkdir(reclaim,{mode:0o700});
    try {
      const marker=join(lock,"expansion-owner.json");
      expect(existsSync(marker),"Another installer owns the activation lock.");
      const owner=await readJson(marker);expect(owner.release==="research-expansion-20261207" && Number.isSafeInteger(owner.pid) && owner.pid>0,"Unknown activation lock.");
      try{process.kill(owner.pid,0);throw new Error("This release has an active installer.");}catch(err){if(err.code!=="ESRCH")throw err;}
      await rm(marker);await rmdir(lock);await mkdir(lock,{mode:0o700});
    } finally {await rmdir(reclaim);}
  }
  await writeFile(join(lock,"expansion-owner.json"),JSON.stringify({release:"research-expansion-20261207",pid:process.pid}),{flag:"wx",mode:0o600});
}
function assertOriginalIds(state, actual) {
  for(const role of roles)expect(actual[role].id===state.original[role].id && actual[role].image===oldIds[roleKey(role)],"A prior service was replaced unexpectedly.");
}
function checkQuietClients(){
  expect(sql("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND backend_type='client backend' AND pid<>pg_backend_pid()")==="0","Another database client is still connected.");
}
async function startup(state) {
  pins();
  const selector=sha(readFileSync(active));
  expect(selector===manifest.previous_selector_sha256 || selector===manifest.selector_sha256,"Unknown installed selector.");
  if(selector!==manifest.selector_sha256) await atomic(active,readFileSync(candidate));
  const up=(roles)=>compose(active,["up","-d","--no-deps","--no-build","--pull","never","--wait","--wait-timeout","150",...roles],"Reviewed service startup");
  up(["backend","frontend"]);
  ready(NEW_HEAD);
  expect(service("postgres").id===state.original.postgres.id,"PostgreSQL container changed.");
  up(["scheduler","source_scheduler"]);
  checkRunning(allServices(),true);ready(NEW_HEAD);
  const until=Date.now()+90000;
  while(sql("SELECT EXISTS(SELECT FROM source_worker_heartbeats WHERE worker_role='valuation-source' AND last_seen_at BETWEEN now()-interval '90 seconds' AND now()+interval '5 seconds')")!=="t"){
    expect(Date.now()<until,"The source worker did not report a current heartbeat.");
    await new Promise(resolve=>setTimeout(resolve,1500));
  }
}
async function main() {
  pins();
  expect(sql("SELECT (pg_control_system()).system_identifier::text || ':' || current_setting('server_version_num') || ':' || pg_is_in_recovery()::text")==="7676870637286260774:160015:false","Installed PostgreSQL cluster or version differs.");
  const selected=sha(readFileSync(active));
  expect([manifest.previous_selector_sha256,manifest.selector_sha256].includes(selected),"Installed selector is outside this release.");
  const recovery=await verifiedRecovery(backup,rehearsal,manifest.backend.id);
  let state=existsSync(journalPath)?await readJson(journalPath):null;
  const stage=head(), initial=allServices();
  expect(d(["ps","-q","--no-trunc","--filter","volume="+volume],"PostgreSQL volume attachment").trim()===initial.postgres.id,
    "The original database volume is not uniquely attached to its running PostgreSQL container.");
  if(state)expect(state.manifest_sha256===recovery.manifestSha && state.backend_id===manifest.backend.id &&
    state.frontend_id===manifest.frontend.id && state.original.postgres.id===initial.postgres.id,"Prior operation belongs to different inputs.");
  if(state?.phase==="complete"){
    expect(stage===NEW_HEAD && selected===manifest.selector_sha256,"Completed release no longer matches the installation.");
    checkRunning(initial,true);ready(NEW_HEAD);console.log("Reviewed expansion is installed and ready.");return;
  }
  if(!state || state.phase==="restored"){
    expect(stage===OLD_HEAD && selected===manifest.previous_selector_sha256,"Expected the qualified predecessor.");
    checkRunning(initial,false);ready(OLD_HEAD);quiet();
    expect(normalize(dbFingerprint())===normalize(recovery.raw),"Live rows or original PDFs changed after backup. Refresh its recovery and rehearsal first.");
  } else {
    expect([OLD_HEAD,NEW_HEAD].includes(stage),"Unexpected intermediate database head.");
    if(stage===OLD_HEAD) assertOriginalIds(state,initial);
    else for(const role of appRoles) {
      const row=initial[role];
      const originalStopped=row.id===state.original[role].id && row.image===oldIds[roleKey(role)] && row.state==="exited";
      const candidatePresent=state.phase==="starting" && row.image===manifest[roleKey(role)].id &&
        ["created","running","exited","restarting"].includes(row.state);
      expect(originalStopped || candidatePresent,"Unexpected application role after the migration. Original services must stay stopped.");
    }
  }
  if(mode==="--check"){console.log("Read-only preflight passed. Current database head "+stage+", maintenance phase "+(state?.phase??"not started")+".");return;}
  // Prepare the exact, network-isolated candidate DDL before stopping any service.
  const batch=stage===OLD_HEAD?migrationSQL(d(["run","--rm","--pull","never","--network","none",
    "-e","DATABASE_URL=postgresql+psycopg://unused@invalid/unused","-e","SEC_USER_AGENT=Offline migration rendering migrations@example.invalid",
    manifest.backend.id,"alembic","upgrade",OLD_HEAD+":"+NEW_HEAD,"--sql"],"Render candidate migration"),inventory,recovery.raw):null;
  await installLock();
  try {
    // A concurrently completed prior process changes this file and/or the source selector.
    const latest=existsSync(journalPath)?await readJson(journalPath):null;
    expect(format(state)===format(latest) && selected===sha(readFileSync(active)),"Concurrent activation changed the installation.");
    if(!state || state.phase==="restored"){
      // Private Compose resolution is delegated exclusively to the operator's configured Compose CLI.
      compose(candidate,["config","--quiet"],"Operator Compose configuration");
      expect(compose(active,["ps","-q","postgres"],"Operator Compose project selection").trim()===initial.postgres.id,
        "Configured Compose points to another PostgreSQL container.");
      state={phase:"quiescing",manifest_sha256:recovery.manifestSha,backend_id:manifest.backend.id,frontend_id:manifest.frontend.id,original:initial};
      await mkdir(stateDir,{recursive:true,mode:0o700});await save(state);
    }
    if(head()===OLD_HEAD){
      expect(selected===manifest.previous_selector_sha256,"Old database with an unexpected selector.");
      const current=allServices();assertOriginalIds(state,current);quiet();
      for(const role of appRoles){if(current[role].state==="running")d(["stop","--time","45",current[role].id],"Quiesce "+role);}
      const stopped=allServices();assertOriginalIds(state,stopped);
      expect(appRoles.every(r=>stopped[r].state==="exited") && stopped.postgres.state==="running","Application roles did not quiesce.");
      quiet();checkQuietClients();
      expect(batch!==null,"The original database changed during activation.");
      state.phase="migrating";await save(state);
      db(batch,state.original.postgres.id);
    }
    expect(head()===NEW_HEAD,"The checked transaction did not reach the new head.");
    if(state.phase!=="starting"){
      compareAfter(recovery.raw,dbFingerprint());
      const business=recovery.raw.filter(item=>item.kind==="table" && item.name!=="alembic_version");
      const assets=recovery.raw.filter(item=>item.kind==="asset");
      state.preservation={recorded_at:new Date().toISOString(),from:OLD_HEAD,to:NEW_HEAD,backup_inventory_sha256:recovery.rawHash,
        original_business_tables:business.length,original_rows:business.reduce((n,t)=>n+t.rows,0),original_assets:assets.length,
        original_asset_bytes:assets.reduce((n,t)=>n+t.size_bytes,0)};
      state.phase="starting";await save(state);
    }
    await startup(state);
    state.installed=allServices();state.phase="complete";state.completed_at=new Date().toISOString();await save(state);
    console.log("Upgrade verified. "+state.preservation.original_business_tables+" original business tables and "+
      state.preservation.original_asset_bytes+" original asset bytes matched before writers resumed. Five local roles are running. Receipt: "+journalPath);
  } catch(error) {
    // Re-read the committed head after any interrupted or indeterminate transaction response.
    if(state && allowOriginalRestart(state.phase,head(),sha(readFileSync(active))===manifest.previous_selector_sha256)){
      const actual=allServices();assertOriginalIds(state,actual);
      for(const role of ["backend","frontend","scheduler","source_scheduler"])if(actual[role].state==="exited")d(["start",actual[role].id],"Resume original "+role);
      checkRunning(allServices(),false);await waitReady(OLD_HEAD);state.phase="restored";await save(state);
    }
    throw error;
  } finally {
    await rm(join(lock,"expansion-owner.json"));await rmdir(lock);
  }
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
