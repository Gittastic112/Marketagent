import assert from "node:assert/strict";
import test from "node:test";
import {ADDED, NEW_HEAD, OLD_HEAD, allowOriginalRestart, compareAfter, sha} from "./preservation.mjs";

const table=(name,rows,hash)=>({kind:"table",name,rows,sha256:hash});
const old=[{kind:"database",postgres_major:16,revisions:[OLD_HEAD]},table("alembic_version",1,"1"),
  table("documents",7,"2"),{kind:"asset_store",name:"document_assets",count:1,content_bytes:9,present:true},
  {kind:"asset",id:"7",store:"document_assets",size_bytes:9,sha256:sha("Mock Data")}];
const upgraded=[...old.slice(2),{kind:"database",postgres_major:16,revisions:[NEW_HEAD]},table("alembic_version",1,"3"),
  ...ADDED.map(name=>table(name,0,sha("")))];

test("compare every original row and binary fingerprint, check the exact new empty tables",()=>{
  compareAfter(old,upgraded);
  for(const changed of [
    upgraded.filter(r=>r.name!=="source_worker_heartbeats"),
    [...upgraded,table("extra_broken_table",0,sha(""))],
    upgraded.map(r=>r.name==="source_jobs"?{...r,rows:1}:r),
    upgraded.map(r=>r.kind==="asset"?{...r,sha256:sha("Different")}:r),
    upgraded.map(r=>r.name==="documents"?{...r,sha256:"changed"}:r),
    upgraded.map(r=>r.kind==="database"?{...r,revisions:[OLD_HEAD]}:r),
  ])assert.throws(()=>compareAfter(old,changed));
});
test("only the unchanged predecessor and original selector admit restarting old writers",()=>{
  for(const phase of ["quiescing","migrating"]){
    assert.ok(allowOriginalRestart(phase,OLD_HEAD,true));
    for(const head of [NEW_HEAD,"",undefined,"unexpected"])assert.equal(allowOriginalRestart(phase,head,true),false);
    assert.equal(allowOriginalRestart(phase,OLD_HEAD,false),false);
  }
  for(const phase of ["starting","complete","restored"])assert.equal(allowOriginalRestart(phase,OLD_HEAD,true),false);
});
