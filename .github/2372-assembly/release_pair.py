"""Source-bound release execution planner and publisher admission checks.

GitHub remains the authority for workflow and artifact identities. The plan is
sealed on the isolated release branch, never on the application checkout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

REPO = "Richarddavis47/dtos"
WORKFLOW = ".github/workflows/canonical-release-recovery.yml"
LOCK = "tools/validation/canonical.lock"
SCRATCH = 8 * 1024**3
HEX = r"[a-f0-9]{40}"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def output(*cmd):
    return subprocess.check_output(cmd, text=True).strip()


def binding():
    import app_metadata as app

    require(not output("git", "status", "--porcelain"), "dirty candidate")
    return dict(source=output("git", "rev-parse", "HEAD"), tree=output("git", "rev-parse", "HEAD^{tree}"),
                version=app.VERSION, build=app.BUILD_NUMBER, repo=REPO,
                inputs={p: digest(Path(p).read_bytes()) for p in
                        (WORKFLOW, LOCK, "requirements.txt", "requirements-validation.txt",
                         "tools/validation/validate_release.py", "tools/validation/generate_sanitized_market_fixture.py")})


def classify(probe):
    """Only observed, pre-execution infrastructure conditions can change location."""
    require(probe["stage"] == "preflight" and probe["application_started"] is False, "execution already started")
    if probe["daemon"] is False:
        require(probe["reason"] in {"daemon_offline", "docker_missing"}, "unverified daemon error")
        if probe["reason"] == "daemon_offline":
            require(re.fullmatch(r"[a-f0-9]{64}", probe["diagnostic"]), "missing daemon evidence")
        return "executor"
    require(probe["daemon"] is True, "missing Docker receipt")
    require(probe["controllers"] in ("1", "2"), "no controller observation")
    if probe["controllers"] == "1":
        return "controllers"
    for volume in ("scratch", "docker"):
        free = probe[volume]
        require(type(free) is int and free >= 0, "bad capacity observation")
        if volume == "scratch" and free <= SCRATCH:
            return "scratch"
        if volume == "docker" and free < probe["image_bytes"] and probe["image_bytes"] > 0:
            return "docker-volume"
    if "kernel" in probe:
        limits = probe["kernel"]
        require(len(limits) == 4 and all(type(v) is int for v in limits), "invalid kernel sample")
        if limits[:2] != [2147483648, 0] or limits[2] != 2 * limits[3] or limits[3] <= 0:
            return "controllers"
    return "local"


def probe(scratch):
    result = dict(stage="preflight", application_started=False, observed_at=int(time.time()))
    if not shutil.which("docker"):
        return dict(result, daemon=False, reason="docker_missing")
    check = subprocess.run(["docker", "info", "--format", "{{.CgroupVersion}} {{.DockerRootDir}}"],
                           capture_output=True, text=True, timeout=30)
    if check.returncode:
        require("Cannot connect to the Docker daemon" in check.stderr or "no such file or directory" in check.stderr,
                "unclassified Docker error")
        return dict(result, daemon=False, reason="daemon_offline", diagnostic=digest(check.stderr.encode()))
    version, root = check.stdout.strip().split(" ", 1)
    result.update(daemon=True, controllers=version, scratch=shutil.disk_usage(scratch).free,
                  docker=shutil.disk_usage(root).free, image_bytes=0)
    # A measured lower bound for a replacement of an incompatible managed image.
    inspect = subprocess.run(["docker", "image", "inspect", "dtos-canonical-release:validation"],
                             text=True, capture_output=True)
    if not inspect.returncode:
        image, = json.loads(inspect.stdout)
        result.update(image=image["Id"], image_size=image["Size"])
        if (image["Config"].get("Labels") or {}).get("dtos.runtime") != runtime_key():
            result["image_bytes"] = image["Size"]
        if classify(result) == "local":
            raw = output("docker", "run", "--rm", "--network", "none", "--memory", "2g",
                         "--memory-swap", "2g", "--cpus", "2", image["Id"], "sh", "-ec",
                         "cd /sys/fs/cgroup; cat memory.max memory.swap.max cpu.max")
            result["kernel"] = [int(value) for value in raw.split()]
    else:
        require("no such image" in inspect.stderr.lower() or "no such object" in inspect.stderr.lower(),
                "unknown image state")
    return result


def runtime_key():
    return digest(Path(LOCK).read_bytes() + Path(WORKFLOW).read_bytes())


def eligible(plan, source):
    require(plan["binding"] == source and plan["repo"] == REPO, "source mismatch")
    require(re.fullmatch(HEX, source["source"]) and re.fullmatch(HEX, source["tree"]), "unbound revision")
    require(type(plan["pr"]) is int and plan["pr"] > 0, "invalid PR")
    samples = plan["probes"]
    reason = classify(samples[-1])
    require(reason == plan["reason"] and plan["mode"] == ("local" if reason == "local" else "independent"),
            "execution mode mismatch")
    require(0 < samples[-1]["observed_at"] <= int(time.time()) + 60, "unverified observation time")
    if reason != "local":
        require(len(samples) >= 2 and all(classify(p) == reason for p in samples[-2:])
                and samples[-1]["observed_at"] > samples[-2]["observed_at"], "recovery not demonstrated")
        if reason == "docker-volume":
            for p in samples[-2:]:
                require(p["image_size"] == p["image_bytes"] and re.fullmatch("sha256:[0-9a-f]{64}", p["image"]),
                        "unmeasured image")
    return reason


def prepare(pr, scratch):
    source = binding()
    samples = [probe(scratch)]
    if classify(samples[0]) != "local":
        time.sleep(2)
        samples.append(probe(scratch))
    reason = classify(samples[-1])
    plan = dict(repo=REPO, pr=pr, binding=source, probes=samples, reason=reason,
                mode="local" if reason == "local" else "independent")
    eligible(plan, source)
    return plan


def reconcile(first, second):
    for key in ("source", "tree", "inventory", "dependencies", "environment", "inputs"):
        require(first[key] and first[key] == second[key], "different " + key)
    for key in ("boot", "runner", "job_id", "run", "sha256", "artifact"):
        require(first[key] and second[key] and first[key] != second[key], "reused " + key)
    for row in (first, second):
        require(row["samples"] > 0 and not row["remaining"] and "failure" not in row
                and {"python", "node", "chromium"} <= set(row["members"]), "incomplete process tree")
        for sample in (row["before"], row["after"]):
            events = dict(line.split() for line in sample["memory.events"].splitlines())
            quota, period = map(int, sample["cpu.max"].split())
            require(sample["memory.max"] == "2147483648" and 0 < int(sample["memory.peak"]) <= 2147483648
                    and sample["memory.swap.max"] == sample["memory.swap.current"] == "0"
                    and events["oom"] == events["oom_kill"] == "0" and quota == 2 * period and period > 0,
                    "resource enforcement")


def verify_runtime(archive, source):
    """Bind the sealed bootstrap, package inventory, and actual image runtime to the source."""
    def checksum(name):
        return digest(archive.read(name))
    require(checksum("dependencies.txt") == source["inputs"][LOCK], "unapproved dependency selection")
    rows = archive.read("input-digests.txt").decode().splitlines()
    parsed = {path: sha for sha, path in (line.split() for line in rows)}
    require(len(parsed) == len(rows) == len(source["inputs"]) + 2
            and all(parsed.get(name) == value for name, value in source["inputs"].items()), "bootstrap inputs")
    for path in ("runner.py", "observer/sitecustomize.py"):
        require(parsed[".validation/canonical-release/" + path] == checksum(path), "observer mismatch")
    require(archive.read("host.txt").startswith(b"Linux X64 ubuntu24 ")
            and b"VERSION_CODENAME=bookworm" in archive.read("os-release.txt")
            and re.fullmatch(rb"sha256:[a-f0-9]{64}", archive.read("base-digest.txt").strip()), "runtime identity")
    return {name: checksum(name) for name in ("base-digest.txt", "os-release.txt", "input-digests.txt", "packages.txt")}


def recover(runs, head, workflow, name):
    """Decide whether to wait, reuse a candidate for verification, or start."""
    matching = [r for r in runs if r["head_sha"] == head and r["path"] == workflow]
    if not matching:
        return "start"
    if any(r["status"] != "completed" for r in matching):
        return "monitor"
    latest = max(matching, key=lambda r: r["id"])
    if latest["conclusion"] != "success":
        return "investigate"
    artifacts = [a for a in latest["artifacts"] if a["name"] == name and not a["expired"]]
    if len(artifacts) != 1:
        return "recover-original"
    a = artifacts[0]
    require(a["workflow_run"]["head_sha"] == head and a["workflow_run"]["id"] == latest["id"] and re.fullmatch("sha256:[a-f0-9]{64}", a["digest"]),
            "artifact identity")
    return "verify-original"


def independent_workflow(plan):
    source = binding()
    require(eligible(plan, source) != "local", "healthy local executor")
    branch = f"release/{source['build']}-independent-{source['source'][:12]}"
    name = f"{source['build']}-independent"
    raw = Path(WORKFLOW).read_text().split("\n  publish-2191:", 1)[0]
    job = raw.split("  canonical-release:\n", 1)[1].split("    runs-on:", 1)[1]
    job = job.replace("${{ github.event.pull_request.head.sha || github.sha }}", source["source"])
    job = job.replace("canonical-release-2g-python314", f"independent-{source['build']}-2g-python314")
    job = job.replace("          mkdir -p .validation/canonical-build",
                      f'          test "$(git rev-parse HEAD)" = "{source["source"]}"\n'
                      f'          test "$(git rev-parse HEAD^{{tree}})" = "{source["tree"]}"\n'
                      "          mkdir -p .validation/canonical-build")
    return f"""name: Independent canonical {source['build']}
on:
  push:
    branches: [{branch}]
    paths: [.github/workflows/{name}.yml]
permissions:
  contents: read
concurrency:
  group: dtos-{source['source']}-independent
  cancel-in-progress: false
env:
  NODE_OPTIONS: --max-old-space-size=256
jobs:
  canonical-independent:
    if: github.actor == 'Richarddavis47' && github.repository == '{REPO}'
    runs-on:""" + job


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / "execution-plan.json"
    if path.exists():
        plan = json.loads(path.read_text())
        eligible(plan, binding())
        require(plan["pr"] == args.pr, "wrong PR")
    else:
        plan = prepare(args.pr, args.scratch)
        with path.open("x") as stream:
            json.dump(plan, stream, indent=2)
    if plan["mode"] == "independent":
        (root / "independent.yml").write_text(independent_workflow(plan))
    print(plan["mode"], plan["reason"])


if __name__ == "__main__":
    main()
