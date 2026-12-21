"""Fail closed on ambiguous origins, incomplete results, substitutions and missing approvals."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from tools.release import independent as gate
from tools.release import publish


class IndependentPublisherTests(unittest.TestCase):
    def setUp(self):
        self.plan = dict(validation_mode="B", independent={}, repository="owner/app", pr=448,
                         candidate="a"*40, tree="b"*40, build=2359, version="1.22.144")
        self.config = dict(source="c"*40)
        self.pr = dict(merged=True, number=449, merge_commit_sha="c"*40,
                       base=dict(ref=gate.POLICY_BASE, repo=dict(full_name="owner/app")),
                       head=dict(sha="d"*40), user=dict(login="author"))
        self.review = dict(commit_id="d"*40, user=dict(login="second",type="User"),
                           author_association="COLLABORATOR", state="APPROVED")
        self.diag = json.dumps(dict(candidate="a"*40,tree="b"*40,executor="disposable",
                              reason="executor-offline",compliant=False,observed_at="2026-12-21",
                              record={"connectivity":"offline"})).encode()
        self.request = dict(self.plan, policy="dual-canonical-v1",
                            local_unavailable=dict(reason="executor-offline",
                            sha256=gate.sha(self.diag),summary="Cloud executor unreachable at preflight"))

    def auth(self):
        gate.authorize(self.plan,self.config,self.pr,[self.review],self.request,
                       self.config["source"],self.diag)

    def test_policy_requires_independent_approval(self):
        self.auth()
        self.review["user"]["type"]="Bot"
        self.assertRaises(RuntimeError,self.auth)
        self.review["user"]["type"]="User"
        self.review["user"]["login"]="author"
        self.assertRaises(RuntimeError,self.auth)

    def test_requires_original_outage(self):
        self.diag+=b" "
        self.assertRaises(RuntimeError,self.auth)

    def test_wrong_tree_and_unmerged_policy(self):
        self.pr["merged"]=False
        self.assertRaises(RuntimeError,self.auth)
        self.pr["merged"]=True
        self.request["tree"]="e"*40
        self.assertRaises(RuntimeError,self.auth)

    def test_truncated_archive_without_receipts(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"original.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("tests.jsonl","")
            with self.assertRaises((RuntimeError,KeyError)):
                gate.verify_original(publish,path,self.plan,self.config,"primary",
                                     dict(sha256=publish.digest(path),entries=1),{},1)

    def test_earlier_request(self):
        self.request["candidate"]="f"*40
        self.assertRaises(RuntimeError,self.auth)

    def test_no_silent_mode_change(self):
        self.assertEqual(gate.mode({}),"A")
        self.assertEqual(gate.mode(self.plan),"B")
        for p in (dict(independent={}),dict(validation_mode="B"),dict(validation_mode="hosted")):
            self.assertRaises(RuntimeError,gate.mode,p)

    def test_all_unique_factors(self):
        def capsule(n):
            result=dict.fromkeys("dependencies inputs observer harness".split(),"a"*64)
            result.update(dict.fromkeys("run workflow job runner artifact sha256 machine container events trace".split(),n))
            return result
        a,b=capsule(1),capsule(2)
        gate.independent(a,b)
        for key in a:
            with self.subTest(key=key):
                bad=dict(b)
                bad[key]=a[key] if a[key]!=b[key] else "b"*64
                self.assertRaises(RuntimeError,gate.independent,a,bad)

    def test_cancelled_retried_missing_and_cross_run(self):
        row=dict(run=1,job=2,artifact=3,sha256="h")
        run=dict(id=1,head_repository=dict(full_name="owner/app"),event="push",head_sha="c"*40,
                 head_branch=gate.POLICY_BASE,path=".github/workflows/independent-secondary.yml",
                 run_attempt=1,status="completed",conclusion="success")
        job=dict(id=2,run_id=1,run_attempt=1,name="canonical-secondary",status="completed",
                 conclusion="success",runner_id=98,runner_name="instance",labels=["ubuntu-24.04"],
                 steps=[dict(conclusion="success")])
        artifact=dict(id=3,expired=False,workflow_run=dict(id=1,head_sha="c"*40),
                      digest="sha256:h",name="canonical-secondary-1")
        def verify():
            gate.remote("secondary",self.config,row,run,job,artifact,"owner/app")
        verify()
        for obj,key,value in ((run,"run_attempt",2),(run,"conclusion","cancelled"),
             (job,"status","in_progress"),(job,"steps",[]),(artifact,"expired",True),
             (artifact,"digest","sha256:forged"),(artifact["workflow_run"],"id",2)):
            with self.subTest(key=key):
                old=obj[key]
                obj[key]=value
                self.assertRaises(RuntimeError,verify)
                obj[key]=old

    def test_kernel_and_descendant_controls(self):
        measurement=dict(time=1,limit=2**31,swap=0,cpu=200000,period=100000,
                         peak=40,events={"oom":0,"oom_kill":0})
        proof=dict(group="0::/",start=measurement,finish=deepcopy(dict(measurement,time=5,peak=55)),
                   residual=[],samples=9,runner=9,exit_code=0,python_pids=[9,10],
                   members=dict(python=9,node=21,chromium=22))
        result=dict(process_cleanup=dict(validator_reaped=True,timeout_triggered=False,validator_pid=10),
                    started_at=2,finished_at=4,kernel_peak=50,
                    final_memory=dict(cgroup_limit_bytes=2**31,cgroup_memory_events={"oom":0,"oom_kill":0}))
        docker=dict(limits=dict(Memory=2**31,MemorySwap=2**31,NanoCpus=2000000000,NetworkMode="none",
                           CgroupnsMode="private"),State=dict(Status="exited",ExitCode=0,OOMKilled=False,
                           Running=False),Id="a"*64,Image="sha256:"+"b"*64)
        def verify():
            gate.verify_proof(proof,docker,result,dict(retired=6))
        verify()
        for obj,k,v in ((measurement,"limit",2**32),(measurement,"swap",1),(measurement,"cpu",100000),
                       (proof["finish"]["events"],"oom",1),(measurement["events"],"oom_kill",1),
                       (proof["finish"],"peak",2**31+1),(proof,"residual",[22]),
                       (proof,"python_pids",[9]),(proof,"members",{"python":9}),
                       (docker["State"],"OOMKilled",True),(docker["limits"],"NetworkMode","bridge")):
            with self.subTest(key=k):
                old=obj[k]
                obj[k]=v
                self.assertRaises(RuntimeError,verify)
                obj[k]=old
        del measurement["limit"]
        self.assertRaises(KeyError,verify)

    def test_complete_discovery_and_gate_identity(self):
        tests=[dict(pid=1,event=e,test=t) for t in ("A","B") for e in ("start","stop")]
        trace=[dict(event="validation_child_completed",step=s,return_code=0) for s in gate.GATES]
        trace.append(dict(event="validator_final_summary",gates=10))
        class Archive:
            def read(self,name):
                return "\n".join(map(json.dumps,tests if name=="tests.jsonl" else trace))
        def verify():
            gate.inventory(Archive(),gate.sha(json.dumps(["A","B"]).encode()),2)
        verify()
        tests[-1]["test"]="A"
        self.assertRaises(RuntimeError,verify)
        tests[-1]["test"]="B"
        tests[-2:]=[]
        self.assertRaises(RuntimeError,verify)
        tests.extend(dict(pid=1,event=e,test="B") for e in ("start","stop"))
        trace[0]["return_code"]=1
        self.assertRaises(RuntimeError,verify)
        trace.pop(0)
        self.assertRaises(RuntimeError,verify)

    def test_no_visual_no_mode_b(self):
        self.assertRaises(RuntimeError,gate.collect,publish,self.plan,None,dict(passed=False))

    def test_modified_original(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"original.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("result.json","{}")
            expected=publish.digest(path)
            with path.open("ab") as f:
                f.write(b"changed")
            self.assertRaises(RuntimeError,gate.verify_original,publish,path,self.plan,self.config,
                              "primary",dict(sha256=expected),{},1)

    def test_repacked_hosted_receipt_is_not_local(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a, b = root / "hosted.zip", root / "recovery.zip"
            payload = {n:b"repeat" for n in ("tests.jsonl","canonical-trace.jsonl","result.json")}
            publish.make_zip(a,payload)
            publish.make_zip(b,{"local-canonical/"+k:v for k,v in payload.items()})
            self.assertRaises(RuntimeError,gate.distinguish_local,b,a)
            publish.make_zip(b,{"local-canonical/execution.json":b"{}"})
            self.assertRaises(RuntimeError,publish.verify_local_recovery,b,self.plan)
