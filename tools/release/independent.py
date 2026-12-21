"""Additional release requirements for a pair of independent hosted executions.

The ordinary PR check set and original canonical are still verified by publish.
This policy does not ingest local results as hosted or hosted results as local.
"""
from datetime import datetime
import hashlib
import json
import re
from zipfile import ZipFile

BASE_IMAGE = "sha256:c6f0b5b3a167963de3cc7cd97fe1a5d07105c8d27f47507ab31d648b533b05c7"
GATES = ["Committed whitespace","Working-tree whitespace","Staged whitespace","Python compilation","Ruff","Dependency integrity","Unit and regression tests","Route and OpenAPI validation","Tracked HTTP smoke validation","Process cleanup"]
REQUEST = ".github/independent-request.json"
POLICY_BASE = "validation/independent/policy"
ROLES = ("primary", "secondary")
LIMIT = 2**31


def check(ok, why):
    if not ok:
        raise RuntimeError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def mode(plan):
    name = plan.get("validation_mode", "A")
    check(name in ("A", "B"), "Unknown canonical mode")
    check(("independent" in plan) == (name == "B"), "Mixed validation origins")
    return name


def authorize(plan, cfg, pr, reviews, request, policy, diagnostic):
    check(mode(plan) == "B" and pr["merged"] is True
          and pr["base"]["ref"] == POLICY_BASE and pr["merge_commit_sha"] == policy
          and pr["base"]["repo"]["full_name"] == plan["repository"]
          and pr["number"] != plan["pr"], "Independent reviewed policy required")
    # Count the latest substantive decision for each trusted reviewer.
    decisions = {}
    for review in reviews:
        if (review["commit_id"] == pr["head"]["sha"]
                and review["author_association"] in ("OWNER", "MEMBER", "COLLABORATOR")
                and review["user"].get("type") == "User"
                and review["user"]["login"] != pr["user"]["login"]
                and review["state"] != "COMMENTED"):
            decisions[review["user"]["login"]] = review["state"]
    check("APPROVED" in decisions.values() and "CHANGES_REQUESTED" not in decisions.values(),
          "Reviewed policy head required")
    check(request["policy"] == "dual-canonical-v1" and all(request[k] == plan[k] for k in
          ("candidate", "tree", "build", "version", "pr")), "Request source mismatch")
    evidence = request["local_unavailable"]
    check(evidence["reason"] in ("executor-offline", "controller-unavailable", "limit-not-enforced")
          and identity(evidence["sha256"]) and len(evidence["summary"].strip()) >= 20,
          "Missing local enforcement evidence")
    check(sha(diagnostic) == evidence["sha256"], "Local preflight receipt changed")
    observation = json.loads(diagnostic)
    check(observation["candidate"] == plan["candidate"] and observation["tree"] == plan["tree"]
          and observation["reason"] == evidence["reason"] and observation["compliant"] is False
          and observation["executor"] and observation["observed_at"] and observation["record"],
          "Insufficient local preflight evidence")


def remote(role, cfg, row, run, job, artifact, repository):
    check(run["head_repository"]["full_name"] == repository and run["id"] == row["run"]
          and run["head_sha"] == cfg["source"] and run["event"] == "push"
          and run["head_branch"] == POLICY_BASE
          and run["path"] == f".github/workflows/independent-{role}.yml"
          and run["run_attempt"] == 1 and run["status"] == "completed"
          and run["conclusion"] == "success", "Wrong or incomplete independent run")
    check(job["run_id"] == run["id"] and job["id"] == row["job"]
          and job["run_attempt"] == 1 and job["name"] == "canonical-" + role
          and job["status"] == "completed" and job["conclusion"] == "success"
          and job["runner_id"] and job["runner_name"] and "ubuntu-24.04" in job["labels"]
          and all(s["conclusion"] == "success" for s in job["steps"]) and job["steps"],
          "Missing or failed independently provisioned job")
    check(artifact["id"] == row["artifact"] and not artifact["expired"]
          and artifact["workflow_run"]["id"] == row["run"]
          and artifact["workflow_run"]["head_sha"] == cfg["source"]
          and artifact["name"] == f"canonical-{role}-{run['id']}"
          and artifact["digest"] == "sha256:" + row["sha256"], "Wrong original archive")


def verify_proof(proof, docker, result, execution):
    cleanup = result["process_cleanup"]
    check(proof["group"] == "0::/" and proof["samples"] > 1
          and proof["exit_code"] == 0 and proof["residual"] == []
          and cleanup["validator_reaped"] is True and cleanup["timeout_triggered"] is False
          and {proof["runner"], cleanup["validator_pid"]} <= set(proof["python_pids"])
          and proof["runner"] != cleanup["validator_pid"], "Missing process or cleanup proof")
    check(result["final_memory"]["cgroup_memory_events"]["oom_kill"] == 0,
          "Runner reported an OOM kill")
    for prefix in ("python", "node", "chromium"):
        check(any(k.startswith(prefix) for k in proof["members"]), "Missing process " + prefix)
    for k in ("start", "finish"):
        sample = proof[k]
        check(sample["limit"] == LIMIT and sample["swap"] == 0 and sample["period"] > 0
              and sample["cpu"] == sample["period"] * 2 and 0 < sample["peak"] <= LIMIT,
              "Invalid kernel resource boundary")
        events = sample["events"]
        check(events["oom"] == events["oom_kill"] == events.get("oom_group_kill", 0) == 0,
              "Out of memory")
    check(proof["start"]["time"] <= result["started_at"] < result["finished_at"]
          <= proof["finish"]["time"] <= execution["retired"]
          and proof["start"]["peak"] <= result["kernel_peak"] <= proof["finish"]["peak"]
          and result["final_memory"]["cgroup_limit_bytes"] == LIMIT
          and result["final_memory"]["cgroup_memory_events"]["oom"] == 0,
          "Inconsistent measurements")
    state = docker["State"]
    check(docker["limits"] == dict(Memory=LIMIT, MemorySwap=LIMIT, NanoCpus=2000000000,
          NetworkMode="none", CgroupnsMode="private") and state["Status"] == "exited"
          and state["ExitCode"] == 0 and state["OOMKilled"] is False and not state["Running"]
          and identity(docker["Id"]) and re.fullmatch("sha256:[0-9a-f]{64}", docker["Image"]),
          "Container state or controls missing")


def inventory(archive, expected, count):
    events = [json.loads(line) for line in archive.read("tests.jsonl").splitlines()]
    owners = set()
    starts = []
    active = set()
    for event in events:
        key = event["pid"], event["test"]
        if event["event"] == "start":
            check(key not in active, "Test started twice")
            owners.add(key[0])
            starts.append(key[1])
            active.add(key)
        else:
            check(event["event"] == "stop" and key in active, "Unmatched or failed test")
            active.remove(key)
    check(not active and len(starts) == count and sha(json.dumps(sorted(starts)).encode()) == expected,
          "Expected full test identity list differs")
    trace = [json.loads(line) for line in archive.read("canonical-trace.jsonl").splitlines()]
    completed = [e for e in trace if e["event"] == "validation_child_completed"]
    check([e["step"] for e in completed] == GATES and all(e["return_code"] == 0 for e in completed)
          and [e["gates"] for e in trace if e["event"] == "validator_final_summary"] == [10],
          "Ten ordered gates required")
    return owners


def independent(a, b):
    for key in ("run", "workflow", "job", "runner", "artifact", "sha256", "machine",
                "container", "events", "trace"):
        check(a[key] and b[key] and a[key] != b[key], "Repeated execution identity " + key)
    for key in ("dependencies", "inputs", "harness", "observer"):
        check(identity(a[key]) and a[key] == b[key], "Different validation inputs " + key)


def verify_original(pub, path, plan, cfg, role, row, job, workflow):
    check(pub.digest(path) == row["sha256"], "Archive modified")
    result = pub.verify_canonical(path, dict(plan, canonical_entries=row["entries"]))
    with ZipFile(path) as z:
        receipt = json.loads(z.read("execution.json"))
        proof = json.loads(z.read("cgroup-proof.json"))
        docker = json.loads(z.read("docker.json"))
        files = receipt["files"]
        check(set(files) == {r.filename for r in z.infolist() if not r.is_dir()} - {"execution.json"}
              and all(sha(z.read(k)) == v for k, v in files.items()), "Incomplete capsule archive")
        check(receipt["source"] == cfg["source"] and receipt["role"] == role
              and receipt["request"] == cfg["request_sha256"] and receipt["run"] == row["run"]
              and identity(receipt["machine"]) and receipt["base"] == BASE_IMAGE,
              "Capsule identity mismatch")
        check(datetime.fromisoformat(job["started_at"]).timestamp() - 5 <= proof["start"]["time"]
              and receipt["retired"] <= datetime.fromisoformat(job["completed_at"]).timestamp() + 5,
              "Stale execution interval")
        verify_proof(proof, docker, result, receipt)
        owners = inventory(z, cfg["inventory"], plan["canonical_tests"])
        check(owners and owners <= set(proof["python_pids"]), "Test PID outside witness")
        return dict(**row, role=role, workflow=workflow, runner=job["runner_id"],
                    machine=receipt["machine"], container=docker["Id"], events=files["tests.jsonl"],
                    trace=files["canonical-trace.jsonl"], dependencies=files["dependencies.txt"],
                    inputs=files["inputs.txt"], harness=files["runner.py"],
                    observer=files["observer/sitecustomize.py"], proof=proof, image=docker["Image"])

def collect(pub, plan, root, visual):
    cfg = plan["independent"]
    repo = "repos/" + plan["repository"]
    check(visual["passed"] is True and visual["screenshots"] >= 76,
          "Mandatory visual review absent")
    source = cfg["source"]
    check(re.fullmatch("[0-9a-f]{40}", source) and source != plan["candidate"],
          "Expected separate tooling SHA")
    # One isolated, reviewed request. Never run a command supplied in its JSON.
    # A workflow revision is reviewed outside the application and must stay fixed.
    check(pub.api(repo + "/branches/" + POLICY_BASE.replace("/", "%2F"))["protected"] is True,
          "Validation policy branch protection required")
    pr = pub.api(repo + "/pulls/" + str(cfg["review_pr"]))
    reviews = pub.api(repo + "/pulls/" + str(cfg["review_pr"]) + "/reviews?per_page=100")
    check(len(reviews) < 100, "Review pagination requires reconciliation")
    policy = pr["merge_commit_sha"]
    check(policy == source and pr["base"]["ref"] == POLICY_BASE, "Expected merged policy request")
    pub.command("git", "fetch", "origin", source, "refs/pull/" + str(pr["number"]) + "/head")
    check(pub.command("git", "rev-parse", source + "^{tree}") ==
          pub.command("git", "rev-parse", pr["head"]["sha"] + "^{tree}"),
          "Policy changed after review")
    raw = pub.command("git", "show", source + ":" + REQUEST)
    # command() strips trailing whitespace. Hash actual git object bytes below.
    import subprocess
    def read(path):
        return subprocess.check_output(["git", "show", source + ":" + path])
    request = json.loads(raw)
    check(sha(read(REQUEST)) == cfg["request_sha256"], "Request digest mismatch")
    authorize(plan, cfg, pr, reviews, request, policy,
              read(".github/local-enforcement.json"))
    check(request["inventory"] == cfg["inventory"] and identity(cfg["inventory"]),
          "Inventory differs from review")
    for name in ("tools/release/independent.py", "tools/release/capsule.sh",
                 "tools/release/cgroup_witness.py", "tools/release/publish.py",
                 ".github/workflows/independent-primary.yml",
                 ".github/workflows/independent-secondary.yml"):
        check(read(name) == pub.Path(name).read_bytes(), "Publisher outside reviewed policy")
    reviewed = read(".github/workflows/canonical-release-recovery.yml")
    expected = reviewed.replace(b"/2358.json", f"/{plan['build']}.json".encode()).replace(
        b"guarded-release-2358-", f"guarded-release-{plan['build']}-".encode())
    check(expected == pub.Path(".github/workflows/canonical-release-recovery.yml").read_bytes(),
          "Only the reviewed per-build workflow substitutions are allowed")
    with ZipFile(root / "canonical-original.zip") as archive:
        inventory(archive, cfg["inventory"], plan["canonical_tests"])
    evidence = []
    for role in ROLES:
        row = cfg[role]
        run = pub.api(repo + "/actions/runs/" + str(row["run"]))
        jobs = pub.api(repo + "/actions/runs/" + str(row["run"]) + "/jobs?per_page=100")
        check(jobs["total_count"] == len(jobs["jobs"]) == 1, "Expected one fresh job")
        job = jobs["jobs"][0]
        url = repo + "/actions/artifacts/" + str(row["artifact"])
        artifact = pub.api(url)
        remote(role, cfg, row, run, job, artifact, plan["repository"])
        archive = root / ("independent-" + role + ".zip")
        pub.download(url + "/zip", archive)
        check(archive.stat().st_size == artifact["size_in_bytes"], "Archive truncated")
        evidence.append(verify_original(pub, archive, plan, cfg, role, row, job, run["workflow_id"]))
    independent(*evidence)
    # Neither archived PR output nor a relabelled copy of it may count again.
    with ZipFile(root / "canonical-original.zip") as original:
        for key, name in (("events", "tests.jsonl"), ("trace", "canonical-trace.jsonl")):
            check(all(item[key] != sha(original.read(name)) for item in evidence),
                  "PR canonical execution reused")
    return dict(mode="B", policy=source, review=pr["number"],
                local_unavailable=request["local_unavailable"], executions=evidence)


def distinguish_local(recovery, hosted):
    with ZipFile(recovery) as local, ZipFile(hosted) as primary:
        for name in ("tests.jsonl", "canonical-trace.jsonl", "result.json"):
            check(sha(local.read("local-canonical/" + name)) != sha(primary.read(name)),
                  "Reused hosted canonical as local: " + name)
