"""Seal, launch once, and reattach to validation on a public, standard-runner repository.

This uses immutable supplemental procedure sources, never their execution results.
No operation here publishes, merges, retries a failure or updates an existing ref.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from .release_pair import REPO, WORKFLOW, LOCK, binding, digest, eligible, independent_workflow, output, recover, require

TEMPLATE = "ffc41ea69194c1da41977ccb77a26e392346dabe"
PROCEDURES = ("runtime", "focused-final", "source-preservation-final")
PROTECTED = (".github/", "tools/release/", "tools/validation/")
# The validator, observer, tests and all other release utilities stay protected.
ADMITTED = {WORKFLOW, LOCK, "tools/validation/release_pair.py", "tools/validation/release_stages.py"}
PREVIOUS = ("ebac4076c09a2aff5efb884504f1c4d1faf16296", "a5404e00090987500ba43b22701e889c77f4e912",
            "329c6a5e5e6a792543197c45f49baa4ea53a9347", "b567566906e67b1ed0d0fa8b3119fc0843aeb414")


def api(path):
    return json.loads(output("gh", "api", "repos/" + REPO + path))


def sealed_changes(base):
    names = output("git", "diff", "--name-only", base, "HEAD").splitlines()
    paths = sorted(p for p in names if p.startswith(PROTECTED))
    require(set(paths) <= ADMITTED, "unreviewed harness changes")
    if WORKFLOW in paths:
        old = output("git", "show", base + ":" + WORKFLOW)
        current = Path(WORKFLOW).read_text()
        def embedded(text):
            return text.split("cat > .validation/canonical-release/runner.py", 1)[1].split(
                "      - name: Build production Python", 1)[0]
        require(embedded(old) == embedded(current), "changed validator or observer")
    return {p: digest(Path(p).read_bytes()) for p in paths}


def supplement(stage, plan, base):
    require(stage in PROCEDURES, "unknown procedure")
    src = plan["binding"]
    old = output("git", "show", f"{TEMPLATE}:.github/workflows/2370-{stage}.yml")
    # Simultaneous substitution, since the previous candidate tree may equal the new base.
    replacements = dict(zip(PREVIOUS, (src["source"], src["tree"], base, output("git", "rev-parse", base + "^{tree}"))))
    result = re.sub("|".join(PREVIOUS), lambda m: replacements[m.group()], old)
    result = re.sub(r"(?<![0-9a-f])2370(?![0-9a-f])", str(src["build"]), result)
    result = result.replace(f"release/{src['build']}-independent]", f"release/{src['build']}-independent-{src['source'][:12]}]")
    result = result.replace("jobs:\n  supplement:", f"""concurrency:
  group: dtos-{src['source']}-{stage}
  cancel-in-progress: false
jobs:
  supplement:
    if: github.actor == 'Richarddavis47' && github.repository == '{REPO}'""")
    # Reuse the very same validated Dockerfile and environment gates for all procedures.
    bootstrap = Path(WORKFLOW).read_text().split("      - name: Build production Python", 1)[1].split(
        "        run: |\n", 1)[1].split("      - name: Run unchanged", 1)[0]
    bootstrap = bootstrap.split("          sha256sum requirements", 1)[0]
    result = result.replace("          docker build -f tools/validation/containers/browser.Dockerfile -t dtos-browser-validation . 2>&1 |tee \"$result_dir/image.log\"",
                            """          mkdir -p .validation/canonical-build .validation/canonical-release
          cp requirements.txt requirements-validation.txt tools/validation/canonical.lock .validation/canonical-build/
""" + bootstrap.replace("dtos-canonical-release:validation", "dtos-browser-validation") +
                            '          cp .validation/canonical-release/image-build.log "$result_dir/image.log"')
    require("cmp tools/validation/canonical.lock" in result and "dtos-browser-validation" in result, "unpinned bootstrap")
    if stage == "source-preservation-final":
        approved = sealed_changes(base)
        if WORKFLOW in approved:
            result = result.replace("for path in " + WORKFLOW + " ", "for path in ")
        result = result.replace("assert not protected, protected", f"""import hashlib
          expected={approved!r}
          assert protected==sorted(expected),protected
          for name,h in expected.items():
           assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h,name
          (out/"authorized-tooling.json").write_text(json.dumps(expected,sort_keys=True))""")
        require("authorized-tooling.json" in result, "unbound protected files")
    return result + "\n"


def snapshot(plan, folder, head, specs):
    """Store append-only, content-addressed transitions. No receipt is an admission certificate."""
    runs = api("/actions/runs?head_sha=" + head + "&per_page=100")
    require(runs["total_count"] <= 100, "paginate workflow history before continuing")
    results = {}
    for path, name in specs.items():
        rows = []
        for item in runs["workflow_runs"]:
            if item["path"] != path or item["head_sha"] != head:
                continue
            row = {key: item[key] for key in ("id", "path", "head_sha", "run_attempt", "status", "conclusion",
                                             "created_at", "run_started_at", "updated_at")}
            arts = api(f"/actions/runs/{item['id']}/artifacts?per_page=100")["artifacts"]
            row["artifacts"] = [{k: a[k] for k in ("id", "name", "workflow_run", "size_in_bytes", "expired",
                                                  "expires_at", "digest")} for a in arts]
            rows.append(row)
        action = recover(rows, head, path, name)
        results[path] = dict(runs=rows, next="await-registration" if action == "start" else action)
    obj = dict(plan=plan, workflow_head=head, stages=results)
    raw = json.dumps(obj, sort_keys=True, indent=2).encode()
    seal = folder / (digest(raw) + ".json")
    if not seal.exists():
        with seal.open("xb") as stream:
            stream.write(raw)
    return results


def publish_once(branch, parent, files):
    """Atomic create-only ref. Interrupted dispatches reattach to the identical generated tree."""
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=tmp + "/index")
        def git(*args, data=None):
            return subprocess.check_output(["git", *args], env=env, input=data, text=True).strip()
        git("read-tree", parent)
        for path, value in files.items():
            blob = git("hash-object", "-w", "--stdin", data=value)
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
        tree = git("write-tree")
        ref = "refs/heads/" + branch
        existing = git("ls-remote", "--heads", "origin", ref)
        if existing:
            head = existing.split()[0]
            git("fetch", "--no-tags", "origin", ref)
            require(git("rev-parse", head+"^{tree}") == tree and git("rev-parse", head+"^") == parent,
                    "different release work already exists")
            return head
        head = git("commit-tree", tree, "-p", parent, "-m", "Independent validation for " + parent)
        # A simultaneous creation is a non-fast-forward. Never replace an existing ref.
        git("push", "origin", head + ":" + ref)
        return head


def launch(plan, folder):
    src = binding()
    reason = eligible(plan, src)
    pr = api("/pulls/" + str(plan["pr"]))
    base = pr["base"]["sha"]
    require(pr["state"] == "open" and pr["base"]["ref"] == "main" and pr["head"]["sha"] == src["source"]
            and pr["head"]["repo"]["full_name"] == pr["base"]["repo"]["full_name"] == REPO, "PR mismatch")
    first = snapshot(plan, folder, src["source"], {WORKFLOW: "canonical-release-2g-python314"})
    require(first[WORKFLOW]["next"] in ("monitor", "verify-original"), "inspect primary run before dispatch")
    if reason == "local":
        print("Run the mandatory local canonical and supplements. Hosted primary receipt saved.")
        return
    build = src["build"]
    branch = f"release/{build}-independent-{src['source'][:12]}"
    prefix = f".github/workflows/{build}-"
    files = {prefix+"independent.yml": independent_workflow(plan)}
    specs = {prefix+"independent.yml": f"independent-{build}-2g-python314"}
    for stage in PROCEDURES:
        files[prefix+stage+".yml"] = supplement(stage, plan, base)
        specs[prefix+stage+".yml"] = f"{build}-{stage}"
    files[f".github/release-plans/{build}-execution.json"] = json.dumps(
        dict(plan=plan, base=base, protected=sealed_changes(base)), sort_keys=True, indent=2)
    repo = api("")
    require(repo["visibility"] == "public" and repo["owner"]["login"] == "Richarddavis47"
            and all(re.findall(r"runs-on: (.+)", files[path]) == ["ubuntu-24.04"] for path in specs),
            "standard free runner eligibility not established")
    if not output("git", "ls-remote", "--heads", "origin", "refs/heads/" + branch):
        now = datetime.now(timezone.utc).timestamp()
        require(0 <= now-plan["probes"][-1]["observed_at"] < 3600, "stale preflight")
    print("Additional standard Linux jobs, at most 325 runner minutes. Actions receipts retained for 14 days.", flush=True)
    head = publish_once(branch, src["source"], files)
    result = snapshot(plan, folder, head, specs)
    print(head, {k: v["next"] for k, v in result.items()})


def restore_plan(folder, src):
    """Reattach after a lost scratch volume. Never execute scripts from the remote branch."""
    build = src["build"]
    ref = f"refs/heads/release/{build}-independent-{src['source'][:12]}"
    remote = output("git", "ls-remote", "--heads", "origin", ref)
    require(bool(remote), "no remote plan, run the local preflight")
    head = remote.split()[0]
    output("git", "fetch", "--no-tags", "origin", ref)
    require(output("git", "rev-parse", head + "^") == src["source"], "unexpected workflow parent")
    path = f".github/release-plans/{build}-execution.json"
    record = json.loads(output("git", "show", head + ":" + path))
    plan = record["plan"]
    require(eligible(plan, src) != "local", "no eligible independent plan")
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "execution-plan.json").open("x") as stream:
        json.dump(plan, stream, indent=2)
    # launch() also regenerates and checks the complete remote tree before reuse.


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder.resolve()
    if not (folder / "execution-plan.json").exists():
        restore_plan(folder, binding())
    launch(json.loads((folder/"execution-plan.json").read_text()), folder)
