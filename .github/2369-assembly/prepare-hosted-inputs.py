"""Download and verify original records on a dedicated publisher runner."""
import json
import os
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from tools.release import guard_2369 as guard, publish

root = Path(os.environ["DTOS_EVIDENCE_INPUT"])
here = Path(os.environ["DTOS_ASSEMBLY"])
raw = here / "raw"
raw.mkdir(exist_ok=True)
repo = "repos/Richarddavis47/dtos/"
source = dict(guard.IDENTITY, expected_test_count=5189)
canonical = root / "hosted-originals/canonical-original.zip"
canonical.parent.mkdir(exist_ok=True)


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def read(path):
    return json.loads(path.read_text())


def original(aid, dest, expected=None):
    meta = publish.api(repo + f"actions/artifacts/{aid}")
    assert not meta["expired"] and meta["id"] == aid
    if expected:
        assert meta["digest"] == "sha256:" + expected
    publish.download(repo + f"actions/artifacts/{aid}/zip", dest)
    assert dest.stat().st_size == meta["size_in_bytes"] and "sha256:" + publish.digest(dest) == meta["digest"]
    publish.verify_zip(dest)
    return meta


original(guard.PRIMARY[4], canonical, guard.PRIMARY_DIGEST)
artifacts = read(root / "staged/artifact-download-queue.json")
assert len(artifacts) == 15
save(root / "artifact-download-queue.json", artifacts)
save(root / "source.json", source)
shutil.copyfile(root / "staged/validation-runs.json", root / "validation-runs.json")
with ZipFile(canonical) as z:
    artifact_trace = [json.loads(line) for line in z.read("tests.jsonl").splitlines()]
    assert guard.census(z) == guard.INVENTORY
    names = sorted({row["test"].removeprefix("tests.") for row in artifact_trace if row["event"] == "start"})
    settings = dict(source_health_test_ids=[key for key in names
                    if key.split(".")[0] in ("test_scoped_source_health", "test_history_period_recovery")],
                    customer_experience_test_ids=[key for key in names if key.split(".")[0] in publish.CUSTOMER_TEST_MODULES])
    save(root / "source-health-test-inventory.json", {"test_ids":settings["source_health_test_ids"]})
    save(root / "customer-test-population-final.json", {"test_ids":settings["customer_experience_test_ids"]})

run, job, _, _ = guard.SECOND
matches = [item for item in publish.api(repo + f"actions/runs/{run}/artifacts")["artifacts"]
           if item["name"] == "independent-2369-2g-python314" and not item["expired"]]
assert len(matches) == 1
item = matches[0]
plan = source | dict(artifacts=artifacts, canonical_entries=957)
metadata = dict(id=item["id"], name=item["name"], run=run, bytes=item["size_in_bytes"],
                sha256=item["digest"].removeprefix("sha256:"),
                attempt=publish.api(repo+f"actions/jobs/{job}")["run_attempt"])
second_path = raw / "canonical-independent-original.zip"
primary = guard.inspect_canonical(plan, canonical, next(rec for rec in artifacts if rec["file"]=="canonical-original.zip"), guard.PRIMARY, raw)
independent = guard.inspect_canonical(plan, second_path, metadata, guard.SECOND, raw)
guard.distinct(primary, independent)
save(here / "independent-canonical-receipt.json", dict(
    artifact=metadata, primary=primary, independent=independent, exact_inventory_match=True,
))
for artifact_id, filename, digest in (
    (18297813617, "standing-images-final.zip", guard.VISUAL_RECOVERY["images"][2]),
    (18298201130, "standing-extra-final.zip", guard.VISUAL_RECOVERY["extra"][2]),
):
    original(artifact_id, root / filename, digest)
supplements = {}
for group, run_id in (("runtime",52900713467),("source-preservation",52900713435),("focused",52900713464)):
    run = publish.api(repo + f"actions/runs/{run_id}")
    assert run["conclusion"] == "success", group
    (job,) = publish.api(repo + f"actions/runs/{run_id}/jobs")["jobs"]
    name = f"2369-{group}" + ("" if group == "runtime" else "-final")
    (artifact,) = [a for a in publish.api(repo + f"actions/runs/{run_id}/artifacts")["artifacts"] if a["name"]==name]
    original(artifact["id"], raw / f"{group}.zip")
    supplements[group] = dict(run=run_id, attempt=job["run_attempt"], job_id=job["id"],
                              workflow_commit=run["head_sha"], artifact=artifact["id"],
                              sha256=artifact["digest"].removeprefix("sha256:"))
save(here / "supplement-receipts.json", supplements)
fail = root / "failed-2f783367"
(fail / "hosted-originals").mkdir(parents=True, exist_ok=True)
original(18297079510, fail / "hosted-originals/canonical-failed.zip", "76bde5ab15c59e91b4c6852614ebb0e7419b74d4d72058661c32c6f73d777a35")
publish.download(repo+"actions/jobs/163682980537/logs", fail/"product-decoded-original.log")
