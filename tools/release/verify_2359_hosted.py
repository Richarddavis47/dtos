"""Read back original build 2359 Actions evidence without production access."""

import hashlib
import json
from pathlib import Path
import sys
import zipfile

from tools.release import publish

REPO = "repos/Richarddavis47/dtos"
HEAD = "63264b390c6e7b5c311df91e001fb0c9945bf6f0"
TREE = "77d11456501fc72f23019b1fad54afdd034a807f"
RUN = 50805460982
JOB = 156789957194
ARTIFACT = 17445843673
DIGEST = "e3eae470a06ac92bc6c54f3b4c522c3b1fb6d42cf03ca6b5315a14c857caff91"
RESOURCE_ARGS = b"--memory 2g --memory-swap 2g --cpus 2 --network none"
GATES = (
    "Committed whitespace", "Working-tree whitespace", "Staged whitespace",
    "Python compilation", "Ruff", "Dependency integrity",
    "Unit and regression tests", "Route and OpenAPI validation",
    "Tracked HTTP smoke validation", "Process cleanup",
)


def verify_inventory(archive):
    tests = [json.loads(row) for row in archive.read("tests.jsonl").splitlines()]
    starts = []
    active = set()
    for row in tests:
        key = row["pid"], row["test"]
        if row["event"] == "start":
            publish.require(key not in active, "Concurrent duplicate canonical test")
            active.add(key)
            starts.append(row["test"])
        else:
            publish.require(row["event"] == "stop" and key in active, "Unmatched canonical test")
            active.remove(key)
    inventory = hashlib.sha256(json.dumps(sorted(starts)).encode()).hexdigest()
    publish.require(
        not active and len(starts) == 5087
        and inventory == "6aca7d417dc71af38857fcb012df16bad22f64435b8be4353ee20f44fa228fcb",
        "Canonical test identity inventory differs from the recovered original",
    )

    trace = [json.loads(row) for row in archive.read("canonical-trace.jsonl").splitlines()]
    completed = [row for row in trace if row["event"] == "validation_child_completed"]
    publish.require(
        tuple(row["step"] for row in completed) == GATES
        and all(row["return_code"] == 0 for row in completed)
        and [row["gates"] for row in trace if row["event"] == "validator_final_summary"] == [10],
        "Original canonical gate sequence is incomplete or duplicated",
    )
    return inventory


def verify_exit_state(archive):
    state = json.loads(archive.read("container-state.json"))
    publish.require(
        state["Status"] == "exited" and state["ExitCode"] == 0
        and state["OOMKilled"] is False and state["Pid"] == 0,
        "Original canonical container exit or OOM receipt did not pass",
    )
    return state


def main(root):
    run = publish.api(f"{REPO}/actions/runs/{RUN}")
    job = publish.api(f"{REPO}/actions/jobs/{JOB}")
    artifact = publish.api(f"{REPO}/actions/artifacts/{ARTIFACT}")
    publish.require(
        run["workflow_id"] == 394862998
        and run["path"] == ".github/workflows/canonical-release-recovery.yml"
        and run["event"] == "pull_request"
        and run["head_sha"] == HEAD
        and run["run_attempt"] == 1
        and run["conclusion"] == "success",
        "Wrong canonical run",
    )
    publish.require(
        job["run_id"] == RUN and job["run_attempt"] == 1 and job["head_sha"] == HEAD
        and job["name"] == "canonical-release" and job["conclusion"] == "success",
        "Wrong canonical job",
    )
    publish.require(
        not artifact["expired"] and artifact["name"] == "canonical-release-2g-python314"
        and artifact["workflow_run"]["id"] == RUN and artifact["workflow_run"]["head_sha"] == HEAD
        and artifact["digest"] == f"sha256:{DIGEST}",
        "Wrong or expired canonical artifact",
    )
    path = root / "canonical.zip"
    log = root / "canonical-job.log"
    publish.download(f"{REPO}/actions/artifacts/{ARTIFACT}/zip", path)
    publish.download(f"{REPO}/actions/jobs/{JOB}/logs", log)
    publish.require(
        publish.digest(path) == DIGEST and path.stat().st_size == artifact["size_in_bytes"],
        "Original artifact bytes differ",
    )
    result = publish.verify_canonical(
        path, {"candidate": HEAD, "tree": TREE, "canonical_tests": 5087,
               "canonical_entries": 954, "python_version": "3.14.3"},
    )
    publish.require(RESOURCE_ARGS in log.read_bytes(), "Original job resource invocation missing")
    with zipfile.ZipFile(path) as archive:
        state = verify_exit_state(archive)
        inventory = verify_inventory(archive)
    events = result["final_memory"]["cgroup_memory_events"]
    publish.require(
        0 < result["kernel_peak"] <= 2147483648
        and events["oom"] == events["oom_kill"] == 0
        and result["process_cleanup"]["validator_reaped"] is True,
        "Canonical kernel, process, or container records did not pass",
    )
    receipt = {
        "candidate": HEAD, "tree": TREE, "run": RUN, "job": JOB, "artifact": ARTIFACT,
        "artifact_sha256": DIGEST, "job_log_sha256": publish.digest(log),
        "expires_at": artifact["expires_at"], "tests": 5087, "gates": 10,
        "inventory_sha256": inventory, "memory_max": result["cgroup_limit"],
        "kernel_peak": result["kernel_peak"], "memory_events": events, "container_state": state,
        "cpu_and_swap_invocation": RESOURCE_ARGS.decode(),
        "cpu_and_swap_kernel_fields": {
            key: result["final_memory"].get(key) for key in ("cpu.max", "memory.swap.max")
        },
    }
    publish.write_json(root / "receipt.json", receipt)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    try:
        main(root)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, (RuntimeError, KeyError)) else type(exc).__name__
        print("::error title=DTOS canonical evidence readback::" + reason)
        publish.write_json(root / "receipt.json", {"passed": False, "reason": reason})
        raise
