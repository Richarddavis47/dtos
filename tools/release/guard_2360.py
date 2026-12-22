"""Single-source, build 2360 only. Keep the normal local route for other releases."""
import hashlib
import json
import re
import zipfile


IDENTITY = {
    "repository": "Richarddavis47/dtos",
    "actor": "Richarddavis47",
    "pr": 450,
    "source_branch": "feature/2360-franchise-protection",
    "branch": "feature/2360-franchise-protection",
    "publisher_ref": "refs/heads/release/2360-actions-publisher",
    "build": 2360,
    "version": "1.22.145",
    "candidate": "e1e171f12427dae0cb4993f97042b7ca247b79a1",
    "tree": "1c9016e13f802752065fc57b5eca32eb21276730",
    "baseline": "f5fd21991ff86d79a5f3c4c182f1b8aebe594e10",
    "baseline_tree": "77d11456501fc72f23019b1fad54afdd034a807f",
    "prior_immutable_tag": "v1.22.144",
    "canonical_tests": 5099,
    "canonical_exception": "owner-authorized-independent-hosted-2360"
}
RUNS = [
    {
        "id": 51011105705,
        "jobs": [
            "canonical-release"
        ],
        "name": "Canonical release recovery",
        "path": ".github/workflows/canonical-release-recovery.yml"
    },
    {
        "id": 51011105367,
        "jobs": [
            "product-browser",
            "my-team-browser",
            "beginner-navigation",
            "public-welcome-browser",
            "historical-trade-timeline",
            "projection-display-cross-version",
            "resident-refresh-memory"
        ],
        "name": "Product browser journeys",
        "path": ".github/workflows/product-browser.yml"
    },
    {
        "id": 51011105139,
        "jobs": [
            "tooling (ubuntu-24.04)",
            "tooling (windows-latest)"
        ],
        "name": "Validation tooling",
        "path": ".github/workflows/validation-tooling.yml"
    },
    {
        "id": 51011105099,
        "jobs": [
            "cgroup-lifecycle (ordinary)",
            "cgroup-lifecycle (archive-warmed)",
            "cgroup-lifecycle (combined-read)"
        ],
        "name": "Linux Asset Market lifecycle",
        "path": ".github/workflows/linux-market-lifecycle.yml"
    }
]
NEW_TESTS = [
    "test_benefit_exceeds_counterfactual_loss",
    "test_successor_quality_against_real_internal_options",
    "test_sale_without_cover",
    "test_both_paths_guarded",
    "test_premium_rebuild_and_successor",
    "test_distant_capital_and_championship_cost",
    "test_conditional_coverage_compares_one_week_once",
    "test_secondary_order_and_partner_limit",
    "test_real_trade_sale_and_holdouts",
    "test_historical_weekly_cost_and_late_pick",
    "test_conditional_bench_and_no_proven_starter",
    "test_actual_matchup_and_no_opponent"
]
ORIGINAL = "6aca7d417dc71af38857fcb012df16bad22f64435b8be4353ee20f44fa228fcb"
SEAL = "8887b24c3f6d25b1d7c1789f8363ccd70ca6a7c375b05ac86bea771aead9c127"
PRIMARY = (51011105705, 157487582557, "canonical-release", IDENTITY["candidate"])
SECOND = (51011108672, 157487382773, "canonical-independent", "04fb5bf8d61b5d6a82084922fdf4dc844be3f28f")


def check(ok, label):
    if not ok:
        raise RuntimeError("2360 verification failed: " + label)


def seal(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def authorized(plan):
    if plan.get("canonical_exception") != IDENTITY["canonical_exception"]:
        return False
    check(all(plan.get(k) == v for k, v in IDENTITY.items()) and plan["runs"] == RUNS,
          "wrong source, ref, build or required checks")
    check(seal(plan) == SEAL, "unrecognized plan or archive")
    return True


def census(rows, trace):
    from tools.release.verify_2359_hosted import GATES
    pending, inventory = set(), []
    for row in rows:
        key = row["pid"], row["test"]
        if row["event"] == "start":
            check(key not in pending, "duplicate test")
            pending.add(key)
            inventory.append(row["test"])
        else:
            check(row["event"] == "stop" and key in pending, "missing or failed test")
            pending.remove(key)
    check(not pending and len(inventory) == IDENTITY["canonical_tests"], "incomplete population")
    old, new = [], []
    for name in sorted(inventory):
        clean = name.removeprefix("tests.")
        if clean.startswith("test_trade_franchise.FranchiseTests."):
            new.append(clean.split(".")[-1])
        else:
            old.append(name)
    check(sorted(NEW_TESTS) == new and hashlib.sha256(json.dumps(old).encode()).hexdigest() == ORIGINAL,
          "new or preserved discovery identity")
    finished = [r for r in trace if r["event"] == "validation_child_completed"]
    check(tuple(r["step"] for r in finished) == GATES and all(r["return_code"] == 0 for r in finished)
          and [r["gates"] for r in trace if r["event"] == "validator_final_summary"] == [10], "ten gates")
    return hashlib.sha256(json.dumps(sorted(inventory)).encode()).hexdigest()


def kernel(k, identity):
    run, _, name, head = identity
    check(k["location"] == "github-hosted" and k["run"] == str(run) and k["job"] == name
          and k["attempt"] == "1" and k["group"].startswith("0::")
          and re.fullmatch("[a-f0-9]{64}", k["boot"]) and k["samples"] > 0
          and k["started"] < k["finished"] and not k["remaining"] and "failure" not in k
          and {"python", "node", "chromium"} <= k["members"].keys()
          and all(v.isdigit() and int(v) > 0 for v in k["members"].values())
          and (identity == PRIMARY or k["workflow_sha"] == head), "origin or child membership")
    for row in (k["before"], k["after"]):
        events = dict(x.split() for x in row["memory.events"].splitlines())
        quota, period = map(int, row["cpu.max"].split())
        check(row["memory.max"] == "2147483648" and row["memory.swap.max"] == row["memory.swap.current"] == "0"
              and quota == 2 * period and period > 0 and 0 < int(row["memory.peak"]) <= 2147483648
              and events["oom"] == events["oom_kill"] == "0", "kernel limits, peak or OOM")


def distinct(a, b):
    for field in ("boot", "runner", "job_id", "run", "sha256", "artifact", "job", "workflow"):
        check(a.get(field) and b.get(field) and a[field] != b[field], "reused " + field)
    for field in ("inventory", "dependencies", "source", "tree"):
        check(a.get(field) and a[field] == b.get(field), "incompatible " + field)


def inspect(plan, assets, identity, record):
    from tools.release import publish as p
    from tools.release.verify_2359_hosted import RESOURCE_ARGS, verify_exit_state
    repo = "repos/" + IDENTITY["repository"]
    primary = identity == PRIMARY
    run_id, job_id, name, head = identity
    run = p.api(repo + "/actions/runs/" + str(run_id))
    job = p.api(repo + "/actions/jobs/" + str(job_id))
    art = p.api(repo + "/actions/artifacts/" + str(record["id"]))
    workflow = "canonical-release-recovery" if primary else "2360-independent"
    check(run["id"] == run_id == job["run_id"] == record["run"] == art["workflow_run"]["id"]
          and run["event"] == ("pull_request" if primary else "push")
          and run["path"] == f".github/workflows/{workflow}.yml"
          and run["head_branch"] == (IDENTITY["source_branch"] if primary else "release/2360-validation")
          and run["head_repository"]["full_name"] == IDENTITY["repository"]
          and job["id"] == job_id and job["name"] == name and "ubuntu-24.04" in job["labels"]
          and job["run_attempt"] == run["run_attempt"] == 1
          and run["head_sha"] == job["head_sha"] == art["workflow_run"]["head_sha"] == head
          and run["status"] == job["status"] == "completed"
          and run["conclusion"] == job["conclusion"] == "success"
          and not art["expired"] and art["id"] == record["id"]
          and art["name"] == record["name"] == ("canonical-release-2g-python314" if primary else "independent-2360-2g-python314")
          and art["digest"] == "sha256:" + record["sha256"], "workflow, source or artifact")
    path = assets / ("canonical-original.zip" if primary else "canonical-independent-original.zip")
    if not primary:
        p.download(repo + f"/actions/artifacts/{art['id']}/zip", path)
    check(path.stat().st_size == art["size_in_bytes"] == record["bytes"]
          and p.digest(path) == record["sha256"], "original archive integrity")
    result = p.verify_canonical(path, plan)
    events = result["final_memory"]["cgroup_memory_events"]
    check(result["process_cleanup"]["validator_reaped"] is True
          and result["final_memory"]["cgroup_limit_bytes"] == 2147483648
          and events["oom_kill"] == events["oom"] == 0
          and 0 < result["kernel_peak"] <= 2147483648, "cleanup and resource accounting")
    with zipfile.ZipFile(path) as archive:
        def rows(n):
            return [json.loads(line) for line in archive.read(n).splitlines()]
        verify_exit_state(archive)
        inventory = census(rows("tests.jsonl"), rows("canonical-trace.jsonl"))
        k = json.loads(archive.read("kernel.json"))
        kernel(k, identity)
        image = archive.read("image-id.txt").decode().strip()
        check(re.fullmatch(r"sha256:[a-f0-9]{64}", image), "image identity")
        deps = hashlib.sha256(archive.read("dependencies.txt")).hexdigest()
        check("python:3.14.3" in archive.read("environment.txt").decode() or
              "Python 3.14.3" in archive.read("environment.txt").decode(), "runtime identity")
    log = assets.parent / f"{job_id}.log"
    p.download(repo + f"/actions/jobs/{job_id}/logs", log)
    raw = log.read_bytes()
    check(RESOURCE_ARGS in raw and not p.TOKEN.search(raw) and b"tools.validation.validate_release" in raw,
          "canonical command and captured logs")
    p.make_zip(assets / ("canonical-original-job-log.zip" if primary else "independent-job-log.zip"),
               {"canonical-job.log": raw})
    return dict(k, runner=job["runner_name"], job_id=job_id, artifact=art["id"], sha256=record["sha256"],
                workflow=workflow, inventory=inventory, image=image, dependencies=deps, source=result["head"],
                tree=result["tree"], peak=result["kernel_peak"])


def verify_pair(plan, records, assets, visual):
    from tools.release import publish as p
    check(authorized(plan) and visual.get("passed") is True and visual["screenshots"] >= 76, "source or visual review")
    check(len(records) == 13 and {r["name"] for r in records if r["conclusion"] == "success"}
          == {name for run in RUNS for name in run["jobs"]}, "13 required jobs")
    primary, = [a for a in plan["artifacts"] if a["file"] == "canonical-original.zip"]
    a = inspect(plan, assets, PRIMARY, primary)
    b = inspect(plan, assets, SECOND, plan["independent"])
    distinct(a, b)
    second = assets / "canonical-independent-original.zip"
    for test in (p.verify_capital_test_execution, p.verify_market_roster_tests, p.verify_roster_source_scope_tests):
        test(second, plan)
    return dict(canonical_execution_count=2, local_canonical_executed=False,
                authorization=IDENTITY["canonical_exception"], primary=a, independent=b,
                public_scope="Two separate GitHub-hosted runners. Only the execution location changed for this source.")
