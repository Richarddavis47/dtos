"""Run the full discovery corpus in fresh, ordered test processes."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest


# Full-run traces showed resident test-process memory accumulating across
# thousands of independent fixtures. Keep complete module suites together.
TESTS_PER_BATCH = 500
COMMAND = (sys.executable, "-m", "tools.validation.regression_batches")


def _cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _cases(item)
        else:
            yield item


def _parse_discovery(directory: str):
    loader = unittest.TestLoader()
    groups = list(loader.discover(directory))
    if loader.errors:
        raise RuntimeError("\n".join(loader.errors))
    return groups


def _batch_record(groups, start, end):
    ids = [case.id() for group in groups[start:end] for case in _cases(group)]
    signature = hashlib.sha256(json.dumps(ids).encode()).hexdigest()
    return dict(start=start, stop=end, count=len(ids), ordered_ids_sha256=signature)


def _plan(groups, batch_size):
    if batch_size < 1:
        raise ValueError("Regression batch size must be positive")
    batches = []
    count = start = 0
    previous_module = None
    for index, group in enumerate(groups):
        cases = list(_cases(group))
        if not cases:
            continue
        first_module = type(cases[0]).__module__
        if count and count + len(cases) > batch_size and first_module != previous_module:
            batches.append(_batch_record(groups, start, index))
            start, count = index, 0
        count += len(cases)
        previous_module = type(cases[-1]).__module__
    if count:
        batches.append(_batch_record(groups, start, len(groups)))
    if not batches:
        raise RuntimeError("Unittest discovery produced no tests")
    return batches


def _run_batch(directory, batch, receipt):
    groups = _parse_discovery(directory)
    start, stop = batch["start"], batch["stop"]
    if _batch_record(groups, start, stop) != batch:
        raise RuntimeError("Regression discovery changed between planning and execution")
    result = unittest.TextTestRunner().run(unittest.TestSuite(groups[start:stop]))
    receipt.write_text(json.dumps(dict(
        tests=result.testsRun,
        failures=len(result.failures),
        errors=len(result.errors),
        skipped=len(result.skipped),
        successful=result.wasSuccessful(),
        # The hosted summary retains only the tail of the final worker's log.
        # Report test IDs and source locations without fixture or subtest data.
        failed_cases=[
            dict(test=case.id().split(' ', 1)[0][:220],
                 locations=re.findall(r'File "[^"\n]*[/\\]([\w.-]+\.py)", line (\d+)', trace)[-4:])
            for case, trace in (result.failures + result.errors)[:12]
        ],
    )), encoding="utf-8")
    return int(not result.wasSuccessful())


def run_regressions(directory: str, *, batch_size: int = TESTS_PER_BATCH) -> int:
    """Keep planner and completed worker heaps outside the next worker's lifetime."""
    started = time.monotonic()
    with TemporaryDirectory(prefix="dtos-regression-") as folder:
        plan = Path(folder) / "plan.json"
        receipt = Path(folder) / "result.json"
        subprocess.run(
            (*COMMAND, "plan", "-s", directory, "--plan", str(plan), "--batch-size", str(batch_size)),
            check=True,
        )
        batches = json.loads(plan.read_text(encoding="utf-8"))
        totals = dict(tests=0, failures=0, errors=0, skipped=0)
        successful = True
        failures = []
        for index, batch in enumerate(batches):
            print(f"Regression batch {index + 1}/{len(batches)} ({batch['count']} tests)", flush=True)
            child = subprocess.run((*COMMAND, "discover", "-s", directory,
                                    "--plan", str(plan), "--batch", str(index),
                                    "--receipt", str(receipt)), check=False)
            if not receipt.is_file():
                raise RuntimeError(f"Regression batch {index + 1} exited without a result ({child.returncode})")
            result = json.loads(receipt.read_text(encoding="utf-8"))
            receipt.unlink()
            if result["tests"] != batch["count"] or child.returncode != int(not result["successful"]):
                raise RuntimeError(f"Regression batch {index + 1} did not execute its complete plan")
            for key in totals:
                totals[key] += result[key]
            successful &= result["successful"]
            failures.extend(result.get("failed_cases", [])[:12 - len(failures)])

    print(f"\nRan {totals['tests']} tests in {time.monotonic() - started:.3f}s\n", flush=True)
    details = ", ".join(f"{key}={totals[key]}" for key in ("failures", "errors", "skipped") if totals[key])
    print(("OK" if successful else "FAILED") + (f" ({details})" if details else ""), flush=True)
    if not successful:
        print(json.dumps(dict(regression_totals=totals, failed_cases=failures)), file=sys.stderr, flush=True)
    return int(not successful)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("discover", "plan"))
    parser.add_argument("-s", "--start-directory", required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--batch-size", type=int, default=TESTS_PER_BATCH)
    parser.add_argument("--batch", type=int)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    if args.operation == "plan":
        batches = _plan(_parse_discovery(args.start_directory), args.batch_size)
        args.plan.write_text(json.dumps(batches), encoding="utf-8")
        return 0
    if args.batch is not None:
        batch = json.loads(args.plan.read_text(encoding="utf-8"))[args.batch]
        return _run_batch(args.start_directory, batch, args.receipt)
    return run_regressions(args.start_directory, batch_size=args.batch_size)


if __name__ == "__main__":
    raise SystemExit(main())
