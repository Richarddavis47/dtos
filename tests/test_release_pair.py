"""Policy exercises use synthetic inputs only. Actual admission requires originals."""
import time
import unittest
from copy import deepcopy
from tools.validation.release_pair import REPO, classify, eligible, reconcile, recover


class ReleasePairTests(unittest.TestCase):
    def setUp(self):
        self.source = dict(source="a"*40, tree="b"*40, version="1.2.3", build=100)
        self.observation = dict(stage="preflight", application_started=False, daemon=True, controllers="2",
                                scratch=12*1024**3, docker=9*1024**3, image_bytes=0,
                                observed_at=int(time.time()), kernel=[2147483648, 0, 200000, 100000])

    def test_local_default_and_recoverable_infrastructure(self):
        observed = self.observation
        self.assertEqual(classify(observed), "local")
        for reason, patch in (("controllers", dict(controllers="1")), ("scratch", dict(scratch=42)),
                              ("controllers", dict(kernel=[2147483648, 20, 200000, 100000])),
                              ("executor", dict(daemon=False, reason="docker_missing")),
                              ("docker-volume", dict(docker=190, image_bytes=201, image_size=201, image="sha256:"+"b"*64))):
            row = observed | patch
            plan = dict(repo=REPO, binding=self.source, pr=11, mode="independent", reason=reason,
                        probes=[row | dict(observed_at=row["observed_at"]-1), row])
            self.assertEqual(eligible(plan, self.source), reason)
            with self.assertRaises(ValueError):
                eligible(plan | {"probes": [row]}, self.source)
            for key in self.source:
                with self.assertRaises(ValueError):
                    eligible(plan, self.source | {key: "other"})

    def test_application_failure_cannot_switch_lane(self):
        for fault in ("failure", "assertion", "timeout", "oom", "crash"):
            with self.assertRaises(ValueError):
                classify(self.observation | dict(application_started=True, stage=fault, scratch=0))
            with self.assertRaises(ValueError):
                classify(self.observation | dict(daemon=False, reason=fault))

    def test_independence_and_limits(self):
        k = {"memory.max":"2147483648","memory.peak":"1621340000","memory.swap.max":"0",
             "memory.swap.current":"0","memory.events":"oom 0\noom_kill 0","cpu.max":"200000 100000"}
        row = dict(samples=55, remaining=[], members=["python","node","chromium"], before=k, after=k,
                   inventory="inventory", dependencies="lock", environment="os", inputs="fixtures",
                   source="commit", tree="tree")
        unique = ("boot", "runner", "job_id", "run", "sha256", "artifact")
        a, b = (row | dict.fromkeys(unique, i) for i in (1, 2))
        reconcile(a, b)
        for key in unique:
            with self.assertRaises(ValueError):
                reconcile(a, b | {key:1})
        for key in ("source", "tree", "inventory", "dependencies", "environment", "inputs"):
            with self.assertRaises(ValueError):
                reconcile(a, b | {key:"changed"})
        for key in k:
            with self.assertRaises(ValueError):
                reconcile(a, b | dict(after=k | {key:"-1"}))

    def test_recovery_reuses_only_active_or_matching_original(self):
        run = dict(id=5, head_sha="same", path="flow", status="queued", conclusion=None)
        def decide(row):
            return recover([row], "same", "flow", "required")
        self.assertEqual(decide(run), "monitor")
        self.assertEqual(decide(run | dict(head_sha="other")), "start")
        run.update(status="completed", conclusion="failure")
        self.assertEqual(decide(run), "investigate")
        run.update(conclusion="success", artifacts=[])
        self.assertEqual(decide(run), "recover-original")
        run["artifacts"].append(dict(name="required", expired=False, workflow_run=dict(id=5,head_sha="same"),
                                     digest="sha256:"+"a"*64))
        self.assertEqual(decide(run), "verify-original")
        bad = deepcopy(run)
        bad["artifacts"][0]["expired"] = True
        self.assertEqual(decide(bad), "recover-original")
        run["artifacts"][0]["digest"] = "invalid"
        with self.assertRaises(ValueError):
            decide(run)

    def test_lost_workspace_reattaches_to_direct_child_and_never_overwrites(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from tools.validation.release_stages import restore_plan
        last = self.observation | {"controllers": "1"}
        saved = dict(repo=REPO, binding=self.source, pr=11, mode="independent", reason="controllers",
                     probes=[last | {"observed_at": last["observed_at"] - 1}, last])
        calls = ["c"*40, "", self.source["source"], json.dumps({"plan": saved})]
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root)
            with patch("tools.validation.release_stages.output", side_effect=calls):
                restore_plan(folder, self.source)
            with patch("tools.validation.release_stages.output", side_effect=calls), self.assertRaises(FileExistsError):
                restore_plan(folder, self.source)
            with patch("tools.validation.release_stages.output", side_effect=calls[:2] + ["d"*40]), self.assertRaises(ValueError):
                restore_plan(folder, self.source)
            self.assertEqual(json.loads((folder / "execution-plan.json").read_text()), saved)
