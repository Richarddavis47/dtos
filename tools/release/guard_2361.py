"""Single-source, build 2361 only. Keep the normal local route for other releases."""
import hashlib
import json
import re
import zipfile


IDENTITY = {
    "repository": "Richarddavis47/dtos",
    "actor": "Richarddavis47",
    "pr": 451,
    "source_branch": "feat/trade-efficiency-2361",
    "branch": "feat/trade-efficiency-2361",
    "publisher_ref": "refs/heads/release/2361-actions-publisher",
    "build": 2361,
    "version": "1.22.146",
    "candidate": "b717a4cd7c40e667306d8e95d353fce49a022a80",
    "tree": "39f2a3f243f85b78fe97834b4993581c677317c3",
    "baseline": "1e1a1862e0d35551df16eccabd0028a27df8325f",
    "baseline_tree": "1c9016e13f802752065fc57b5eca32eb21276730",
    "prior_immutable_tag": "v1.22.145",
    "canonical_tests": 5120,
    "canonical_exception": "owner-authorized-independent-hosted-2361"
}
RUNS = [
    {
        "id": 51195108380,
        "jobs": [
            "canonical-release"
        ],
        "name": "Canonical release recovery",
        "path": ".github/workflows/canonical-release-recovery.yml"
    },
    {
        "id": 51195108409,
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
        "id": 51195108447,
        "jobs": [
            "tooling (ubuntu-24.04)",
            "tooling (windows-latest)"
        ],
        "name": "Validation tooling",
        "path": ".github/workflows/validation-tooling.yml"
    },
    {
        "id": 51195108371,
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
EFFICIENCY_TESTS = [
    "test_conditional_cost_is_not_a_prediction",
    "test_custom_cost_and_preferences",
    "test_durable_terms_are_bounded_and_source_scoped",
    "test_equal_prices_do_not_reassign_owner",
    "test_expensive_improvement_and_partner_incentive",
    "test_identical_spend_with_different_partners",
    "test_invalid_and_missing_components",
    "test_keep_the_first_if_fourth_works",
    "test_no_price_penalty_for_equal_cost_safer_cover",
    "test_preferred_package_and_separate_facts",
    "test_protect_insurance_on_either_side",
    "test_qualified_terms_across_saved_sessions",
    "test_real_two_sided_comparison",
    "test_regrouping_a_preferred_variant_keeps_results_serializable",
    "test_relevant_premium_and_no_invented_cover",
    "test_scenario_terms_respect_origin_and_legacy_absence",
    "test_scope_and_stale_evidence",
    "test_timing_choice_keeps_exact_original",
    "test_timing_replacement_must_earn_premium",
    "test_timing_tradeoff_retained",
    "test_unavailable_and_missing_are_not_zero"
]
ORIGINAL = "6aca7d417dc71af38857fcb012df16bad22f64435b8be4353ee20f44fa228fcb"
SEAL = "947799e117c96417ec90862c6cf35ed1eae580f41f8b6ba6b05bb6e9ead5e011"
PRIMARY = (51195108380, 158123957714, "canonical-release", IDENTITY["candidate"])
SECOND = (51195116075, 158123784259, "canonical-independent", "09f9ab5345c7bcc331ad2dfe64d94c00cb2ddb7a")


def check(ok, label):
    if not ok:
        raise RuntimeError("2361 verification failed: " + label)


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
    old, new, efficiency = [], [], []
    for name in sorted(inventory):
        clean = name.removeprefix("tests.")
        if clean.startswith("test_trade_franchise.FranchiseTests."):
            new.append(clean.split(".")[-1])
        elif clean.startswith("test_trade_efficiency.PackageEfficiencyTests."):
            efficiency.append(clean)
        else:
            old.append(name)
    check(efficiency == ["test_trade_efficiency.PackageEfficiencyTests." + n for n in EFFICIENCY_TESTS],
          "package efficiency discovery identity")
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
    workflow = "canonical-release-recovery" if primary else "2361-independent"
    check(run["id"] == run_id == job["run_id"] == record["run"] == art["workflow_run"]["id"]
          and run["event"] == ("pull_request" if primary else "push")
          and run["path"] == f".github/workflows/{workflow}.yml"
          and run["head_branch"] == (IDENTITY["source_branch"] if primary else "release/2361-validation")
          and run["head_repository"]["full_name"] == IDENTITY["repository"]
          and job["id"] == job_id and job["name"] == name and "ubuntu-24.04" in job["labels"]
          and job["run_attempt"] == run["run_attempt"] == 1
          and run["head_sha"] == job["head_sha"] == art["workflow_run"]["head_sha"] == head
          and run["status"] == job["status"] == "completed"
          and run["conclusion"] == job["conclusion"] == "success"
          and not art["expired"] and art["id"] == record["id"]
          and art["name"] == record["name"] == ("canonical-release-2g-python314" if primary else "independent-2361-2g-python314")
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
