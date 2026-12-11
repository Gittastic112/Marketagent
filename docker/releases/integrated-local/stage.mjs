import assert from "node:assert/strict";
import { hash, randomUUID } from "node:crypto";
import { existsSync, linkSync, lstatSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { releaseSource } from "./release-source.mjs";
import { acquirePostcheckLock } from "./postcheck-lock.mjs";

const source = dirname(fileURLToPath(import.meta.url));
const base = resolve(source,"../../..");
const args = process.argv.slice(2);
assert.ok(args.every(a=>["--check","--december-6"].includes(a)) && new Set(args).size === args.length, "Use stage.mjs [--check] [--december-6].");
const historical = args.includes("--december-6");
const stageName = historical ? "integrated-local-repaired-20261206" : "integrated-local-contrast-20261207";
const publicName = historical ? "integrated-repaired-release-20261206.json" : "integrated-postcheck-release-20261207.json";
const output = join(base,"output/milestones",stageName);
const receipt = readFileSync(join(base,"data/reviews",publicName));
const release = JSON.parse(receipt);
const sha = bytes => hash("sha256",bytes);
const generated = new Map();
const sourceCode = ["postgres-maintenance.sh","check-preservation.mjs","preservation-journal.mjs","verify-installed.mjs","test-postcheck.mjs","guard-tests/run.sh","guard-tests/harness.sh"];
if(!historical) sourceCode.push("postcheck-lock.mjs","test-postcheck-lock.mjs");
const codePins = {"activate.command":release.guard_sha256,"postgres-maintenance.sh":release.helper_sha256,
  ...release.installation.postcheck_file_sha256,...release.checks.maintenance_helper.current_guard_qualification.fixtures_sha256};

function checked(name, bytes, expected) {
  assert.equal(sha(bytes),expected,"Reviewed input differs: "+name);
  generated.set(name,bytes);
}
for (const name of sourceCode) {
  const file=name==="verify-installed.mjs" ? name+".in" : name;
  const raw=readFileSync(join(source,file),"utf8");
  checked(name,releaseSource(name,raw,publicName,historical),codePins[name]);
}

function publicFiles(root, dirs) {
  const out=[];
  const visit = dir => {
    for (const item of readdirSync(join(root,dir),{withFileTypes:true})) {
      const path=join(dir,item.name);
      if (item.name.startsWith(".") || item.name.includes(".env") || item.name==="__pycache__" || path==="scripts/retired/local") continue;
      assert.ok(!item.isSymbolicLink(),"Review the release source link at "+path);
      if (item.isDirectory()) visit(path);
      else if (item.isFile()) out.push(path);
    }
  };
  dirs.forEach(visit);
  return out;
}
function manifest(root, files, reviewedPathsSha, frozenTest) {
  const paths=[...files].sort();
  assert.equal(sha(JSON.stringify(paths)),reviewedPathsSha,"Release source file list differs. Verify the reviewed checkout before staging.");
  return paths.map(path=>{
    const file=join(root,path);
    assert.ok(lstatSync(file).isFile(),"Missing regular source file: "+path);
    let bytes=readFileSync(file);
    if (frozenTest && path===frozenTest.file && sha(bytes)!==frozenTest.image_context_sha256) {
      assert.equal(sha(bytes),frozenTest.qualified_test_sha256,"Unreviewed browser test change.");
      // Reconstruct the image's earlier test-only input in memory. The current
      // working copy and the browser qualification retain the corrected locator.
      const qualified='  // A streamed replacement can briefly contain a hidden copy outside main.\n  const panel = page.getByRole("main").locator("#financial-scenario");';
      const original='  const panel = page.locator("#financial-scenario");';
      bytes=Buffer.from(bytes.toString().replace(qualified,original));
      assert.equal(sha(bytes),frozenTest.image_context_sha256);
    }
    return sha(bytes)+"  "+path+"\n";
  }).join("");
}

const backendFiles=publicFiles(base,["backend/app","backend/alembic","backend/scripts","scripts"])
  .filter(path=>/\.(py|sh|md|json|sql|mako)$/.test(path) || path==="backend/alembic/README");
backendFiles.push("alembic.ini","pyproject.toml","backend/Dockerfile","data/reviews/issuer-valuation-scenarios-20261206.json",
  ...["requirements.lock","requirements-test.lock","requirements-adapters.lock","requirements-extraction.lock"].map(n=>"backend/"+n));
checked("backend-source.sha256",manifest(base,backendFiles,"0d56a9bfc3fb2208cff9b16b29419dff0dd8b93323f1afe93c01ef602642fadd"),release.backend.source_manifest_sha256);
const frontend=join(base,"frontend");
const frontendFiles=publicFiles(frontend,["app","components","lib","public","styles","scripts","e2e"]);
frontendFiles.push("Dockerfile",".dockerignore","next-env.d.ts","next.config.mjs","package-lock.json","package.json","playwright.config.ts","postcss.config.mjs","proxy.ts","tsconfig.json");
checked("frontend-source.sha256",manifest(frontend,frontendFiles,"6213ee54b0d55875fe9892af2bdbc019b3773148b5b86c62e928bd351d488fa8",release.installation.operator_staging.browser_test_after_image_freeze),release.frontend.source_manifest_sha256);
const pgFile="docker/postgres/Dockerfile";
assert.equal(sha(readFileSync(join(base,pgFile))),release.postgres.source_manifest_sha256);
generated.set("postgres-source.sha256",release.postgres.source_manifest_sha256+"  "+pgFile+"\n");
generated.set("postgres-binaries.sha256",release.checks.maintenance_helper.unchanged_postgres_engine_bytes.join("\n")+"\n");
const services=["backend","frontend","postgres"];
generated.set("image-ids.txt",services.flatMap(k=>[[release[k].tag,release[k].id],[release[k].rollback_tag,release[k].rollback_id]])
  .map(pair=>pair.join(" ")+"\n").join(""));
const template=readFileSync(join(source,"runtime-images.yml.in"),"utf8");
for (const [name,key,digest] of [["previous","rollback_tag",release.rollback_selector_sha256],["candidate","tag",release.selector_sha256]]) {
  let selector=template;
  for (const role of services) selector=selector.replaceAll("@"+role.toUpperCase()+"_IMAGE@",release[role][key]);
  checked("runtime-images."+name+".yml",selector,digest);
}
// Reconcile generated evidence with the exact bytes the installer will admit.
let guard=readFileSync(join(source,"activate.command.in"),"utf8");
const tokens={FRONTEND_TAG:release.frontend.tag,FRONTEND_IMAGE:release.frontend.id,FRONTEND_SOURCE_SHA:release.frontend.source_manifest_sha256,
  SELECTOR_SHA:release.selector_sha256,IMAGE_IDS_SHA:sha(generated.get("image-ids.txt"))};
for(const [name,value] of Object.entries(tokens)) guard=guard.replaceAll("@"+name+"@",value);
checked("activate.command",guard,release.guard_sha256);
const pins=[...guard.matchAll(/hash_file "\$dir\/([^"]+)"\)" == "([0-9a-f]{64})"/g)];
assert.equal(pins.length,8);
for (const match of pins) {
  assert.equal(sha(generated.get(match[1])),match[2],"Generated guard input differs: "+match[1]);
}
generated.set("verification.json",receipt);

const checkOnly=args.includes("--check");
if (!checkOnly) mkdirSync(output,{recursive:true,mode:0o700});
assert.ok(lstatSync(output).isDirectory(),"Unexpected staged directory.");
const missing=[];
let metadataUpdate=false;
const postcheckUpdates=[];
const previousPostcheck=release.installation.postcheck_repair?.previous_file_sha256 ?? {};
for (const [name,bytes] of generated) {
  const path=join(output,name);
  if (!existsSync(path)) {
    assert.ok(!checkOnly,"Missing staged file: "+name);
    missing.push(name);
    continue;
  }
  assert.ok(lstatSync(path).isFile(),"Expected a regular staged file: "+name);
  const current=readFileSync(path);
  if (current.equals(Buffer.from(bytes))) continue;
  if (!checkOnly && ["verify-installed.mjs","test-postcheck.mjs"].includes(name) && sha(current)===previousPostcheck[name]) {
    postcheckUpdates.push(name);
    continue;
  }
  assert.ok(!checkOnly && name==="verification.json","Staged public file differs: "+name);
  const prior=JSON.parse(current);
  for (const key of ["backend","frontend","postgres","selector_sha256","rollback_selector_sha256","guard_sha256","helper_sha256"]) {
    assert.deepEqual(prior[key],release[key],"The existing stage belongs to a different release.");
  }
  metadataUpdate=true;
}
if (missing.length || metadataUpdate || postcheckUpdates.length) {
  const lockPath=join(base,"output/milestones/financial-automation-20261206/activation.lock");
  assert.ok(!existsSync(join(output,"maintenance-active")) && !existsSync(lockPath),
    "A local maintenance or verification is active.");
  const publish=(name,replace=false)=>{
    const path=join(output,name);
    mkdirSync(dirname(path),{recursive:true,mode:0o700});
    assert.ok(lstatSync(dirname(path)).isDirectory());
    const temporary=path+".stage-"+randomUUID();
    const bytes=generated.get(name);
    writeFileSync(temporary,bytes,{flag:"wx",mode:name==="activate.command"?0o700:0o600});
    try {
      if(replace) renameSync(temporary,path);
      else try { linkSync(temporary,path); }
      catch(err) {
        if(err.code!=="EEXIST")throw err;
        assert.ok(lstatSync(path).isFile() && readFileSync(path).equals(Buffer.from(bytes)),"Concurrent staging differs for "+name);
      }
    } finally { if(existsSync(temporary)) rmSync(temporary); }
  };
  // On interruption, a repeat checks every existing byte and completes only
  // missing public files. Publish the operator command last to arm a fresh stage.
  for (const name of missing.filter(n=>n!=="activate.command")) publish(name);
  if (postcheckUpdates.length) {
    mkdirSync(dirname(lockPath),{recursive:true,mode:0o700});
    const lease=acquirePostcheckLock(lockPath);
    try {
      for (const name of postcheckUpdates) {
        const path=join(output,name);
        assert.ok(lstatSync(path).isFile() && sha(readFileSync(path))===previousPostcheck[name],
          "Staged postcheck file changed during repair: "+name);
        publish(name,true);
      }
      if (metadataUpdate) publish("verification.json",true);
    } finally { lease.release(); }
  } else if (metadataUpdate) publish("verification.json",true);
  if (missing.includes("activate.command")) publish("activate.command");
}
console.log("Verified "+generated.size+" public release files in "+relative(base,output)+".");
