"""Admit the owner's execution-location exception for the pinned build only."""

import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

IDENTITY = {
    "repository": "Richarddavis47/dtos",
    "actor": "Richarddavis47",
    "pr": 459,
    "source_branch": "feat/v1.22.154-phase-8d",
    "branch": "feat/v1.22.154-phase-8d",
    "publisher_ref": "refs/heads/release/2369-actions-publisher",
    "build": 2369,
    "version": "1.22.154",
    "candidate": "fff1623d450c7c820aff35d0010974e6cd7dbd48",
    "tree": "b567566906e67b1ed0d0fa8b3119fc0843aeb414",
    "baseline": "9b552ef8969ab43379f795087f26ec1cafed8f1a",
    "baseline_tree": "dee529236d2f172389cd34f7353cfed3af0250db",
    "prior_immutable_tag": "v1.22.153",
    "canonical_tests": 5189,
    "canonical_entries": 957,
    "independent_canonical_entries": 957,
    "python_version": "3.14.3",
    "product_tests": 1110,
    "canonical_exception": "owner-authorized-independent-hosted-2369",
}
PRIMARY = (52886878942, 163729123308, "canonical-release", IDENTITY["candidate"], 18300683107)
SECOND = (52900564224, 163774064082, "canonical-independent", "d461f80dfdec7bd956614f23299f491ff45ddf47")
INVENTORY = "afb2cd5887701b0d2895b44a17030337470c360088456b5a8f246ab3a96a3b1d"
PRIMARY_DIGEST = "06e46944510a01d8be976342cae5c79bedbe322aab1a38fd9717025d10d6b5bd"
SEALED_PLAN = "bb41ff3fef94a81c5635007f345f82d26d27af0bc0a2080521099cd0a07ae5a2"
GATES = (
    "Committed whitespace", "Working-tree whitespace", "Staged whitespace",
    "Python compilation", "Ruff", "Dependency integrity", "Unit and regression tests",
    "Route and OpenAPI validation", "Tracked HTTP smoke validation", "Process cleanup",
)
GROUPS = {
    "runtime": {
        "preflight": "local-preflight",
        "restoration-unused": "restoration-unused",
        "actuals-restoration": "local-restoration-unused",
        "resident-refresh": "local-resident-refresh",
    },
    "source-preservation": {"source-preservation": "source-preservation"},
    "focused": {
        "focused-exact": "focused-exact", "capital": "local-capital-capture",
        "feature": "feature", "partner-history": "partner-history", "team-need": "team-need",
        "protections": "protections", "fixture-isolation": "fixture-isolation",
        "harness-contract-exact": "harness-contract-exact", "data-focus-exact": "data-focus-exact",
    },
}
VISUAL_RECOVERY = {
    "images": (52886873709, 18297813617, "eedc624f548b8f1641812eb2868ea82675ca5fd0dfddcaf890a3c94d3ea62796"),
    "extra": (52886873727, 18298201130, "3b7a6df2fc0e6708a8771f0f1e8cda698154e416392b143fde1bab353fa0ce28"),
}
RUNS = {52886878942, 52886878859, 52886878921, 52886878894}


def check(condition, reason):
    if not condition:
        raise RuntimeError("Build 2369 execution exception: " + reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def seal(plan):
    return sha(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode())


def authorized(plan):
    check(all(plan.get(key) == value for key, value in IDENTITY.items()), "wrong source, version, actor or ref")
    check({run["id"] for run in plan["runs"]} == RUNS and len(plan["runs"]) == 4, "wrong original hosted runs")
    check(seal(plan) == SEALED_PLAN, "unsealed plan or modified evidence")
    return True


def census(archive):
    events = (json.loads(line) for line in archive.read("tests.jsonl").splitlines())
    active, started = set(), []
    for event in events:
        key = event["pid"], event["test"]
        if event["event"] == "start":
            check(key not in active, "concurrent repeat of the same test")
            active.add(key)
            started.append(key[1])
        else:
            check(event["event"] == "stop" and key in active, "test failed or stop lacks a start")
            active.remove(key)
    check(not active and len(started) == IDENTITY["canonical_tests"], "canonical census incomplete")
    inventory = sha(json.dumps(sorted(started)).encode())
    check(inventory == INVENTORY, "canonical test census differs from the original")
    trace = [json.loads(line) for line in archive.read("canonical-trace.jsonl").splitlines()]
    steps = [row for row in trace if row["event"] == "validation_child_completed"]
    check(tuple(row["step"] for row in steps) == GATES and all(row["return_code"] == 0 for row in steps)
          and [row["gates"] for row in trace if row["event"] == "validator_final_summary"] == [10], "canonical gates incomplete")
    return inventory


def resources(sample):
    quota, period = map(int, sample["cpu.max"].split())
    events = dict(row.split() for row in sample["memory.events"].splitlines())
    check(sample["memory.max"] == "2147483648" and
          sample["memory.swap.max"] == sample["memory.swap.current"] == "0" and
          quota == 2 * period and period > 0 and
          0 < int(sample["memory.peak"]) <= 2147483648 and
          events["oom"] == events["oom_kill"] == "0", "kernel limits, peak or OOM")


def distinct(primary, second):
    for key in ("boot", "runner", "run", "job_id", "artifact", "sha256", "workflow"):
        check(primary[key] and second[key] and primary[key] != second[key], "reused " + key)
    for key in ("inventory", "dependencies", "environment", "source", "tree"):
        check(primary[key] and primary[key] == second[key], "incompatible " + key)


def inspect_canonical(plan, path, info, run_identity, root):
    from tools.release import publish
    run_id, job_id, name, workflow_head = run_identity[:4]
    primary = run_id == PRIMARY[0]
    repo = "repos/" + plan["repository"]
    run = publish.api(f"{repo}/actions/runs/{run_id}")
    job = publish.api(f"{repo}/actions/jobs/{job_id}")
    artifact = publish.api(f"{repo}/actions/artifacts/{info['id']}")
    workflow = "canonical-release-recovery" if primary else "2369-independent"
    attempt = info.get("attempt", 1)
    check(run["id"] == run_id == job["run_id"] == artifact["workflow_run"]["id"] == info["run"]
          and run["head_sha"] == job["head_sha"] == artifact["workflow_run"]["head_sha"] == workflow_head
          and run["head_repository"]["full_name"] == plan["repository"]
          and run["head_branch"] == (plan["source_branch"] if primary else "release/2369-validation")
          and run["event"] == ("pull_request" if primary else "push")
          and run["path"] == f".github/workflows/{workflow}.yml"
          and job["id"] == job_id and job["name"] == name and "ubuntu-24.04" in job["labels"]
          and run["run_attempt"] == job["run_attempt"] == attempt
          and run["status"] == job["status"] == "completed"
          and run["conclusion"] == job["conclusion"] == "success"
          and artifact["id"] == info["id"] and not artifact["expired"]
          and artifact["name"] == info["name"] == ("canonical-release-2g-python314" if primary else "independent-2369-2g-python314")
          and artifact["size_in_bytes"] == info["bytes"]
          and artifact["digest"] == "sha256:" + info["sha256"], "canonical GitHub identity")
    check(not primary or (info["id"] == PRIMARY[4] and info["sha256"] == PRIMARY_DIGEST), "primary original replaced")
    if not primary:
        publish.download(f"{repo}/actions/artifacts/{info['id']}/zip", path)
    check(path.stat().st_size == info["bytes"] and publish.digest(path) == info["sha256"], "canonical bytes mismatch")
    result = publish.verify_canonical(path, plan if primary else plan | {"canonical_entries": plan["independent_canonical_entries"]})
    with zipfile.ZipFile(path) as archive:
        state = json.loads(archive.read("container-state.json"))
        check(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"] and state["Pid"] == 0,
              "canonical container did not exit cleanly")
        k = json.loads(archive.read("kernel.json"))
        check(k["location"] == "github-hosted" and k["run"] == str(run_id) and k["job"] == name
              and k["attempt"] == str(attempt) and k["group"].startswith("0::")
              and re.fullmatch(r"[0-9a-f]{64}", k["boot"]) and k["samples"] > 0
              and k["started"] < k["finished"] and not k["remaining"] and "failure" not in k
              and {"python", "node", "chromium"} <= k["members"].keys()
              and (primary or k["workflow_sha"] == workflow_head), "canonical child process receipt")
        resources(k["before"])
        resources(k["after"])
        check(result["process_cleanup"]["validator_reaped"] is True, "validator cleanup missing")
        if not primary:
            cleanup = json.loads(archive.read("container-cleanup.json"))
            check(cleanup["container_absent_after"] is True and cleanup["run"] == str(run_id)
                  and cleanup["attempt"] == str(attempt) and re.fullmatch(r"[0-9a-f]{64}", cleanup["container"]),
                  "independent container cleanup missing")
        else:
            check(any(step["name"] == "Retire owned container" and step["conclusion"] == "success"
                      for step in job["steps"]), "primary container cleanup step missing")
        receipt = dict(k, runner=job["runner_name"], job_id=job_id, artifact=info["id"], sha256=info["sha256"],
                       workflow=workflow, inventory=census(archive), dependencies=sha(archive.read("dependencies.txt")),
                       environment=sha(archive.read("environment.txt")), image=archive.read("image-id.txt").decode().strip(),
                       source=result["head"], tree=result["tree"], peak=result["kernel_peak"],
                       elapsed_seconds=result["elapsed_seconds"])
    check(re.fullmatch(r"sha256:[0-9a-f]{64}", receipt["image"]), "unidentified image")
    log = root / f"{job_id}.log"
    publish.download(f"{repo}/actions/jobs/{job_id}/logs", log)
    raw = log.read_bytes()
    check(b"--memory 2g --memory-swap 2g --cpus 2 --network none" in raw and
          b"tools.validation.validate_release" in raw and not publish.TOKEN.search(raw), "canonical original job log")
    file = "canonical-original-job-log.zip" if primary else "independent-job-log.zip"
    publish.make_zip(path.parent / file, {"canonical-job.log": raw})
    return receipt


def pair(plan, assets, root):
    check(authorized(plan), "authorization missing")
    a, = [record for record in plan["artifacts"] if record["file"] == "canonical-original.zip"]
    primary = inspect_canonical(plan, assets / "canonical-original.zip", a, PRIMARY, root)
    second = inspect_canonical(plan, assets / "canonical-independent-original.zip", plan["independent"], SECOND, root)
    distinct(primary, second)
    return {
        "authorization": IDENTITY["canonical_exception"], "canonical_execution_count": 2,
        "local_canonical_executed": False, "primary": primary, "independent": second,
    }


def verify_supplemental_container(receipt, state, limits, info, container):
    check(receipt["source"] == IDENTITY["candidate"] and receipt["tree"] == IDENTITY["tree"]
          and receipt["location"] == "github-hosted" and receipt["repository"] == IDENTITY["repository"]
          and receipt["run"] == info["run"] and receipt["attempt"] == info["attempt"]
          and receipt["job"] == "supplement" and receipt["workflow_commit"] == info["workflow_commit"]
          and receipt["started"] < receipt["finished"] and receipt["cgroup"].startswith("0::")
          and receipt["passed"] is True and receipt["exit_code"] == 0 and not receipt["remaining"]
          and receipt["members"] and re.fullmatch(r"[0-9a-f]{64}", container.strip()), "supplemental custody or cleanup")
    check(state["ExitCode"] == 0 and state["Pid"] == 0 and not state["OOMKilled"] and
          not state["Running"] and not state["Error"] and
          limits.split() == ["2147483648", "2147483648", "2000000000", "none"], "supplemental container state")
    resources(receipt["before"])
    resources(receipt["after"])


def supplement_destination(included, relative):
    if included == "partner-history" and relative.startswith("restoration/"):
        return "trade-back/" + relative.removeprefix("restoration/")
    return included + "/" + relative


def inspect_supplements(plan, recovery):
    from tools.release import publish
    declared = plan["hosted_supplements"]
    check(set(declared) == set(GROUPS), "missing supplemental execution")
    seen, records = RUNS | {SECOND[0]}, {}
    repo = "repos/" + plan["repository"]
    with zipfile.ZipFile(recovery) as package:
        for group, entries in GROUPS.items():
            info = declared[group]
            run_id, job_id, artifact_id = (info[k] for k in ("run", "job_id", "artifact"))
            check(run_id not in seen, "duplicate supplemental execution")
            seen.add(run_id)
            suffix = "" if group == "runtime" else "-final"
            name = f"2369-{group}{suffix}"
            run = publish.api(f"{repo}/actions/runs/{run_id}")
            job = publish.api(f"{repo}/actions/jobs/{job_id}")
            meta = publish.api(f"{repo}/actions/artifacts/{artifact_id}")
            check(run["head_sha"] == job["head_sha"] == meta["workflow_run"]["head_sha"] == info["workflow_commit"]
                  and run["id"] == job["run_id"] == meta["workflow_run"]["id"] == run_id
                  and run["head_repository"]["full_name"] == plan["repository"]
                  and run["head_branch"] == "release/2369-validation" and run["event"] == "push"
                  and run["path"] == f".github/workflows/{name}.yml"
                  and run["run_attempt"] == info["attempt"] == job["run_attempt"]
                  and run["status"] == job["status"] == "completed"
                  and run["conclusion"] == job["conclusion"] == "success"
                  and job["id"] == job_id and job["name"] == "supplement" and "ubuntu-24.04" in job["labels"]
                  and meta["id"] == artifact_id and meta["name"] == name and not meta["expired"]
                  and meta["digest"] == "sha256:" + info["sha256"], "supplemental GitHub source identity")
            original = recovery.parent / f"hosted-{group}-original.zip"
            publish.download(f"{repo}/actions/artifacts/{artifact_id}/zip", original)
            check(original.stat().st_size == meta["size_in_bytes"] and publish.digest(original) == info["sha256"],
                  "supplemental original archive bytes")
            publish.verify_zip(original)
            with zipfile.ZipFile(original) as archive:
                if group == "source-preservation":
                    paths = json.loads(archive.read("source-diff.json"))
                    check(paths and not any(name.startswith((".github/", "tools/release/", "tools/validation/")) for name in paths),
                          "application validation harness changed")
                for produced, included in entries.items():
                    prefix = produced + "/"
                    def read(relative):
                        return archive.read(prefix + relative)
                    members = [n for n in archive.namelist() if n.startswith(prefix) and not n.endswith("/")]
                    check(members and all(
                        package.read(supplement_destination(included, n[len(prefix):])) == archive.read(n) for n in members
                    ), "supplemental members changed in recovery archive")
                    receipt = json.loads(read("resource.json"))
                    verify_supplemental_container(receipt, json.loads(read("container-state.json")),
                                                  read("container-limits.txt").decode(), info,
                                                  read("removed-container.txt").decode())
                    record = dict(run=run_id, job_id=job_id, artifact=artifact_id,
                                  workflow_commit=info["workflow_commit"], sha256=info["sha256"],
                                  location="github-hosted", peak=int(receipt["after"]["memory.peak"]))
                    if group != "runtime":
                        result = json.loads(read("result.json"))
                        expected = Counter(x.removeprefix("tests.") for x in json.loads(read("inventory.json")))
                        events = [json.loads(x) for x in read("tests.jsonl").splitlines()]
                        actual = [Counter(x["test"] for x in events if x["event"] == event) for event in ("start", "stop")]
                        check(result["passed"] is True and result["commit"] == plan["candidate"]
                              and result["tree"] == plan["tree"] and result["dirty"] == []
                              and sum(expected.values()) == result["tests"] > 0 and actual == [expected, expected]
                              and result["errors"] == result["failures"] == result["skipped"] == 0
                              and all(e["event"] in ("start", "stop") for e in events), "supplemental execution incomplete")
                        if produced == "harness-contract-exact":
                            check(result["tests"] == 4 and
                                  all("test_canonical_harness_lifecycle." in key for key in expected),
                                  "harness contract suite changed")
                        record["tests"] = result["tests"]
                    records[included] = record
    return records


def visual_origins(plan, path, primary, root):
    """Validate every manually reviewed standing image against its original run."""
    from tools.release import publish
    repo = "repos/" + plan["repository"]
    other = {}
    for tag, (run, aid, digest) in VISUAL_RECOVERY.items():
        entry = publish.api(f"{repo}/actions/artifacts/{aid}")
        check(entry["workflow_run"]["id"] == run and entry["digest"] == "sha256:" + digest and
              entry["workflow_run"]["head_sha"] == "cb821e37ef0ded8c9015a598ef3e755f676c690c",
              "standing image archive identity")
        file = root / f"visual-{tag}-original.zip"
        publish.download(f"{repo}/actions/artifacts/{aid}/zip", file)
        check(file.stat().st_size == entry["size_in_bytes"] and publish.digest(file) == digest,
              "standing original image archive bytes")
        publish.verify_zip(file)
        other[tag] = file

    with zipfile.ZipFile(path) as package, zipfile.ZipFile(primary) as canonical,             zipfile.ZipFile(other["images"]) as images, zipfile.ZipFile(other["extra"]) as extra:
        originals = {"hosted": canonical, "images": images, "extra": extra}
        rows = list(csv.DictReader(io.StringIO(package.read("phase-8d/standing-visuals.csv").decode())))
        decision = json.loads(package.read("customer-acceptance/evidence.json"))
        expected = {Path(row["image"]["path"]).name for row in decision["screenshots"]}
        check(len(rows) == len(expected) == 76 and {row["name"] for row in rows} == expected,
              "standing review inventory missing or duplicated")
        for row in rows:
            name = row["name"]
            prefix = "customer-experience/" if row["source"] == "hosted" else ""
            original = originals[row["source"]]
            raw = original.read(prefix + name)
            record = original.read(prefix + name.removesuffix(".png") + ".json")
            check(sha(raw) == row["current_sha256"] and raw == package.read("customer-acceptance/" + name)
                  and record == package.read("customer-acceptance/" + name.removesuffix(".png") + ".json")
                  and json.loads(record)["no_overflow"] is True, "reviewed image or browser geometry changed")


def recovered_preparation(plan, run, expected, current):
    """Carry the original pre-merge certificate through the checkout-only repair."""
    from datetime import datetime
    from tools.release import publish

    prepared = "5db662ebc9e64dfffb95f5cd83cc19a04c1c999e"
    merge = "329c6a5e5e6a792543197c45f49baa4ea53a9347"
    allowed_paths = {
        ".github/workflows/canonical-release-recovery.yml",
        ".github/release-plans/2369-draft-rehash.json",
        "tools/release/publish.py",
        "tools/release/guard_2369.py",
        "tests/test_publisher_2369.py",
    }
    check(authorized(plan) and run["id"] == 52911058767 and run["head_sha"] == prepared
          and run["head_branch"] == "release/2369-actions-publisher"
          and run["actor"]["login"] == IDENTITY["actor"], "unrecognized prior preparation")
    repo = "repos/" + IDENTITY["repository"]
    commit = publish.api(f"{repo}/git/commits/{current}")
    check(commit["sha"] == current and [parent["sha"] for parent in commit["parents"]] == [prepared],
          "publisher is not the direct checkout recovery successor")
    comparison = publish.api(f"{repo}/compare/{prepared}...{current}")
    check(comparison["status"] == "ahead" and comparison["ahead_by"] == 1
          and comparison["behind_by"] == 0
          and {file["filename"] for file in comparison["files"]} == allowed_paths,
          "checkout repair changed sealed inputs or unapproved tooling")

    receipt_raw = Path(".github/release-plans/2369-draft-rehash.json").read_bytes()
    check(sha(receipt_raw) == "f82562de7a9dcb8461c6fef56c4b34f72eafaeef6249d6b6ab7dddcf8b2e55d5",
          "pre-merge remote readback receipt changed")
    receipt = json.loads(receipt_raw)
    pr = publish.api(repo + "/pulls/459")
    check(pr["merged"] and pr["merge_commit_sha"] == merge and pr["head"]["sha"] == IDENTITY["candidate"]
          and publish.api(repo + "/git/ref/heads/main")["object"]["sha"] == merge
          and datetime.fromisoformat(receipt["verified_at"]) < datetime.fromisoformat(pr["merged_at"].replace("Z", "+00:00")),
          "pre-merge custody or released source mismatch")
    check(receipt["stage"] == "prepare" and receipt["draft"] is True and receipt["publisher"] == prepared
          and receipt["run"] == run["id"] and receipt["release_id"] == plan["draft_id"]
          and receipt["candidate"] == plan["candidate"] and receipt["tree"] == plan["tree"]
          and receipt["main"] == plan["baseline"]
          and {r["name"]: (r["bytes"], r["sha256"]) for r in receipt["attachments"]} == expected,
          "pre-merge draft readback differs from final attachments")
    return prepared
