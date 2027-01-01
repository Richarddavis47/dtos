"""Qualified independent lane tests for the build 2372 guarded publisher."""
from pathlib import Path
import copy
import json
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.release import guard_2372 as guard, publish


class Build2372GuardTests(unittest.TestCase):
    def setUp(self):
        self.plan = guard.IDENTITY | {
            "runs": [{"id": run} for run in sorted(guard.RUNS)],
            "independent": {"run": guard.SECOND[0], "sha256": "1" * 64},
        }

    def test_authorization_is_exact_and_requires_the_plan_seal(self):
        with patch.object(guard, "SEALED_PLAN", guard.seal(self.plan)):
            self.assertTrue(guard.authorized(self.plan))
            for key, value in [
                ("candidate", "a" * 40), ("tree", "b" * 40), ("build", 2373),
                ("version", "1.22.158"), ("actor", "another"),
                ("pr", 449), ("canonical_exception", ""), ("product_tests", 1109),
            ]:
                with self.subTest(key=key), self.assertRaises(RuntimeError):
                    guard.authorized(self.plan | {key: value})
            incomplete = dict(self.plan)
            del incomplete["independent"]
            with self.assertRaisesRegex(RuntimeError, "unsealed"):
                guard.authorized(incomplete)
            with self.assertRaisesRegex(RuntimeError, "unsealed"):
                guard.authorized(self.plan | {"independent": {"run": guard.PRIMARY[0]}})
            with self.assertRaisesRegex(RuntimeError, "wrong original hosted runs"):
                guard.authorized(self.plan | {"runs": self.plan["runs"][:-1]})

    def test_two_executions_must_be_independent_and_compatible(self):
        different = ("boot", "runner", "run", "job_id", "artifact", "sha256", "workflow")
        shared = ("inventory", "dependencies", "environment", "source", "tree")
        first = {key: "first" for key in different} | {key: "shared" for key in shared}
        second = {key: "second" for key in different} | {key: "shared" for key in shared}
        guard.distinct(first, second)
        for key in different + shared:
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                guard.distinct(first, second | {key: first[key] if key in different else "different"})

    def test_kernel_limits_and_oom_are_required(self):
        exact = {"memory.max": "2147483648", "memory.swap.max": "0", "memory.swap.current": "0",
                 "memory.peak": "12500000", "cpu.max": "200000 100000",
                 "memory.events": "oom 0\noom_kill 0\n"}
        guard.resources(exact)
        for key,value in [("memory.max","max"), ("memory.swap.max","1"), ("memory.swap.current", "1"),
                          ("cpu.max","100000 100000"), ("memory.events","oom 1\noom_kill 0\n")]:
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                guard.resources(exact | {key: value})

    def test_archive_must_match_original_bytes_before_admission(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "proof.zip"
            publish.make_zip(path, {"test.log": b"original log payload"})
            digest = publish.digest(path)
            damaged = bytearray(path.read_bytes())
            damaged[40] ^= 255
            path.write_bytes(damaged)
            self.assertNotEqual(digest, publish.digest(path))
            with self.assertRaises((RuntimeError, zipfile.BadZipFile)):
                publish.verify_zip(path)

    def test_supplemental_cleanup_missing_fails_closed(self):
        info = {"run": 1, "attempt": 1, "workflow_commit": "b" * 40}
        resources = {"memory.max": "2147483648", "memory.swap.max": "0", "memory.swap.current": "0",
                     "memory.peak": "12500000", "cpu.max": "200000 100000", "memory.events": "oom 0\noom_kill 0\n"}
        receipt = dict(info, source=guard.IDENTITY["candidate"], tree=guard.IDENTITY["tree"], location="github-hosted",
                       repository=guard.IDENTITY["repository"], job="supplement", started="0", finished="1",
                       cgroup="0::/fixture", passed=True, exit_code=0, remaining=[], members={"python":[2]},
                       before=resources, after=resources)
        state = {"ExitCode": 0, "Pid": 0, "OOMKilled": False, "Running": False, "Error": ""}
        limits = "2147483648 2147483648 2000000000 none"
        guard.verify_supplemental_container(receipt, state, limits, info, "f" * 64)
        with self.assertRaisesRegex(RuntimeError, "cleanup"):
            guard.verify_supplemental_container(receipt, state, limits, info, "")
        with self.assertRaises(RuntimeError):
            guard.verify_supplemental_container(receipt | {"remaining": ["4"]}, state, limits, info, "f" * 64)

    def test_census_rejects_missing_failure_and_reused_test_start(self):
        class Evidence:
            def __init__(self, events):
                self.events = events
            def read(self, name):
                if name == "tests.jsonl":
                    rows = self.events
                else:
                    rows = [{"event": "validation_child_completed", "step": step, "return_code": 0}
                            for step in guard.GATES] + [{"event": "validator_final_summary", "gates": 10}]
                return "\n".join(json.dumps(row) for row in rows).encode()
        start = {"test": "fixture", "pid": 1, "event": "start"}
        stop = start | {"event": "stop"}
        for rows in ([start], [start, start, stop], [start, start | {"event": "failure"}, stop]):
            with self.subTest(rows=rows), self.assertRaises(RuntimeError):
                guard.census(Evidence(rows))

    def test_final_exception_plan_requires_the_independent_manifest(self):
        path = Path(".github/release-plans/2372.json")
        plan = json.loads(path.read_text())
        publish.verify_plan(plan)
        with self.assertRaisesRegex(RuntimeError, "independent_canonical_entries"):
            publish.verify_plan(plan | {"independent_canonical_entries": None})
        with self.assertRaisesRegex(RuntimeError, "cannot claim local"):
            publish.verify_plan(plan | {"local_canonical_entries": 957})

    def test_publisher_advance_requires_fresh_preparation(self):
        plan = json.loads(Path(".github/release-plans/2372.json").read_text())
        old = {"head_sha": "1" * 40}
        with (
            patch.dict("os.environ", {"GITHUB_SHA": "2" * 40}),
            patch.object(publish, "api", return_value=old),
            tempfile.TemporaryDirectory() as folder,
            self.assertRaisesRegex(RuntimeError, "not successful on this publisher source"),
        ):
            publish.verify_preparation(plan, Path(folder), {}, 1)

    def test_rejects_fallback_record_replacement(self):
        raw = json.loads(guard.EXECUTION_FILE.read_bytes())
        for key, value in (("pr", 449), ("reason", "test_failure"), ("mode", "local")):
            changed = copy.deepcopy(raw)
            changed["plan"][key] = value
            data = json.dumps(changed).encode()
            with patch.object(Path, "read_bytes", return_value=data), self.assertRaisesRegex(RuntimeError, "unsealed"):
                guard.validate_lane()

    def test_rejects_failed_application_as_infrastructure(self):
        observed = guard.validate_lane()["plan"]
        altered = copy.deepcopy(observed)
        altered["probes"][-1]["application_started"] = True
        with self.assertRaises(ValueError):
            guard.policy.eligible(altered, guard.CANDIDATE_INPUTS)
