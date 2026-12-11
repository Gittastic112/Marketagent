import { spawnSync } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { existsSync, lstatSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const filename = fileURLToPath(import.meta.url);
const root = path.resolve(path.dirname(filename), '../../..');
const roles = ['backend', 'frontend', 'scheduler', 'source_scheduler'];
const workers = {scheduler: 'daily_brief_scheduler', source_scheduler: 'valuation_source_scheduler'};
const project = 'market-intelligence-review-20261112-financial-history';
const definition = path.join(root, 'docker-compose.yml');
const stateDir = path.join(root, 'output/milestones/product-development-20261107');
const selector = path.join(stateDir, 'runtime-images.yml');
const journal = path.join(stateDir, 'nfci-review-20261210.pending');
const predecessorJournal = path.join(stateDir, 'passage-search-20261210.pending');
const previousDigest = '91fd57fbc31691ddf89b2d06298b2d34d8b5f591c1d8b744c6157abedd75b0a9';
const qualifiedPins = '48f41280762e10f7bffb7b3de27fd507a38c558d1d151c4cc710c0d6dd1f37e6';
const databaseImage = 'sha256:028d536400ffde7e02b5468d670b8e7a861fccdbda7e68293e008e007476a4e4';
const volume = 'market-intelligence-md-filescopy_marketintel_postgres_data';
const network = 'market-intelligence-md-filescopy_default';
const head = 'ad04jobcount';
const sha = input => createHash('sha256').update(input).digest('hex');
const read = file => readFileSync(file, 'utf8');

function expect(condition, message) { if (!condition) throw Error(message); }
function run(bin, args, action, input) {
  const result = spawnSync(bin, args, {input, encoding:'utf8', timeout:240000});
  expect(result.status === 0, action + ' failed.');
  return result.stdout.trim();
}
function atomic(file, text, mode) {
  const temp = file + '.' + randomUUID() + '.tmp';
  try { writeFileSync(temp,text,{flag:'wx',mode}); renameSync(temp,file); }
  finally { rmSync(temp,{force:true}); }
}

// Change only the image field in each named service. Other settings and bytes are fingerprinted.
export function replaceImages(input, from, to) {
  const seen = new Set();
  let section;
  const updated = input.split('\n').map(line => {
    const key = /^  ([\w-]+):$/.exec(line);
    if (key) section = key[1];
    if (!roles.includes(section) || !/^    image:/.test(line)) return line;
    expect(!seen.has(section) && line === '    image: "' + from[section].tag + '"', 'Unexpected image line for ' + section + '.');
    seen.add(section);
    return '    image: "' + to[section].tag + '"';
  });
  expect(seen.size === roles.length, 'An application role has no image line.');
  return updated.join('\n');
}
function selection(receipt) {
  expect(receipt.qualified === true && receipt.previous_selector_sha256 === previousDigest &&
    /^[0-9a-f]{64}$/.test(receipt.candidate_selector_sha256), 'Incomplete qualification or unexpected predecessor.');
  for (const role of roles) {
    const repository = role === 'frontend' ? 'frontend' : 'backend';
    for (const pin of [receipt.previous[role], receipt.candidate[role]]) {
      expect(pin && /^sha256:[0-9a-f]{64}$/.test(pin.id) &&
        new RegExp('^market-intelligence-review-' + repository + ':[\\w.-]+$').test(pin.tag), 'Invalid image pins for ' + role + '.');
    }
    expect(receipt.previous[role].tag !== receipt.candidate[role].tag &&
      receipt.previous[role].id !== receipt.candidate[role].id, 'Candidate is the predecessor for ' + role + '.');
  }
  for (const role of Object.keys(workers)) expect(receipt.candidate[role].id === receipt.candidate.backend.id,
    'Both workers require the qualified backend image.');
  const pins = ['previous','candidate'].flatMap(set => roles.map(role =>
    [set,role,receipt[set][role].tag,receipt[set][role].id]));
  expect(sha(JSON.stringify(pins)) === qualifiedPins, 'Images differ from the qualified release.');
  expect(lstatSync(selector).isFile(), 'Unexpected active selector file type.');
  const active = read(selector), digest = sha(active);
  expect([previousDigest, receipt.candidate_selector_sha256].includes(digest), 'Unknown active selector.');
  const previous = digest === previousDigest ? active : replaceImages(active,receipt.candidate,receipt.previous);
  const next = replaceImages(previous,receipt.previous,receipt.candidate);
  expect(sha(previous) === previousDigest && sha(next) === receipt.candidate_selector_sha256, 'Selector fingerprint mismatch.');
  return [previous,next];
}

export function activate(mode, docker, execute = run) {
  expect(['--check','--apply','--rollback'].includes(mode), 'Use --check, --apply or --rollback.');
  expect(sha(read(definition)) === 'f7665625fa4a82011d1858ef472742c35d5091f815ba25016b4375c714edf4e7', 'Base Compose definition changed.');
  expect(!existsSync(predecessorJournal), 'The previous release has an interrupted switch.');
  const receipt = JSON.parse(read(path.join(root,'data/reviews/nfci-review-release-20261210.json')));
  const selectors = selection(receipt), images = [receipt.previous, receipt.candidate];
  const d = (args, name) => execute(docker,args,name);
  const sql = query => d(['exec','-e','PGOPTIONS=-c default_transaction_read_only=on -c statement_timeout=10000',
    'market_intel_postgres','psql','-X','-w','-qAt','-v','ON_ERROR_STOP=1','-U','marketintel','-d','marketintel','-c',query], 'Read-only database preflight');
  const activeIndex = () => {
    const index = selectors.indexOf(read(selector));
    expect(index !== -1,'Active selector changed during validation.');
    return index;
  };
  function compose(override,args,input) {
    return execute(docker,['compose','--project-directory',root,'-p',project,'-f',definition,'-f',override,
      '--profile','automation',...args], 'Private Compose configuration or service operation', input);
  }
  const states = new Map();
  function inspect(role, optional) {
    const name = 'market_intel_' + role;
    const names = d(['ps','-a','--filter','name=^/'+name+'$','--format','{{.Names}}'], 'List ' + role);
    if (!names && optional) return null;
    expect(names === name, 'Expected installed ' + role + '.');
    const labels = ['project','service','project.config_files','config-hash'].map(key =>
      '{{index .Config.Labels "com.docker.compose.' + key + '"}}');
    const fields = ['{{.Id}}','{{.Image}}','{{.Config.Image}}','{{.State.Status}}',
      '{{if (index .State "Health")}}{{.State.Health.Status}}{{else}}none{{end}}','{{.HostConfig.RestartPolicy.Name}}',
      ...labels,'{{json .HostConfig.PortBindings}}','{{json .Mounts}}','{{.HostConfig.NetworkMode}}','{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}'];
    const [id,image,tag,status,health,restart,owner,service,files,hash,ports,mounts,networkMode,net] =
      d(['container','inspect','-f',fields.join('\n'),name], 'Inspect ' + role).split('\n');
    expect(owner === project && service === role && files === definition+','+selector &&
      restart === 'unless-stopped' && /^[0-9a-f]{64}$/.test(hash) && networkMode === network &&
      (net === network || (optional && ['created','exited'].includes(status) && !net)), 'Unexpected ownership, network or restart settings for ' + role + '.');
    const port = {frontend:'3000', backend:'8000', postgres:'5432'}[role];
    const expectedPorts = port ? {[port+'/tcp']:[{HostIp:'127.0.0.1', HostPort:port}]} : {};
    expect(JSON.stringify(JSON.parse(ports) || {}) === JSON.stringify(expectedPorts), 'Unexpected port bindings for ' + role + '.');
    const mounted = JSON.parse(mounts), [mount] = mounted;
    if (role === 'postgres') expect(mounted.length === 1 && mount.Type === 'volume' && mount.Name === volume &&
      mount.Destination === '/var/lib/postgresql/data' && mount.RW && image === databaseImage && status === 'running' &&
      health === 'healthy', 'Unexpected database, volume or health.');
    else if (role === 'backend') expect(mounted.length === 1 && mount.Type === 'bind' && mount.Source === path.join(root,'data') &&
      mount.Destination === '/workspace/data' && !mount.RW, 'Unexpected backend data mount.');
    else expect(!mounted.length, 'Unexpected mount for ' + role + '.');
    const index = role === 'postgres' ? null : images.findIndex(set => set[role].id === image && set[role].tag === tag);
    expect(index !== -1, 'Unrecognized image on ' + role + '.');
    return {id,index,status,health,hash};
  }
  function identity() {
    const pg = inspect('postgres');
    expect(d(['ps','-q','--no-trunc','--filter','volume='+volume], 'Verify database attachment') === pg.id,
      'Database volume has an unexpected attachment.');
    expect(sql("SELECT (pg_control_system()).system_identifier::text || ':' || version_num FROM alembic_version") ===
      '7676870637286260774:'+head,'Unexpected database cluster or schema.');
    return pg.id;
  }
  function quiet() {
    const valid = sql([
      "WITH clock AS (SELECT now() AT TIME ZONE 'America/New_York' AS t), due AS (SELECT t,t::date+n AS day FROM clock CROSS JOIN generate_series(0,1) n)",
      "SELECT NOT EXISTS(SELECT FROM processing_runs WHERE status IN ('queued','running'))",
      "AND NOT EXISTS(SELECT FROM source_jobs WHERE status IN ('running','queued','retrying') AND (status='running' OR next_attempt_at<=now()+interval '15 minutes'))",
      "AND NOT EXISTS(SELECT FROM daily_brief_schedules WHERE enabled AND (lease_expires_at>now() OR next_run_at<=now()+interval '15 minutes'))",
      "AND NOT EXISTS(SELECT FROM transcript_poll_schedules WHERE enabled AND next_run_at<=now()+interval '15 minutes')",
      "AND NOT EXISTS(SELECT FROM due WHERE extract(isodow from day) BETWEEN 1 AND 5 AND day+time '07:00'<=t+interval '15 minutes'",
      "AND NOT EXISTS(SELECT FROM processing_runs WHERE run_type='valuation_source_refresh' AND metadata_json->>'user_id'='local-user' AND metadata_json->>'scheduled_for'=day::text))"
    ].join(' '));
    expect(valid === 't', 'Source or briefing work is active, queued or due within 15 minutes.');
  }
  function ready() {
    const get = url => JSON.parse(execute('/usr/bin/curl',['-qfsS','--max-time','10',url],'Application readiness'));
    const api = get('http://127.0.0.1:8000/api/readiness').data, web = get('http://127.0.0.1:3000/api/auth/readiness');
    expect(api.status === 'ready' && api.database_status === 'ready' && api.schema_status === 'ready' &&
      api.expected_migration_head === head && JSON.stringify(api.current_migration_heads) === JSON.stringify([head]) &&
      web.configured && web.mode === 'local_single_user', 'Local readiness or authentication differs.');
  }
  function installation(complete, hashes) {
    const index = activeIndex();
    for (const role of roles) {
      const row = inspect(role,!complete);
      states.set(role,row);
      if (!row) continue;
      if (hashes) expect(row.hash === hashes[row.index][role], 'Private configuration changed for ' + role + '.');
      if (!complete) continue;
      expect(row.index === index && row.status === 'running', 'Selector or running state differs for ' + role + '.');
      if (workers[role]) {
        const command = 'python -m app.workers.'+workers[role];
        expect(d(['top',row.id,'-eo','pid,args'],'Check '+role+' process').split('\n')
          .some(line => line.replace(/^\s*\d+\s+/, '').trim() === command),
          'Missing expected worker process for '+role+'.');
      } else expect(row.health === 'healthy', 'Unhealthy '+role+'.');
    }
    if (complete) ready();
  }
  for (const set of images) for (const role of roles)
    expect(d(['image','inspect','-f','{{.Id}}',set[role].tag],'Verify pinned image') === set[role].id, 'Pinned image tag changed for '+role+'.');
  const databaseId = identity();
  const pending = () => existsSync(journal);
  installation(!pending());
  if (mode === '--check') {
    if (pending()) {
      const state = JSON.parse(read(journal));
      expect(state.databaseId === databaseId && JSON.stringify(state.imageSets) === JSON.stringify(images),
        'Pending switch belongs to another database or release.');
    } else quiet();
    console.log(pending() ? 'A known release switch is pending. Use --apply to resume or --rollback to restore the predecessor.' :
      'Verified four application roles, source and briefing workers, image pins, loopback ports, database identity, readiness and the idle window. Private Compose settings are checked when switching.');
    return;
  }
  // Serialize this installer with the previous release, which accepts our predecessor selector for rollback.
  const lock = predecessorJournal+'.lock';
  execute('/usr/bin/shlock',['-p',String(process.pid),'-f',lock],'Acquire release switch lock');
  process.on('exit',()=>rmSync(lock,{force:true}));
  expect(!existsSync(predecessorJournal), 'Previous release switch is pending.');
  const hashes = selectors.map(bytes => Object.fromEntries([...roles,'postgres'].map(role => {
    const output = compose('-',['config','--hash',role],bytes);
    const match = output.match(new RegExp('^'+role+'\\s+([0-9a-f]{64})$'));
    expect(match,'Invalid Compose fingerprint for '+role+'.');
    return [role,match[1]];
  })));
  const pins = JSON.stringify({databaseId,imageSets:images,hashes});
  function recheck() {
    expect(identity() === databaseId && hashes[0].postgres === hashes[1].postgres &&
      inspect('postgres').hash === hashes[0].postgres, 'PostgreSQL or its private configuration changed.');
    if (pending()) expect(read(journal) === pins, 'Pending release has different settings, database or image pins.');
    installation(!pending(),hashes);
  }
  recheck();
  const target = mode === '--apply' ? 1 : 0;
  if (!pending() && activeIndex() === target) { console.log('Selected release is running and verified.'); return; }
  if (!pending()) { quiet(); atomic(journal,pins,0o600); }
  function switchTo(index) {
    recheck();
    const changing = roles.filter(role => states.get(role)?.status === 'running' && states.get(role).index !== index);
    if (changing.length) {
      quiet();
      const stop = group => {
        const ids = group.map(role => states.get(role)).filter(row => row?.status === 'running').map(row => row.id);
        if (ids.length) d(['stop','--time','60',...ids], 'Quiesce application roles');
      };
      stop(['frontend','backend']);
      quiet();
      stop(changing.filter(role => workers[role]));
    }
    expect(identity() === databaseId, 'Database changed before selecting images.');
    activeIndex();
    atomic(selector,selectors[index],lstatSync(selector).mode & 0o777);
    const up = group => compose(selector,['up','-d','--no-deps','--no-build','--pull','never','--wait','--wait-timeout','150',...group]);
    up(['backend','frontend']);
    ready();
    up(['scheduler','source_scheduler']);
    installation(true,hashes);
    expect(identity() === databaseId, 'PostgreSQL changed during the switch.');
  }
  try {switchTo(target);}
  catch (error) {
    if (target === 1) {
      try {switchTo(0);}
      catch { throw Error('Activation and recovery did not finish. Rerun --rollback after checking the local services. '+error.message); }
      rmSync(journal);
      throw Error('Verified rollback to the previous images. '+error.message);
    }
    throw error;
  }
  rmSync(journal);
  console.log('Verified selected frontend, backend and both workers, with the original PostgreSQL container and volume.');
}

if (process.argv[1] && path.resolve(process.argv[1]) === filename) {
  try {activate(process.argv[2] || '--check',process.argv[3] || 'docker');}
  catch(error) {console.error(error.message);process.exitCode=1;}
}
