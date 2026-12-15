from datetime import UTC,datetime,timedelta
from hashlib import sha256
import unittest
from unittest.mock import patch
from pathlib import Path
import json

from scripts.release_guard import ADDITIONS,GROUPS,HEAD,PHASES,RELEASE,ROLES,check_smoke,compare,next_step,proven_observations,inspect_target


class Guard(unittest.TestCase):
    def test_interrupt_before_and_after_api_and_complete(self):
        now=datetime.now(UTC)
        old={k:"old" for k in ROLES}
        new={k:"new" for k in ROLES}
        history=[]
        run={k:True for k in [*ROLES,"postgres"]}
        probe=dict(fingerprint="bound",identity="fixed",ports="bound",candidate=new,active=old,running=run,head="ad04jobcount")
        for phase in PHASES:
            if phase=="writers_stopped":
                run=dict(run,scheduler=False,source_scheduler=False)
            if phase=="api_replaced":
                probe=dict(probe,head=HEAD,active=dict(old,backend="new"))
            if phase=="frontend_replaced":
                probe=dict(probe,active=dict(old,backend="new",frontend="new"))
            if phase=="workers_started":
                probe=dict(probe,active=new)
                run=dict(run,scheduler=True,source_scheduler=True)
            probe=dict(probe,running=run)
            if phase in ("writers_stopped","api_replaced"):
                with self.assertRaises(ValueError):
                    next_step(history,"verified",probe,now)
                with self.assertRaises(ValueError):
                    next_step(history,phase,dict(probe,identity="other"),now)
            if phase=="verified":
                with self.assertRaises(ValueError):
                    next_step(history,phase,probe,now)
            smoke=dict(format=1,release=RELEASE,migration=HEAD,state="Signed-in checks passed",saved_read=True,
                       schema=True,checked_at=now.isoformat(),workers=[dict(role=k,compatible=True,recent=True)
                       for k in ("valuation-source","daily-brief")])
            proof=dict(state="candidate",fingerprint="bound",groups={name:{"match":True} for name in GROUPS})
            if phase=="verified":
                with self.assertRaises(ValueError):
                    next_step(history,phase,probe,now,smoke,dict(proof,fingerprint="unrelated"))
            result=next_step(history,phase,probe,now,smoke,proof)
            history.append(result)
        self.assertEqual(history[1]["state"],"interrupted")
        self.assertEqual(history[2]["state"],"interrupted")
        self.assertFalse(history[2]["previous_schema_matches"])
        self.assertEqual(history[-1]["state"],"verified")
        self.assertFalse(check_smoke(smoke,now+timedelta(minutes=11),now))

    def test_same_count_and_relationship_change_block(self):
        rows=[dict(kind="database",revisions=[HEAD])]+[dict(kind="table",name=name,rows=1,sha256="original")
            for name in set(GROUPS)|ADDITIONS]
        self.assertEqual(compare(rows,rows)["state"],"candidate")
        for table in ("dcf_outputs","portfolio_holdings"):
            changed=[dict(r,sha256="changed") if r.get("name")==table else r for r in rows]
            self.assertEqual(compare(rows,changed)["state"],"blocked")
            self.assertFalse(compare(rows,changed)["groups"][table]["match"])

    def test_additions_require_all_prior_observations_and_verified_new_input(self):
        before=[dict(id=1,sha256="a"*64,eligible=False)]
        after=before+[dict(id=2,sha256="b"*64,eligible=True)]
        def table(rows):
            return dict(rows=len(rows),sha256=sha256("".join(sorted(r["sha256"] for r in rows)).encode()).hexdigest())
        self.assertTrue(proven_observations(table(before),table(after),before,after))
        wrong=[dict(after[0],sha256="c"*64),after[1]]
        self.assertFalse(proven_observations(table(before),table(wrong),before,wrong))
        after[1]["eligible"]=False
        self.assertFalse(proven_observations(table(before),table(after),before,after))

    def test_inspection_rejects_unsafe_or_ambiguous_targets(self):
        names={key:key for key in (*ROLES,"postgres")}
        image="sha256:"+"a"*64
        candidates={key:image for key in ROLES}

        def inspect(*args):
            if args[0]=="ps":
                return "one\ntwo" if scenario=="duplicate" else "one"
            if args[0]=="image":
                return "missing" if scenario=="missing" else image
            if args[0]=="exec":
                return "1|demo|2|"+HEAD if "system_identifier" in args[-1] else "\n".join(f"{k}|0|"+"0"*64 for k in GROUPS)
            if "Labels" in args[-2]:
                return "lab|"+args[-1]
            ports={"80/tcp":[dict(HostIp="0.0.0.0" if scenario=="broad" else "127.0.0.1",HostPort="8080")]}
            return json.dumps({"{{json .HostConfig.PortBindings}}":ports if args[-1]=="frontend" else {},
                "{{json .State.Running}}":True,"{{json .Image}}":image,
                "{{json .Mounts}}":[dict(Destination="/var/lib/postgresql/data",Source="lab")]}[args[-2]])

        with patch("scripts.release_guard.docker",side_effect=inspect):
            scenario="safe"
            args=(names,"demo","reader",candidates,Path("."))
            self.assertEqual(inspect_target(*args,1)["active"], candidates)
            with self.assertRaises(ValueError):
                inspect_target(*args,2**62)
            for scenario in ("broad","duplicate","missing"):
                with self.subTest(scenario=scenario), self.assertRaises(ValueError):
                    inspect_target(*args,1)

    def test_workspace_upgrade_accepts_only_an_empty_new_table(self):
        before = [dict(kind="database", revisions=["aj10workers"])]
        before.extend(dict(kind="table", name=key, rows=1, sha256="same")
                      for key in (set(GROUPS) | ADDITIONS | {"source_worker_heartbeats"}) - {"research_records"})
        after = [dict(kind="database", revisions=[HEAD]), *before[1:],
                 dict(kind="table", name="research_records", rows=0, sha256="empty")]
        report = compare(before, after)
        self.assertEqual(report["state"], "candidate")
        self.assertEqual(report["allowed"], ["research_records"])
        after[-1] = dict(after[-1], rows=1)
        self.assertIn("research_records", compare(before, after)["unexpected"])
        after[-1] = dict(after[-1], rows=0)
        after = [dict(row, sha256="changed") if row.get("name")=="source_worker_heartbeats" else row for row in after]
        self.assertIn("source_worker_heartbeats", compare(before, after)["unexpected"])

    def test_case_migration_preserves_every_prior_record(self):
        before=[dict(kind="database",revisions=["ak11workspace"])]
        before.extend(dict(kind="table",name=k,rows=1,sha256="same") for k in (set(GROUPS)|ADDITIONS)-{"case_revisions"})
        new=dict(kind="table",name="case_revisions",rows=0,sha256="empty")
        after=[dict(kind="database",revisions=[HEAD]),*before[1:],new]
        self.assertEqual(compare(before,after)["allowed"],["case_revisions"])
        self.assertEqual(compare(before,after)["state"],"candidate")
        self.assertEqual(compare(before,after[:-1])["state"],"blocked")
        self.assertIn("case_revisions",compare(before,[*after[:-1],dict(new,rows=1)])["unexpected"])
        self.assertIn("research_records",compare(before,[dict(r,rows=2) if r.get("name")=="research_records" else r for r in after])["unexpected"])
