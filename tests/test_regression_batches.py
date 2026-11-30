"""Real subprocess controls for the canonical discovery gate."""
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import textwrap
import unittest


class RegressionBatchTests(unittest.TestCase):
    def fixture(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        marker = root / "order.txt"
        return root, marker

    def run_fixture(self, root, batch_size):
        env = os.environ.copy()
        # The miniature child corpus must not enter the enclosing release's
        # attribution ledger. Its unmodified console is checked here instead.
        env.pop("DTOS_ATTRIBUTION_TEST_LOG", None)
        return subprocess.run(
            (sys.executable, "-m", "tools.validation.regression_batches", "discover",
             "-s", str(root), "--batch-size", str(batch_size)),
            capture_output=True, text=True, env=env, check=False,
        )

    def test_process_exit_releases_globals_without_splitting_module_fixtures(self):
        root, marker = self.fixture()
        (root / "test_first.py").write_text(textwrap.dedent(f"""\
            import os
            from pathlib import Path
            import unittest

            marker = Path({str(marker)!r})
            def setUpModule():
                marker.write_text("module opens\\n" + str(os.getpid()) + "\\n")

            class First(unittest.TestCase):
                def test_a(self):
                    os.environ["DTOS_BATCH_FIXTURE_SENTINEL"] = "current module"

                def test_b(self):
                    self.assertEqual(os.environ["DTOS_BATCH_FIXTURE_SENTINEL"], "current module")

            def tearDownModule():
                with marker.open("a") as output:
                    output.write("module closes\\n")
            """), encoding="utf-8")
        (root / "test_second.py").write_text(textwrap.dedent(f"""\
            import os
            from pathlib import Path
            import unittest

            class Second(unittest.TestCase):
                def test_after_teardown(self):
                    self.assertNotIn("DTOS_BATCH_FIXTURE_SENTINEL", os.environ)
                    lines = Path({str(marker)!r}).read_text().splitlines()
                    self.assertEqual([lines[0], lines[2]], ["module opens", "module closes"])
                    self.assertNotEqual(int(lines[1]), os.getpid())
            """), encoding="utf-8")
        outcome = self.run_fixture(root, 1)
        self.assertEqual(outcome.returncode, 0, outcome.stdout + outcome.stderr)
        self.assertRegex(outcome.stdout, r"Ran 3 tests in [0-9.]+s\s+OK\s*$")

    def test_a_failed_batch_still_executes_the_remaining_discovery(self):
        root, marker = self.fixture()
        (root / "test_first.py").write_text(textwrap.dedent("""\
            import unittest

            class First(unittest.TestCase):
                def test_real_failure(self):
                    self.fail("fixture failure")
            """), encoding="utf-8")
        (root / "test_second.py").write_text(textwrap.dedent(f"""\
            from pathlib import Path
            import unittest

            class Second(unittest.TestCase):
                def test_reached(self):
                    Path({str(marker)!r}).write_text("ran the next batch")
            """), encoding="utf-8")
        outcome = self.run_fixture(root, 1)
        self.assertEqual(outcome.returncode, 1, outcome.stdout + outcome.stderr)
        self.assertIn("fixture failure", outcome.stderr)
        self.assertEqual(marker.read_text(encoding="utf-8"), "ran the next batch")
        self.assertRegex(outcome.stdout, r"Ran 2 tests in [0-9.]+s\s+FAILED \(failures=1\)\s*$")
