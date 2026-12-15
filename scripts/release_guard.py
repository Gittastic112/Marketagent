"""Read-only release evidence and an append-only local operator journal. No switch or restore."""
import argparse
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from scripts.recovery_metadata import normalize, read_text

GROUPS = """companies company_research_lists dcf_assumption_sets dcf_outputs document_assets
financial_extraction_candidates financial_metrics financial_statement_periods portfolio_cash_balances
portfolio_holdings portfolios portfolio_snapshots portfolio_transactions raw_documents thesis_assumptions
thesis_notes valuation_models""".split()
HEAD="al12cases"
RELEASE="laptop-20261215.3"
ADDITIONS={"case_revisions","review_activity","financial_receipts","earnings_records","close_proposals","relevance_records","research_records"}
PHASES=("preflight","writers_stopped","api_replaced","frontend_replaced","workers_started","verified")
ROLES=("backend","frontend","scheduler","source_scheduler")


def inventory(path):
    raw=read_text(path,64*1024*1024)
    rows=normalize(json.loads(raw) if raw.lstrip().startswith("[") else [json.loads(line) for line in raw.splitlines() if line])
    return rows


def proven_observations(original,current,prior,latest):
    if not prior or not latest:
        return False
    def check(rows,table):
        if len(rows)!=table["rows"] or len({v["id"] for v in rows})!=len(rows):
            return False
        hashes=sorted(v["sha256"] for v in rows)
        return all(re.fullmatch("[a-f0-9]{64}",v) for v in hashes) and sha256("".join(hashes).encode()).hexdigest()==table["sha256"]
    if not check(prior,original) or not check(latest,current):
        return False
    old={v["id"]:v["sha256"] for v in prior}
    new={v["id"]:v for v in latest}
    return (len(new)>len(old) and all(new.get(i,{}).get("sha256")==v for i,v in old.items()) and
            all(new[i]["eligible"] is True for i in new.keys()-old.keys()))


def fingerprint(tables):
    # Bind evidence to this collection of records without exporting any individual hash.
    payload = [[key, tables[key]["rows"], tables[key]["sha256"]] for key in GROUPS if key in tables]
    return sha256(json.dumps(payload).encode()).hexdigest()


def group_query():
    # Single consistent read. Names come only from the fixed source list above.
    sql = """SELECT '{name}', count(*),
        encode(sha256(convert_to(coalesce(string_agg(row_hash, '' ORDER BY row_hash COLLATE "C"), ''), 'UTF8')), 'hex')
        FROM (SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS row_hash
              FROM public.{name} t) hashes"""
    return ("BEGIN READ ONLY; SET LOCAL TIME ZONE 'UTC'; SET LOCAL DateStyle='ISO, YMD'; "
            "SET LOCAL extra_float_digits=3; SET LOCAL statement_timeout='12s'; " +
            " UNION ALL ".join(sql.format(name=key) for key in GROUPS) + "; COMMIT;")


def compare(before,after,prior=None,latest=None):
    """Compare sorted whole-row digests, including identifiers, foreign keys, JSON and file bytes."""
    def tables(rows):
        return {t["name"]:t for t in rows if t["kind"]=="table"}
    def version(rows):
        return next(t["revisions"] for t in rows if t["kind"]=="database")
    original,current=tables(before),tables(after)
    groups={name:dict(rows=current.get(name,{}).get("rows",0),match=name in original and
                      original[name]==current.get(name)) for name in GROUPS}
    upgrading=version(before)==["ad04jobcount"] and version(after)==[HEAD]
    changed={key for key in set(original)|set(current) if original.get(key)!=current.get(key)}
    allowed=set()
    if version(before) in (["ak11workspace"], ["aj10workers"]) and version(after)==[HEAD]:
        allowed.add("alembic_version")
        if "case_revisions" not in original and current.get("case_revisions",{}).get("rows")==0:
            allowed.add("case_revisions")
    if version(before)==["aj10workers"] and version(after)==[HEAD]:
        allowed.add("alembic_version")
        if "research_records" not in original and current.get("research_records",{}).get("rows")==0:
            allowed.add("research_records")
    if upgrading:
        allowed.add("alembic_version")
        allowed.update(k for k in ADDITIONS if k not in original and current.get(k,{}).get("rows")==0)
        # The nullable release column changes the JSON representation of a heartbeat.
        key="source_worker_heartbeats"
        if key in original and current.get(key,{}).get("rows")==original[key]["rows"]:
            allowed.add(key)
    if "market_prices" in changed and "market_prices" in current and "market_prices" in original and proven_observations(
            original["market_prices"],current["market_prices"],prior,latest):
        allowed.add("market_prices")
    unexpected=changed-allowed
    if version(after)!=[HEAD] or version(before) not in ([HEAD],["ak11workspace"],["ad04jobcount"],["aj10workers"]):
        unexpected.add("migration")
    if not ADDITIONS<=current.keys():
        unexpected.add("missing_tables")
    if any(not group["match"] for group in groups.values()):
        unexpected.add("important_records")
    if [r for r in before if r["kind"].startswith("asset")] != [r for r in after if r["kind"].startswith("asset")]:
        unexpected.add("asset_bytes")
    return dict(fingerprint=fingerprint(current),groups=groups,allowed=sorted(allowed & changed),unexpected=sorted(unexpected),
                state="blocked" if unexpected else "candidate")


def check_smoke(data,now,since):
    when=datetime.fromisoformat(data["checked_at"])
    return bool(data.get("format")==1 and data.get("release")==RELEASE and data.get("migration")==HEAD
                and data.get("state")=="Signed-in checks passed" and data.get("saved_read") is True
                and data.get("schema") is True and when.tzinfo and since<=when<=now and now-when<=timedelta(minutes=10)
                and {w["role"] for w in data["workers"] if w.get("compatible") is True and w.get("recent") is True}
                =={"daily-brief","valuation-source"})


def docker(*args):
    # Return only selected, non-secret fields. Never read container environment variables.
    return subprocess.run(["docker",*args],text=True,capture_output=True,timeout=15,check=True).stdout.strip()


def inspect_target(names,db_name,db_role,candidate,storage,minimum):
    if not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,126}",v) for v in [*names.values(),db_name,db_role]):
        raise ValueError("Invalid target")
    if len(set(names.values()))!=len(names) or minimum<=0 or shutil.disk_usage(storage).free<minimum:
        raise ValueError("Target collision or insufficient free space")
    def field(name,path):
        return docker("container","inspect","--format","{{json ."+path+"}}",name)
    locks={}
    running={}
    project=None
    bindings={}
    for role,name in names.items():
        labels=docker("container","inspect","--format",
                      '{{index .Config.Labels "com.docker.compose.project"}}|{{index .Config.Labels "com.docker.compose.service"}}',name)
        selected,service=labels.split("|")
        if not selected or service!=role or (project and project!=selected):
            raise ValueError("Unexpected Compose project or role")
        project=selected
        running[role]=json.loads(field(name,"State.Running"))
        matches=docker("ps","-q","--filter","label=com.docker.compose.project="+project,
                       "--filter","label=com.docker.compose.service="+role).splitlines()
        if len(matches)!=int(running[role]):
            raise ValueError("Duplicate or unknown service")
        ports=json.loads(field(name,"HostConfig.PortBindings")) or {}
        for entries in ports.values():
            for entry in entries or []:
                if entry["HostIp"] not in ("127.0.0.1","::1") or not entry["HostPort"]:
                    raise ValueError("Unsafe or unassigned port")
                key=(entry["HostIp"],entry["HostPort"])
                if key in bindings:
                    raise ValueError("Port conflict")
                bindings[key]=role
        if role!="postgres":
            image=json.loads(field(name,"Image"))
            if docker("image","inspect","--format","{{.Id}}",image)!=image:
                raise ValueError("Previous image unavailable")
            locks[role]=image
    if not all(re.fullmatch("sha256:[a-f0-9]{64}",value) and
               docker("image","inspect","--format","{{.Id}}",value)==value for value in candidate.values()):
        raise ValueError("Candidate image unavailable")
    db=names["postgres"]
    mounts=json.loads(field(db,"Mounts"))
    volumes=sorted((m["Destination"],m["Source"]) for m in mounts if m["Destination"].startswith("/var/lib/postgresql"))
    if not volumes:
        raise ValueError("Database mount unavailable")
    query="select system_identifier,current_database(),(select oid from pg_database where datname=current_database()),(select version_num from alembic_version) from pg_control_system()"
    identity=docker("exec",db,"psql","-XAtq","-U",db_role,"-d",db_name,"-v","ON_ERROR_STOP=1","-c",query)
    cluster,database,oid,head=identity.split("|")
    if database!=db_name or not cluster.isdigit() or not oid.isdigit() or head not in ("ad04jobcount","aj10workers","ak11workspace",HEAD):
        raise ValueError("Database identity or revision unresolved")
    digests=docker("exec", db, "psql", "-XAtq", "-U", db_role, "-d", db_name,
                   "-v", "ON_ERROR_STOP=1", "-c", group_query())
    tables={}
    for line in digests.splitlines():
        name, count, digest = line.split("|")
        if name in tables or not re.fullmatch("[a-f0-9]{64}", digest) or not count.isdigit():
            raise ValueError("Invalid record digest")
        tables[name]=dict(rows=int(count),sha256=digest)
    if set(tables)!=set(GROUPS):
        raise ValueError("Incomplete record digest")
    return dict(fingerprint=fingerprint(tables),identity=sha256(json.dumps([volumes,cluster,oid,database]).encode()).hexdigest(),
                active=locks,running=running,head=head,candidate=candidate,ports=sha256(repr(sorted(bindings.items())).encode()).hexdigest())


def next_step(history,phase,probe,now,smoke=None,proof=None):
    if len(history)>=len(PHASES) or phase!=PHASES[len(history)]:
        raise ValueError("Interrupted or out-of-order operation. Inspect the previous journal.")
    first=history[0]["probe"] if history else probe
    if any(first[k]!=probe[k] for k in ("identity","candidate","ports","fingerprint")):
        raise ValueError("Target, port or candidate changed")
    if phase=="writers_stopped" and first["head"]!=probe["head"]:
        raise ValueError("Revision changed before stopping writers")
    writers=("scheduler","source_scheduler")
    expected_workers=phase in ("preflight","workers_started","verified")
    if any(probe["running"][r]!=expected_workers for r in writers) or not probe["running"]["postgres"]:
        raise ValueError("Check writer and database state")
    if phase in ("preflight","frontend_replaced","workers_started","verified") and not all(
            probe["running"][r] for r in ("frontend","backend")):
        raise ValueError("Inactive application service")
    if phase=="api_replaced" and not probe["running"]["backend"]:
        raise ValueError("API not running")
    required=set()
    if phase in PHASES[2:]:
        required.add("backend")
        if probe["head"]!=HEAD:
            raise ValueError("Candidate schema not present")
    if phase in PHASES[3:]:
        required.add("frontend")
    if phase in PHASES[4:]:
        required.update(ROLES)
    for role in ROLES:
        expect=first["candidate"][role] if role in required else first["active"][role]
        if probe["active"][role]!=expect:
            raise ValueError("Unexpected image for phase")
    if phase=="verified":
        if (not proof or proof.get("fingerprint")!=probe["fingerprint"] or proof.get("state")!="candidate" or proof.get("unexpected") or
                set(proof["groups"])!=set(GROUPS) or not all(g["match"] for g in proof["groups"].values()) or
                not check_smoke(smoke or {},now,datetime.fromisoformat(history[-1]["at"]))):
            raise ValueError("Fingerprints or signed-in verification missing")
    return dict(phase=phase,at=now.isoformat(),probe=probe,
                state="verified" if phase=="verified" else "candidate" if phase=="preflight" else "interrupted",
                previous_schema_matches=first["head"]==probe["head"])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="mode",required=True)
    compare_cli=sub.add_parser("compare")
    for key in ("before","restored","after"):
        compare_cli.add_argument("--"+key,type=Path,required=True)
    compare_cli.add_argument("--prior-prices",type=Path)
    compare_cli.add_argument("--latest-prices",type=Path)
    compare_cli.add_argument("--through",required=True)
    compare_cli.add_argument("--seconds",type=float,required=True)
    step=sub.add_parser("step")
    step.add_argument("phase",choices=PHASES)
    step.add_argument("--journal",type=Path,required=True)
    step.add_argument("--proof",type=Path)
    step.add_argument("--smoke",type=Path)
    for name in (*ROLES,"postgres","database","role","backend_image","frontend_image"):
        step.add_argument("--"+name.replace("_","-"),required=True)
    step.add_argument("--minimum-bytes",type=int,required=True)
    args=parser.parse_args()
    now=datetime.now(UTC)
    if args.mode=="compare":
        before=inventory(args.before)
        through=datetime.fromisoformat(args.through)
        if not through.tzinfo or through>now or not 0<=args.seconds<86400:
            raise ValueError("Invalid recovery interval")
        def prices(path):
            return [json.loads(row) for row in read_text(path,64*1024*1024).splitlines()] if path else None
        report=compare(before,inventory(args.after),prices(args.prior_prices),prices(args.latest_prices))
        if inventory(args.restored)!=before:
            report.update(state="blocked",unexpected=report["unexpected"]+["restore"])
        print(json.dumps(dict(report,through=through.isoformat(),seconds=args.seconds)))
        return int(report["state"]=="blocked")
    names={r:getattr(args,r) for r in (*ROLES,"postgres")}
    candidates={r:args.frontend_image if r=="frontend" else args.backend_image for r in ROLES}
    path=args.journal
    probe=inspect_target(names,args.database,args.role,candidates,path.parent,args.minimum_bytes)
    import fcntl
    with os.fdopen(os.open(path,os.O_RDWR|os.O_APPEND|os.O_CREAT|os.O_NOFOLLOW,0o600),"a+") as journal:
        fcntl.flock(journal,fcntl.LOCK_EX)
        journal.seek(0)
        history=[json.loads(line) for line in journal]
        if history:
            for image in set(history[0]["probe"]["active"].values()):
                if not re.fullmatch("sha256:[a-f0-9]{64}",image) or docker("image","inspect","--format","{{.Id}}",image)!=image:
                    raise ValueError("Keep the previous release images available")
        proof=json.loads(read_text(args.proof)) if args.proof else None
        entry=next_step(history,args.phase,probe,now,json.loads(read_text(args.smoke)) if args.smoke else None,proof)
        journal.write(json.dumps(entry)+"\n")
        journal.flush()
        os.fsync(journal.fileno())
    print(json.dumps(dict(state=entry["state"],phase=entry["phase"],previous_schema_matches=entry["previous_schema_matches"],
                          steps=[row["phase"] for row in history]+[entry["phase"]],unexpected=(proof or {}).get("unexpected",[]),
                          groups=(proof or {}).get("groups",{}),through=(proof or {}).get("through"),seconds=(proof or {}).get("seconds"))))
    return 0


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
        raise SystemExit("Blocked. Check selected containers, previous phase, schema, storage and evidence. "+type(exc).__name__) from None
