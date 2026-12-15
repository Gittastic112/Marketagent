import {test} from "node:test";
import assert from "node:assert/strict";
import {diagnostic,release,recoveryGroups,parseRecovery,type ReleaseResult} from "../lib/api/release.ts";
test("release export omits saved IDs, private job details and unknown release values",()=>{
  const report={payload:{workers:[{role:"daily-brief",release:"private",status:"current"}],
    jobs:[{state:"failed",private:"private"}],saved:{model:787878},release}} as unknown as ReleaseResult;
  const data=diagnostic(report);
  assert.equal(data.incomplete_jobs,1);
  assert.doesNotMatch(JSON.stringify(data),/private|787878/);
});

test("diagnostics separate scheduled retries from old completions and omit historical IDs",()=>{
  const report={payload:{workers:[],jobs:["cancelled","stale","completed","waiting_retry","partial"].map(state=>({state})),
    recovery:{pending:89,rows:[{id:321987,notes:"private"}]}}} as unknown as ReleaseResult;
  const data=diagnostic(report);
  assert.equal(data.waiting_retries,1);
  assert.equal(data.incomplete_jobs,2);
  assert.equal(data.pending_revisions,89);
  assert.doesNotMatch(JSON.stringify(data),/private|321987/);
});

test("recovery imports cannot promote incomplete or mismatched records or copy arbitrary keys",()=>{
  const groups=Object.fromEntries(recoveryGroups.map(name=>[name,{rows:1,match:true}]));
  const candidate={groups,state:"candidate",unexpected:[],seconds:6,through:"2026-12-14T12:00:00Z"};
  assert.equal(parseRecovery(candidate).state,"candidate");
  assert.equal(parseRecovery({...candidate,unexpected:["private"]}).state,"blocked");
  assert.equal(parseRecovery({...candidate,state:"verified"}).state,"blocked");
  assert.throws(()=>parseRecovery({...candidate,groups:{...groups,private:{rows:2,match:true}}}));
  assert.throws(()=>parseRecovery({...candidate,groups:{...groups,companies:{rows:-1,match:true}}}));
  assert.equal(parseRecovery({...candidate,groups:{...groups,companies:{rows:2,match:false}}}).state,"blocked");
  assert.equal(parseRecovery({groups:{},state:"interrupted",steps:["preflight","writers_stopped"]}).state,"interrupted");
  assert.throws(()=>parseRecovery({groups:{},state:"verified",steps:["verified"]}));
});
