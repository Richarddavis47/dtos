"""Admit the qualified independent validation pair for the pinned release."""

import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

from tools.release import release_pair as policy

IDENTITY = {
    "repository": "Richarddavis47/dtos",
    "actor": "Richarddavis47",
    "pr": 463,
    "source_branch": "feat/v1.22.158-phase-8h1",
    "branch": "feat/v1.22.158-phase-8h1",
    "publisher_ref": "refs/heads/release/2373-actions-publisher",
    "build": 2373,
    "version": "1.22.158",
    "candidate": "587b7a3342ab46fb9f6fe59a4fa597f60248622e",
    "tree": "de9f8a1a64d5ea3d91a9962264999e297eeff3d8",
    "baseline": "00ea67f5025eb9c1afe11fd4473eeb400586717a",
    "baseline_tree": "48d701a8bbfb56231452bf441357aba9f5c71537",
    "prior_immutable_tag": "v1.22.157",
    "canonical_tests": 5215,
    "canonical_entries": 962,
    "independent_canonical_entries": 962,
    "python_version": "3.14.3",
    "product_tests": 1112,
    "canonical_exception": "qualified-independent-github-2373"
}
PRIMARY = (53196090070, 164732300720, 'canonical-release', '587b7a3342ab46fb9f6fe59a4fa597f60248622e', 18428135295)
SECOND = (53196106966, 164732354045, 'canonical-independent', 'ea9a538d2bc823ff0464ccd91a5643c74c48dda8')
INVENTORY = "6d42919f7a12385627093276fc7b969115be35b135aa189ac89cfc78883b0f32"
PRIMARY_DIGEST = "2c9c6aa64c7f21800e93c367654a69cb8e54ff39c166569d9c6df148546dc195"
SEALED_PLAN = "b66b84afc37b672c640614df11ec723b397e5d6837be1a8d01253110c9b1e947"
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
VISUAL_RECOVERY = {'standing': (53196089457, 18424301138, '886bd76b38c674310bc6eaaf6b087ea81d118fba13422245d410ba98cbde1e6a')}
VISUAL_WORKFLOW = "01961188b64884cb50fe1bfd2a08d7cc68e7a86d"
RUNS = {53196090433, 53196090013, 53196090037, 53196090070}
EXECUTION_FILE = Path(".github/release-plans/2373-execution.json")
EXECUTION_DIGEST = "d0551e13d0b5763bdc15a5aaf210129eaccaddf8c408d5e40df3b1ed1da38ee6"
POLICY_DIGEST = "9b172131905abc37cef788b560dd75510ea628835c159c5200582af712312d53"
CANDIDATE_INPUTS = {'source': '587b7a3342ab46fb9f6fe59a4fa597f60248622e', 'tree': 'de9f8a1a64d5ea3d91a9962264999e297eeff3d8', 'version': '1.22.158', 'build': 2373, 'repo': 'Richarddavis47/dtos', 'inputs': {'.github/workflows/canonical-release-recovery.yml': '6dd01bcf120c1ca9abed9975b6f9a4a5cb2fbdb25eb413f836a4c2eab4ef26d7', 'tools/validation/canonical.lock': 'ed3f6599c981677f3843474bd9ee2cc36d6063973b7cf3888a4d50cab3a8eff3', 'requirements.txt': 'c04dccfe831c55a08a17256f0fec9aade6f6e91c58e30fe33fe42e38b4c91367', 'requirements-validation.txt': 'eb4e9e510dbedd26e08f4f373f4a4c548748ddfd0a675501b8d3bd5136502e71', 'tools/validation/validate_release.py': 'a30f9c8c9fd7769f34b26f74035dd86c067fe567b8c0c03bb178aacee085f39a', 'tools/validation/generate_sanitized_market_fixture.py': '2c6b845694bb63b1ae70d5d8ee02a974fa503e03890223f605cfa97212f02b4f'}}


def validate_lane():
    raw = EXECUTION_FILE.read_bytes()
    check(sha(raw) == EXECUTION_DIGEST and sha(Path(policy.__file__).read_bytes()) == POLICY_DIGEST,
          "changed policy or unsealed fallback")
    row = json.loads(raw)
    grant = row["plan"]
    check(row["base"] == IDENTITY["baseline"] and grant["pr"] == IDENTITY["pr"]
          and grant["binding"]["source"] == IDENTITY["candidate"]
          and grant["binding"]["tree"] == IDENTITY["tree"]
          and grant["binding"]["version"] == IDENTITY["version"] and grant["binding"]["build"] == IDENTITY["build"]
          and policy.eligible(grant, CANDIDATE_INPUTS) != "local", "ineligible execution plan")
    return row


def check(condition, reason):
    if not condition:
        raise RuntimeError("Build 2373 independent validation: " + reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def seal(plan):
    return sha(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode())


def authorized(plan):
    check(all(plan.get(key) == value for key, value in IDENTITY.items()), "wrong source, version, actor or ref")
    check({run["id"] for run in plan["runs"]} == RUNS and len(plan["runs"]) == 4, "wrong original hosted runs")
    validate_lane()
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
    lane = validate_lane()
    run_id, job_id, name, workflow_head = run_identity[:4]
    primary = run_id == PRIMARY[0]
    repo = "repos/" + plan["repository"]
    run = publish.api(f"{repo}/actions/runs/{run_id}")
    job = publish.api(f"{repo}/actions/jobs/{job_id}")
    artifact = publish.api(f"{repo}/actions/artifacts/{info['id']}")
    from datetime import datetime
    check(run["actor"]["login"] == IDENTITY["actor"] and job["runner_name"], "unknown executor owner")
    if not primary:
        delay = datetime.fromisoformat(run["created_at"]).timestamp() - lane["plan"]["probes"][-1]["observed_at"]
        check(-60 <= delay <= 3600, "stale launch evidence")
    workflow = "canonical-release-recovery" if primary else "2373-independent"
    attempt = info.get("attempt", 1)
    check(run["id"] == run_id == job["run_id"] == artifact["workflow_run"]["id"] == info["run"]
          and run["head_sha"] == job["head_sha"] == artifact["workflow_run"]["head_sha"] == workflow_head
          and run["head_repository"]["full_name"] == plan["repository"]
          and run["head_branch"] == (plan["source_branch"] if primary else "release/2373-independent-587b7a3342ab")
          and run["event"] == ("pull_request" if primary else "push")
          and run["path"] == f".github/workflows/{workflow}.yml"
          and job["id"] == job_id and job["name"] == name and "ubuntu-24.04" in job["labels"]
          and run["run_attempt"] == job["run_attempt"] == attempt
          and run["status"] == job["status"] == "completed"
          and run["conclusion"] == job["conclusion"] == "success"
          and artifact["id"] == info["id"] and not artifact["expired"]
          and artifact["name"] == info["name"] == ("canonical-release-2g-python314" if primary else "independent-2373-2g-python314")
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
        check(json.loads(archive.read("container-cleanup.json"))["container_absent_after"] is True,
              "missing retirement proof")
        inputs = policy.verify_runtime(archive, CANDIDATE_INPUTS)
        receipt = dict(k, inputs=inputs, host=archive.read("host.txt").decode().strip(), runner=job["runner_name"], job_id=job_id, artifact=info["id"], sha256=info["sha256"],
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
    policy.reconcile(primary, second)
    with zipfile.ZipFile(assets / "canonical-original.zip") as original, zipfile.ZipFile(assets / "canonical-independent-original.zip") as independent:
        def ordered_ids(archive, event):
            return [row["test"] for row in map(json.loads, archive.read("tests.jsonl").splitlines()) if row["event"] == event]
        for event in ("start", "stop"):
            check(ordered_ids(original, event) == ordered_ids(independent, event),
                  "canonical ordered " + event + " inventory differs")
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
            name = f"2373-{group}{suffix}"
            run = publish.api(f"{repo}/actions/runs/{run_id}")
            job = publish.api(f"{repo}/actions/jobs/{job_id}")
            meta = publish.api(f"{repo}/actions/artifacts/{artifact_id}")
            check(run["actor"]["login"] == IDENTITY["actor"] and run["head_sha"] == SECOND[3] == job["head_sha"] == meta["workflow_run"]["head_sha"] == info["workflow_commit"]
                  and run["id"] == job["run_id"] == meta["workflow_run"]["id"] == run_id
                  and run["head_repository"]["full_name"] == plan["repository"]
                  and run["head_branch"] == "release/2373-independent-587b7a3342ab" and run["event"] == "push"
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
                    delta = validate_lane()["protected"]
                    check(sorted(p for p in paths if p.startswith((".github/", "tools/release/", "tools/validation/"))) == sorted(delta)
                          and json.loads(archive.read("authorized-tooling.json")) == delta,
                          "unauthorized harness delta")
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
              entry["workflow_run"]["head_sha"] == VISUAL_WORKFLOW,
              "standing image archive identity")
        file = root / f"visual-{tag}-original.zip"
        publish.download(f"{repo}/actions/artifacts/{aid}/zip", file)
        check(file.stat().st_size == entry["size_in_bytes"] and publish.digest(file) == digest,
              "standing original image archive bytes")
        publish.verify_zip(file)
        other[tag] = file

    run = publish.api(f"{repo}/actions/runs/{VISUAL_RECOVERY['standing'][0]}")
    check(run["head_sha"] == VISUAL_WORKFLOW and run["conclusion"] == "success"
          and run["head_branch"] == "release/2373-validation-587b7a3342ab"
          and run["path"] == ".github/workflows/2373-visual.yml", "standing visual run mismatch")
    with zipfile.ZipFile(path) as package, zipfile.ZipFile(primary) as canonical,             zipfile.ZipFile(other["standing"]) as standing:
        originals = {"hosted": canonical, "standing": standing}
        rows = list(csv.DictReader(io.StringIO(package.read("phase-8h1/standing-visuals.csv").decode())))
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
