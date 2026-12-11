#!/bin/bash
# Default to a read-only qualification check. Apply and rollback use the operator's private Compose configuration.
set -eu
umask 077
[[ $# -le 1 ]] || { echo 'Use --check, --apply or --rollback.' >&2; exit 1; }
root=$(cd "$(dirname "$0")/../../.." && pwd -P)
node_bin=$(command -v node || true)
docker_bin=$(command -v docker || true)
curl_bin=$(command -v curl || true)
exec "${node_bin:-/Applications/ChatGPT.app/Contents/Resources/node}" - "$root" "${1:---check}" \
  "${docker_bin:-/Applications/Docker.app/Contents/Resources/bin/docker}" "${curl_bin:-/usr/bin/curl}" <<'JS'
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {spawnSync} = require('node:child_process');
const [base, mode, docker, curl] = process.argv.slice(2);
const project = 'market-intelligence-review-20261112-financial-history';
const definition = path.join(base, 'docker-compose.yml');
const active = path.join(base, 'output/milestones/product-development-20261107/runtime-images.yml');
const release = path.join(base, 'docker/releases/research-expansion-20261207');
const journal = path.join(path.dirname(active), 'passage-search-20261210.pending');
const roles = ['backend', 'frontend'];
const baseline = {
  backend: {tag: 'market-intelligence-review-backend:expansion-20261207-4254c187e4fa',
    id: 'sha256:72ff34056b75647a284a60036188605ef5e0716644636f3d67b618b1d2d9001a'},
  frontend: {tag: 'market-intelligence-review-frontend:expansion-20261207-45fa28af7a76',
    id: 'sha256:224778cf45443debd30773aad9c35dc2e19f7640b212f9b21dc632cf79bf6eb4'}
};
const read = file => fs.readFileSync(file, 'utf8');
const sha = value => crypto.createHash('sha256').update(value).digest('hex');
function expect(condition, message) { if (!condition) throw Error(message); }
function run(file, args, description, input) {
  const result = spawnSync(file, args, {input, encoding: 'utf8', timeout: 150000});
  expect(result.status === 0, description);
  return result.stdout.trim();
}
function compose(overlay, args, input) {
  return run(docker, ['compose','--project-directory',base,'-p',project,'-f',definition,'-f',overlay,
    '--profile','automation',...args], 'Compose could not validate the private settings or start the selected services.', input);
}
function inspect(role, format) {
  return run(docker, ['container','inspect','-f',format,'market_intel_'+role], 'Cannot inspect installed '+role+'.');
}
function owned(role) {
  const actual = inspect(role, '{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}|{{index .Config.Labels "com.docker.compose.project.config_files"}}');
  expect(actual === [project,role,definition+','+active].join('|'), 'Unexpected Compose ownership for '+role+'.');
}
function preserved() {
  return ['postgres','scheduler','source_scheduler'].map(role => {
    owned(role);
    const state = inspect(role,'{{.Id}}|{{.State.Status}}');
    if (role === 'postgres') expect(state.endsWith('|running'), 'PostgreSQL is unavailable.');
    return state;
  }).join('\n');
}
function endpoints() {
  for (const url of ['http://127.0.0.1:3000/api/auth/readiness','http://127.0.0.1:8000/api/readiness'])
    run(curl,['-qfsS','--max-time','10','-o','/dev/null',url],'Application readiness failed.');
}
function atomic(file, content, perm) {
  const tmp = path.join(path.dirname(file), '.'+path.basename(file)+'.'+crypto.randomUUID());
  try { fs.writeFileSync(tmp,content,{flag:'wx',mode:perm}); fs.chmodSync(tmp,perm); fs.renameSync(tmp,file); }
  finally { fs.rmSync(tmp,{force:true}); }
}
try {
  expect(['--check','--apply','--rollback'].includes(mode),'Use --check, --apply or --rollback.');
  expect(sha(read(definition)) === 'f7665625fa4a82011d1858ef472742c35d5091f815ba25016b4375c714edf4e7','The qualified base Compose definition changed.');
  const previous = read(path.join(release,'runtime-images.candidate.yml'));
  expect(sha(previous) === '56c45ff8df72dcd8635a08b6fa4734349e9cb17f6d2d8e93bc727aace620e7e1','The December 7 selector changed.');
  const candidate = {};
  let following = previous;
  for (const role of roles) {
    const file = role === 'backend' ? 'portfolio-date-basis-backend-20261210' : 'passage-search-frontend-20261210';
    const receipt = JSON.parse(read(path.join(base,'data/reviews',file+'.json')));
    const v = receipt.verification;
    const verified = role === 'backend'
      ? ['snapshot_price_date_basis','financial_checker','portfolio_checker','retrieval_evaluator','migration_tree_unchanged'].every(key => v[key] === true)
      : v.typecheck === 'passed' && v.frontend_tests.passed > 0 && v.frontend_tests.failed === 0 &&
        ['duplicate_query_blocked','duplicate_company_filter_blocked','portfolio_overview_date_basis_verified',
         'period_end_snapshot_date_basis_verified','period_end_replay_date_basis_verified'].every(key => v.browser[key] === true);
    expect(receipt.status === 'qualified_local_candidate' && verified, 'Incomplete qualification for '+role+'.');
    const old = baseline[role], next = candidate[role] = receipt[role];
    expect(receipt.baseline.id === old.id && receipt.baseline.tag === old.tag &&
      /^sha256:[0-9a-f]{64}$/.test(next.id) && next.id !== old.id &&
      new RegExp('^market-intelligence-review-'+role+':[A-Za-z0-9._-]+$').test(next.tag) && next.tag !== old.tag,
      'Release image pins do not match the '+role+' predecessor.');
    for (const pin of [old,next]) expect(run(docker,['image','inspect','-f','{{.Id}}',pin.tag],'A pinned image is unavailable.') === pin.id,
      'A '+role+' tag points to another image.');
    const oldLine = '  '+role+':\n    image: "'+old.tag+'"';
    expect(following.split(oldLine).length === 2, 'Unexpected image selector for '+role+'.');
    following = following.replace(oldLine, '  '+role+':\n    image: "'+next.tag+'"');
  }
  const selectors = [previous,following], images = [baseline,candidate];
  const selected = () => { const index = selectors.indexOf(read(active)); expect(index >= 0,'The installed selector has unrelated changes.'); return index; };
  const ports = {frontend:'127.0.0.1:3000 ',backend:'127.0.0.1:8000 '};
  const mounts = {frontend:'',backend:'bind:'+path.join(base,'data')+':/workspace/data:false'};
  function current(role, allowMissing) {
    const names = run(docker,['ps','-a','--filter','name=^/market_intel_'+role+'$','--format','{{.Names}}'],'Cannot list installed containers.');
    if (!names && allowMissing) return -1;
    expect(names === 'market_intel_'+role, 'Missing or unexpected '+role+' container.');
    owned(role);
    expect(inspect(role,'{{range .HostConfig.PortBindings}}{{range .}}{{.HostIp}}:{{.HostPort}} {{end}}{{end}}|{{range .Mounts}}{{.Type}}:{{.Source}}:{{.Destination}}:{{.RW}}{{end}}') === ports[role]+'|'+mounts[role], 'Unexpected mounts or port for '+role+'.');
    const id = inspect(role,'{{.Image}}');
    const index = images.findIndex(pair => pair[role].id === id);
    expect(index >= 0, 'Unrecognized running image for '+role+'.');
    return index;
  }
  const companions = preserved();
  function verifyInstallation() {
    const index = selected(), pending = fs.existsSync(journal);
    for (const role of roles) {
      const actual = current(role,pending);
      expect(pending || actual === index, 'The selector and installed '+role+' differ.');
    }
    if (!pending) endpoints();
  }
  verifyInstallation();
  if (mode === '--check') {
    console.log('Verified both qualified image pairs, selector, installed service ownership, ports and mounts. '+
      (fs.existsSync(journal) ? 'A switch is pending. Use --apply to resume or --rollback to recover.' : 'Both application endpoints are ready.')+
      ' Private Compose configuration is checked only when switching.');
  } else {
    // Only fingerprints leave Compose. Never print or persist resolved environment values.
    const hashes = selectors.map(selector => Object.fromEntries(roles.map(role => {
      const value = compose('-', ['config','--hash',role],selector);
      const match = value.match(new RegExp('^'+role+'\\s+([0-9a-f]{64})$'));
      expect(match,'Unable to verify the private '+role+' Compose configuration.');
      return [role,match[1]];
    })));
    const pins = JSON.stringify(hashes);
    function privatePreflight() {
      const pending = fs.existsSync(journal);
      if (pending) expect(read(journal) === pins,'Private settings or selected images changed during the interrupted switch.');
      for (const role of roles) {
        const i = current(role,pending);
        if (i >= 0) expect(inspect(role,'{{index .Config.Labels "com.docker.compose.config-hash"}}') === hashes[i][role],
          'The private '+role+' configuration differs from the installed service.');
      }
    }
    privatePreflight();
    const lock = journal+'.lock';
    run('/usr/bin/shlock',['-p',String(process.pid),'-f',lock],'Could not acquire the release switch lock.');
    process.on('exit',() => fs.rmSync(lock,{force:true}));
    verifyInstallation(); privatePreflight();
    function switchTo(index) {
      selected();
      expect(companions === preserved(),'PostgreSQL or a worker changed during the switch.');
      atomic(active,selectors[index],fs.statSync(active).mode & 0o777);
      compose(active,['up','-d','--no-deps','--no-build','--pull','never','--wait','--wait-timeout','100',...roles]);
      for (const role of roles) expect(current(role,false) === index &&
        inspect(role,'{{index .Config.Labels "com.docker.compose.config-hash"}}') === hashes[index][role],
        'Startup configuration did not verify for '+role+'.');
      expect(companions === preserved(),'PostgreSQL or a worker changed during the switch.');
      endpoints();
    }
    const destination = mode === '--apply' ? 1 : 0;
    if (!fs.existsSync(journal) && selected() === destination) console.log('The selected application images are already running and ready.');
    else {
      if (!fs.existsSync(journal)) atomic(journal,pins,0o600);
      try { switchTo(destination); }
      catch (error) {
        if (mode === '--apply') {
          try { switchTo(0); }
          catch { throw Error('Switch and recovery could not finish. Inspect the local services and rerun --rollback.'); }
          fs.unlinkSync(journal);
          throw Error('Update failed. Restored and verified the December 7 application images. '+error.message);
        }
        throw Error('Rollback could not finish. Inspect the local services and rerun --rollback. '+error.message);
      }
      fs.unlinkSync(journal);
      console.log('Verified the selected application images and preserved PostgreSQL and both worker containers.');
    }
  }
} catch (error) { console.error(error.message); process.exitCode = 1; }
JS
