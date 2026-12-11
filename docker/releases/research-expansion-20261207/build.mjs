import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { hash, randomUUID } from "node:crypto";
import { existsSync, linkSync, lstatSync, mkdirSync, mkdtempSync, openSync, closeSync, readFileSync, readdirSync, rmSync, writeFileSync, constants } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const dir = dirname(fileURLToPath(import.meta.url));
const root = resolve(dir, "../../..");
const sha = bytes => hash("sha256", bytes);
const integrated = JSON.parse(readFileSync(join(root, "data/reviews/integrated-contrast-release-20261207.json")));
const financial = JSON.parse(readFileSync(join(root, "data/reviews/financial-revision-release-20261207.json")));
const parents = { backend: financial.backend, frontend: integrated.frontend, postgres: integrated.postgres };
const builder = {tag:"ma-m06-ui-check:deps", id:"sha256:57d4fc8c78c7d7ce284008b4d3547deee7b44d6247bd175105ca36503a763c56"};
const previous = readFileSync(join(dir,"../financial-revision-20261207/runtime-images.candidate.yml"),"utf8");
assert.equal(sha(previous), "981eaa678fd7fc2e78dc481a96c9e74374b37745deda90f7dc1db51604c105b4");
const roles = ["frontend","backend"];
const docker = process.env.DOCKER_BIN || "docker";
const run = args => execFileSync(docker,args,{encoding:"utf8",maxBuffer:16*1024*1024}).trim();
const image = ref => run(["image","inspect","--format","{{.Id}}",ref]);
const label = (ref,key) => run(["image","inspect","--format",`{{index .Config.Labels "${key}"}}`,ref]);
const layers = tag => JSON.parse(run(["image","inspect","--format","{{json .RootFS.Layers}}",tag]));
const sandboxedRun = (ref, entry, args) => run(["run","--rm","--pull","never","--network","none","--read-only","--cap-drop","ALL","--entrypoint",entry,ref,...args]);
const receiptName = "images.json";
const manifestName = r => r+"-source.sha256";
const sourceLabel = "org.marketagent.release.inputs.sha256";
const rootFiles = {
  backend:["alembic.ini","pyproject.toml","backend/requirements.lock","backend/requirements-adapters.lock","backend/requirements-extraction.lock","data/reviews/issuer-valuation-scenarios-20261206.json"],
  frontend:["next-env.d.ts","next.config.mjs","package-lock.json","package.json","playwright.config.ts","postcss.config.mjs","proxy.ts","tsconfig.json"],
};
const locations = {
  backend:{"backend/app":[".py"],"backend/alembic":[".py",".mako"],"backend/scripts":[".py",".md"],scripts:[".py",".sh",".sql",".md"]},
  frontend:{app:[".tsx",".ts",".css",".svg"],components:[".ts",".tsx"],lib:[".ts",".tsx"],styles:[".css",".md"],public:[".woff2"],scripts:[".mjs"],e2e:[".ts"]},
};
const reviewedAssets = new Set([
  "backend/app/services/reviewed_nfci_revisions.json",
  "backend/alembic/README","backend/app/providers/peers/published_multiples.json","backend/app/providers/identity/reviewed_history.json",
  "backend/app/providers/calendars/reviewed_notices.json","backend/app/services/brief_evaluation/controlled_v1.json",
  "backend/app/services/brief_evaluation/retained_v1.json","lib/api/generated/adapters.openapi.json","lib/fixtures/server-action-exports.json","public/fonts/OFL.txt",
]);
function readRegular(file) {
  const fd = openSync(file, constants.O_RDONLY | constants.O_NOFOLLOW);
  try { return readFileSync(fd); } finally { closeSync(fd); }
}
function safeSubdir(base, name) {
  let path=base;
  for(const part of name.split("/")) {
    path=join(path,part);
    assert.ok(lstatSync(path).isDirectory(),"Unexpected link or non-directory "+name);
  }
}
function snapshot(role) {
  const files=new Map(), base=role==="backend"?root:join(root,"frontend");
  function capture(rel) {
    assert.match(rel,/^[a-zA-Z0-9_/.@()[\]-]+$/,"Unexpected source pathname: "+rel);
    files.set(rel,readRegular(join(base,rel)));
  }
  function walk(rel, allowed) {
    safeSubdir(base,rel);
    for(const item of readdirSync(join(base,rel),{withFileTypes:true})) {
      const p=rel+"/"+item.name;
      if(item.name.startsWith(".") || item.name.includes(".env") || ["__pycache__","node_modules","__snapshots__"].includes(item.name) || p==="scripts/retired") continue;
      assert.ok(!item.isSymbolicLink(),"Refusing release source link: "+p);
      if(item.isDirectory()) walk(p,allowed);
      else if(item.isFile() && (allowed.includes(extname(item.name)) || reviewedAssets.has(p))) capture(p);
    }
  }
  for(const [path,exts] of Object.entries(locations[role])) walk(path,exts);
  for(const p of rootFiles[role]) { if(p.includes("/"))safeSubdir(base,dirname(p)); capture(p); }
  const manifest=[...files.keys()].sort().map(p=>sha(files.get(p))+"  "+p+"\n").join("");
  return {files,manifest,digest:sha(manifest)};
}
function publish(output,name,bytes) {
  const target=join(output,name);
  if(existsSync(target)) {
    assert.equal(lstatSync(target).isFile(),true,"Expected a regular receipt: "+target);
    assert.ok(readFileSync(target).equals(Buffer.from(bytes)),"A different snapshot already exists at "+target);
    return;
  }
  const temp=target+"."+randomUUID();
  writeFileSync(temp,bytes,{mode:0o644,flag:"wx"});
  try { linkSync(temp,target); } finally { rmSync(temp); }
}
function checkFile(path,bytes) {
  assert.ok(readRegular(path).equals(Buffer.from(bytes)),"Frozen source differs: "+path);
}

const [operation="--check",...options]=process.argv.slice(2);
assert.ok(["--snapshot","--build","--build-backend","--build-frontend","--check"].includes(operation),"Use --snapshot, --build or --check.");
assert.ok(!options.length || (options.length===2 && options[0]==="--out"),"Optional --out DIRECTORY.");
const out=options.length?resolve(options[1]):dir;
if(operation==="--snapshot")mkdirSync(out,{recursive:true});
assert.ok(lstatSync(out).isDirectory());
const snapshots=Object.fromEntries(roles.map(r=>[r,snapshot(r)]));
for(const role of roles){
  const file=manifestName(role);
  if(operation==="--snapshot")publish(out,file,snapshots[role].manifest);
  else checkFile(join(out,file),snapshots[role].manifest);
}

const recipes=Object.fromEntries(roles.map(r=>[r,readRegular(join(dir,r+".Dockerfile"))]));
const recipeDigest=sha(Buffer.concat(roles.map(r=>recipes[r])));
const tagFor = role => `market-intelligence-review-${role}:expansion-20261207-${sha(snapshots[role].digest+recipeDigest).slice(0,12)}`;
let candidate=previous;
for(const role of roles) {
  assert.equal(candidate.split(parents[role].tag).length-1,role==="backend"?3:1);
  candidate=candidate.replaceAll(parents[role].tag,tagFor(role));
}
for(const [name,bytes] of [["runtime-images.previous.yml",previous],["runtime-images.candidate.yml",candidate]]) {
  if(operation==="--snapshot")publish(out,name,bytes); else checkFile(join(out,name),bytes);
}
if(operation==="--snapshot") {
  console.log(roles.map(r=>r+" "+snapshots[r].files.size+" files "+snapshots[r].digest+" "+tagFor(r)).join("\n"));
  process.exit(0);
}

for(const [role,parent] of Object.entries({...parents,builder})){
  assert.equal(image(parent.tag),parent.id,"Missing or changed "+role+" base");
}
for(const role of roles)assert.equal(label(parents[role].id,sourceLabel),parents[role].source_manifest_sha256);
const dependencyChecks = [
  [builder.id, "/app", snapshots.frontend, ["package.json","package-lock.json"]],
  [parents.backend.id, "/workspace", snapshots.backend, rootFiles.backend.filter(name=>name.endsWith(".lock"))],
];
for(const [ref,base,snap,names] of dependencyChecks){
  const current=sandboxedRun(ref,"sha256sum",names.map(n=>base+"/"+n)).split("\n");
  assert.deepEqual(current,names.map(n=>sha(snap.files.get(n))+"  "+base+"/"+n),"Installed dependency input differs");
}

function verifyRuntime(ref,role) {
  assert.equal(label(ref,sourceLabel),snapshots[role].digest);
  assert.equal(label(ref,"org.marketagent.runtime.parent"),parents[role].id);
  assert.equal(label(ref,"org.marketagent.release.recipe.sha256"),recipeDigest);
  if(role==="frontend") assert.equal(label(ref,"org.marketagent.builder.parent"),builder.id);
  const parentLayers=layers(parents[role].id);
  assert.deepEqual(layers(ref).slice(0,parentLayers.length),parentLayers);
  const manifest="/opt/marketagent/"+manifestName(role);
  assert.equal(sandboxedRun(ref,"sha256sum",[manifest]).split(" ")[0],snapshots[role].digest);
  if(role==="backend") {
    sandboxedRun(ref,"sh",["-ec","cd /workspace && sha256sum --quiet -c "+manifest+" && python -m pip check && env DATABASE_URL=sqlite+pysqlite:////tmp/research-package-check.sqlite SEC_USER_AGENT=ResearchPackage-qualification@example.invalid APP_ENV=test python -c 'from app.main import app; assert app.openapi()'"]);
    return;
  }
  sandboxedRun(ref,"sh",["-ec",[
    "cd /app && sha256sum --quiet -c /opt/marketagent/standalone.sha256",
    "cd /app/.next/static && sha256sum --quiet -c /opt/marketagent/static.sha256",
    "cd /app/public && sha256sum --quiet -c /opt/marketagent/public.sha256",
    "cd /app && test -s server.js && test -s .next/BUILD_ID && node --check server.js",
  ].join(" && ")]);
}

function build(role){
  const tag=tagFor(role), known=existsSync(join(out,receiptName))?JSON.parse(readRegular(join(out,receiptName))):null;
  if(run(["image","ls","--quiet","--no-trunc",tag])){
    const id=image(tag); if(known)assert.equal(known[role].id,id);
    verifyRuntime(id,role);return id;
  }
  assert.ok(operation==="--build" || operation==="--build-"+role,"Candidate image unavailable: "+tag);
  const workspace=mkdtempSync(join(tmpdir(),"research-expansion-")), tempTag="ma-expansion-build:"+randomUUID();
  try{
    const stage=join(workspace,"src");mkdirSync(stage);
    for(const [p,bytes] of snapshots[role].files){
      const dest=join(stage,p);mkdirSync(dirname(dest),{recursive:true});
      writeFileSync(dest,bytes,{mode:p.endsWith(".sh")?0o755:0o644});
    }
    writeFileSync(join(workspace,"manifest.sha256"),snapshots[role].manifest);
    writeFileSync(join(workspace,"Dockerfile"),recipes[role]);
    execFileSync(docker,["build","--pull=false","--network","none","--build-arg","SOURCE_SHA256="+snapshots[role].digest,"--build-arg","RECIPE_SHA256="+recipeDigest,"-t",tempTag,workspace],{stdio:"inherit",env:{...process.env,DOCKER_BUILDKIT:"0"}});
    const id=image(tempTag);verifyRuntime(id,role);
    if(known)assert.equal(id,known[role].id,"Rebuild produced a new image ID; it requires separate qualification.");
    assert.equal(run(["image","ls","--quiet","--no-trunc",tag]),"","Candidate tag appeared during build");
    run(["image","tag",id,tag]);return id;
  }finally{
    if(run(["image","ls","--quiet","--no-trunc",tempTag]))run(["image","rm",tempTag]);
    rmSync(workspace,{recursive:true,force:true});
  }
}
if(roles.some(role=>operation==="--build-"+role)){
  const role=operation.slice("--build-".length); console.log("Verified packaged "+role,tagFor(role),build(role)); process.exit(0);
}
const receipt={
  build_recipe_sha256:recipeDigest, packager_sha256:sha(readRegular(fileURLToPath(import.meta.url))),
  selector_sha256:sha(candidate),previous_selector_sha256:sha(previous),
  backend_manifest_file:manifestName("backend"),frontend_manifest_file:manifestName("frontend"),
  builder,postgres:{tag:parents.postgres.tag,id:parents.postgres.id,source_manifest_sha256:parents.postgres.source_manifest_sha256,
    previous_tag:parents.postgres.tag,previous_id:parents.postgres.id},
};
for(const role of roles)receipt[role]={
  id:build(role),tag:tagFor(role),source_manifest_sha256:snapshots[role].digest,
  parent_image:parents[role].id,previous_tag:parents[role].tag,previous_id:parents[role].id,
  source_count:snapshots[role].files.size,
};
const bytes=JSON.stringify(receipt,null,2)+"\n";
if(operation==="--build")publish(out,receiptName,bytes);
else checkFile(join(out,receiptName),bytes);
console.log("Verified packaged images",receipt.backend.id,receipt.frontend.id);
