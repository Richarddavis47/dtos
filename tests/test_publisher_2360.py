"""Negative controls only. These fixture dictionaries are never release receipts."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from tools.release import guard_2360 as g
from tools.release import publish as p


class OneTimeLocationTests(unittest.TestCase):
    def setUp(self):
        self.plan = dict(g.IDENTITY, runs=g.RUNS)
        self.plan.update(hosted_supplements={}, artifacts=[], independent={})
        self.sample = {"memory.max": "2147483648", "memory.swap.max": "0", "memory.swap.current": "0",
                       "cpu.max": "200000 100000", "memory.peak": "98765", "memory.events": "oom 0\noom_kill 0"}
        self.obs = dict(location="github-hosted", run=str(g.SECOND[0]), job=g.SECOND[2], group="0::/",
                        attempt="1", members=dict(python="2", node="6", chromium="19"), boot="a"*64,
                        samples=12, started=1, finished=2, remaining=[], workflow_sha=g.SECOND[3],
                        before=self.sample, after=self.sample)

    def test_scope_source_and_seal(self):
        with patch.object(g, "SEAL", g.seal(self.plan)):
            self.assertTrue(g.authorized(self.plan))
            for k in g.IDENTITY:
                if k == "canonical_exception":
                    continue
                with self.subTest(k=k), self.assertRaises(RuntimeError):
                    g.authorized(self.plan | {k: "superseded"})
            for k in ("independent", "runs", "artifacts", "hosted_supplements", "recovery_parts"):
                with self.assertRaises(RuntimeError):
                    g.authorized(self.plan | {k: "altered"})
            self.assertFalse(g.authorized(dict(build=2361)))
            with self.assertRaises(RuntimeError):
                p.verify_plan(dict(build=2361, finalized=True))

    def test_two_executions_not_one(self):
        fields = ("boot", "runner", "job_id", "run", "sha256", "artifact", "job", "workflow")
        a = dict(dict.fromkeys(fields, 1), inventory=1, dependencies=1, source=1, tree=1)
        b = a | dict.fromkeys(fields, 2)
        g.distinct(a, b)
        for k in a:
            with self.subTest(k=k), self.assertRaises(RuntimeError):
                g.distinct(a, b | {k: a[k] if k in fields else 9})

    def test_insufficient_limits(self):
        g.kernel(self.obs, g.SECOND)
        for change in ({"memory.max": "max"}, {"memory.peak": "2147483649"},
                       {"memory.swap.current": "1"}, {"memory.swap.max": "max"}, {"cpu.max": "100000 100000"},
                       {"memory.events": "oom 1\noom_kill 0"}, {"memory.events": "oom 0\noom_kill 1"}):
            for phase in ("before", "after"):
                with self.subTest(phase=phase, change=change), self.assertRaises(RuntimeError):
                    g.kernel(self.obs | {phase: self.sample | change}, g.SECOND)

    def test_identity_cleanup_and_processes(self):
        for change in (dict(members=dict(python="2")), dict(location="local"), dict(remaining=["8"]),
                       dict(run=str(g.PRIMARY[0])), dict(attempt="2"), dict(samples=0), dict(boot=""),
                       dict(workflow_sha=g.PRIMARY[3]), dict(failure="monitoring interrupted")):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                g.kernel(self.obs | change, g.SECOND)

    def test_visual_receipts_and_supplemental_groups_required(self):
        with patch.object(g, "SEAL", g.seal(self.plan)):
            with self.assertRaisesRegex(RuntimeError, "visual"):
                g.verify_pair(self.plan, [], None, {})
            with self.assertRaisesRegex(RuntimeError, "13 required"):
                g.verify_pair(self.plan, [], None, dict(passed=True, screenshots=76))
            with self.assertRaisesRegex(RuntimeError, "supplemental"):
                p.verify_2359_supplements(None, self.plan, None)

    def test_changed_or_missing_test_rejected(self):
        row = dict(test="different", pid=1, event="start")
        for data in ([], [row], [row, row], [row, row | {"event": "failure"}],
                     [row, row | {"event": "stop"}] * g.IDENTITY["canonical_tests"]):
            with self.assertRaises(RuntimeError):
                g.census(deepcopy(data), [])

    def test_incomplete_metadata_cannot_admit_secondary(self):
        for state in ("cancelled", "failure", "in_progress"):
            with patch.object(p, "api", side_effect=[dict(id=g.SECOND[0], conclusion=state), {}, {}]), \
                    patch.object(p, "download") as transfer, self.assertRaises((KeyError, RuntimeError)):
                g.inspect(self.plan, None, g.SECOND, dict(id=2))
            transfer.assert_not_called()
