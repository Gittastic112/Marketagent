import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { replaceImages } from './activate.mjs';

const source = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const sha = value => createHash('sha256').update(value).digest('hex');
const read = file => readFileSync(file, 'utf8');
const release = 'docker/releases/nfci-review-20261210';
const receiptPath = 'data/reviews/nfci-review-release-20261210.json';
const project = 'market-intelligence-review-20261112-financial-history';
const network = 'market-intelligence-md-filescopy_default';
const volume = 'market-intelligence-md-filescopy_marketintel_postgres_data';
const head = 'ad04jobcount';

// Only the installer and its selected public files are copied. All external commands are simulated.
test('guarded switching, private configuration drift, automatic rollback and journal recovery', async t => {
  const root = realpathSync(mkdtempSync(path.join(tmpdir(), 'nfci-release-test-')));
  t.after(() => rmSync(root, {recursive:true, force:true}));
  for (const file of [release+'/activate.mjs', receiptPath, 'docker-compose.yml']) {
    mkdirSync(path.dirname(path.join(root,file)),{recursive:true});
    copyFileSync(path.join(source,file),path.join(root,file));
  }
  const {activate} = await import(pathToFileURL(path.join(root,release,'activate.mjs')));
  const receipt = JSON.parse(read(path.join(root,receiptPath)));
  const roles = Object.keys(receipt.previous);
  const appRoles = [...roles,'postgres'];
  const selectorsDir = path.join(root,'output/milestones/product-development-20261107');
  mkdirSync(selectorsDir,{recursive:true});
  const selector = path.join(selectorsDir,'runtime-images.yml');
  const journal = path.join(selectorsDir,'nfci-review-20261210.pending');
  const original = read(path.join(source,'docker/releases/research-expansion-20261207/runtime-images.candidate.yml'));
  const initialPins = {...receipt.previous, backend:receipt.previous.scheduler,
    frontend:{tag:'market-intelligence-review-frontend:expansion-20261207-45fa28af7a76'}};
  const previous = replaceImages(original,initialPins,receipt.previous);
  const candidate = replaceImages(previous,receipt.previous,receipt.candidate);
  assert.equal(sha(previous),receipt.previous_selector_sha256);
  assert.equal(sha(candidate),receipt.candidate_selector_sha256);
  writeFileSync(selector,previous);
  const state = Object.fromEntries(appRoles.map(role => [role,{status:'running', index:0, id:sha(role)}]));
  const desired = () => read(selector) === candidate ? 1 : 0;
  const hash = (role,index) => sha(role+':'+(role === 'postgres' ? 0 : index));
  let drift, rejectStarts = 0, stopCount = 0, idle = true;
  function execute(bin,args,action,input) {
    if (bin.endsWith('/shlock')) return '';
    if (bin.endsWith('/curl')) return JSON.stringify(args.at(-1).includes(':3000') ?
      {configured:true,mode:'local_single_user'} : {data:{status:'ready',database_status:'ready',
        schema_status:'ready',expected_migration_head:head,current_migration_heads:[head]}});
    assert.equal(bin,'simulated-docker');
    const last = args.at(-1);
    if (args[0] === 'image') return Object.values(receipt.previous).concat(Object.values(receipt.candidate))
      .find(image => image.tag === last).id;
    if (args[0] === 'exec') return last.includes('pg_control_system') ? '7676870637286260774:'+head : idle ? 't' : 'f';
    if (args[0] === 'ps') {
      if (last.startsWith('volume=')) return state.postgres.id;
      return args[3].slice('name=^/'.length,-1);
    }
    if (args[0] === 'container') {
      const role = last.slice('market_intel_'.length);
      const {id,index,status} = state[role];
      const image = role === 'postgres' ? receipt.postgres : [receipt.previous,receipt.candidate][index][role];
      const port = {postgres:5432,backend:8000,frontend:3000}[role];
      const ports = port ? {[port+'/tcp']:[{HostIp:'127.0.0.1',HostPort:String(port)}]} : {};
      const mounts = role === 'postgres' ? [{Type:'volume',Name:volume,Destination:'/var/lib/postgresql/data',RW:true}] :
        role === 'backend' ? [{Type:'bind',Source:path.join(root,'data'),Destination:'/workspace/data',RW:false}] : [];
      return [id,image.id,image.tag,status,port ? 'healthy' : 'none','unless-stopped',project,role,
        path.join(root,'docker-compose.yml')+','+selector,drift === role ? sha('drift') : hash(role,index),
        JSON.stringify(ports),JSON.stringify(mounts),network,status === 'running' ? network : ''].join('\n');
    }
    if (args[0] === 'top') return 'PID COMMAND\n1 python -m app.workers.'+
      (args[1] === state.scheduler.id ? 'daily_brief_scheduler' : 'valuation_source_scheduler');
    if (args[0] === 'stop') {
      for (const id of args.slice(3)) {
        const role = roles.find(role => state[role].id === id);
        assert.ok(role,'The database must never be stopped');
        state[role].status = 'exited';
        stopCount++;
      }
      return '';
    }
    assert.equal(args[0],'compose',action);
    if (args.includes('--hash')) return last+' '+hash(last, input === candidate ? 1 : 0);
    assert.ok(args.includes('up') && args.includes('--no-deps') && args.includes('--no-build') && args.includes('never'));
    const group = args.slice(args.indexOf('150')+1);
    if (group.includes('scheduler') && rejectStarts > 0) { rejectStarts--; throw Error('Simulated worker start failure.'); }
    for (const role of group) {
      assert.ok(roles.includes(role));
      Object.assign(state[role],{status:'running',index:desired()});
    }
    return '';
  }
  const run = mode => activate(mode,'simulated-docker',execute);
  const allAt = index => roles.every(role => state[role].status === 'running' && state[role].index === index);
  run('--check');
  const changedReceipt = structuredClone(receipt);
  changedReceipt.candidate.frontend.id = 'sha256:'+sha('different image');
  writeFileSync(path.join(root,receiptPath),JSON.stringify(changedReceipt));
  assert.throws(() => run('--check'),/differ from the qualified release/);
  writeFileSync(path.join(root,receiptPath),JSON.stringify(receipt));
  idle = false;
  assert.throws(() => run('--apply'),/active, queued or due/);
  idle = true;
  drift = 'source_scheduler';
  assert.throws(() => run('--apply'),/configuration changed/);
  assert.equal(stopCount,0);
  assert.equal(existsSync(journal),false);
  drift = undefined;
  run('--apply');
  assert.ok(allAt(1));
  run('--rollback');
  assert.ok(allAt(0));
  rejectStarts = 1;
  assert.throws(() => run('--apply'),/Verified rollback/);
  assert.ok(allAt(0));
  assert.equal(existsSync(journal),false);
  rejectStarts = 2;
  assert.throws(() => run('--apply'),/Activation and recovery did not finish/);
  assert.equal(existsSync(journal),true);
  run('--check');
  run('--apply');
  assert.ok(allAt(1));
  assert.equal(existsSync(journal),false);
  run('--rollback');
  assert.ok(allAt(0));
  assert.equal(read(selector),previous);
});
