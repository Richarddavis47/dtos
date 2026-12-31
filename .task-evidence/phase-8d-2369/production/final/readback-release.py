"""Independently rehash every draft or immutable attachment before recording approval."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

REPO = "repos/Richarddavis47/dtos/"
RELEASE = 504904774
CANDIDATE = "fff1623d450c7c820aff35d0010974e6cd7dbd48"
TREE = "b567566906e67b1ed0d0fa8b3119fc0843aeb414"
BASELINE = "9b552ef8969ab43379f795087f26ec1cafed8f1a"
EXPECTED_TAG = "v1.22.154"


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", REPO + path]))


def readback(item):
    name = item["name"]
    assert Path(name).name == name and item["state"] == "uploaded"
    cmd = ["gh", "api", REPO + "releases/assets/" + str(item["id"]), "--header", "Accept: application/octet-stream"]
    hasher, size, kept = sha256(), 0, bytearray()
    keep = name in {"SHA256SUMS", "evidence-manifest.json", "VALIDATION.json"}
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        assert proc.stdout is not None
        while chunk := proc.stdout.read(1024 * 1024):
            size += len(chunk)
            hasher.update(chunk)
            if keep:
                assert size < 16 * 1024**2
                kept.extend(chunk)
        assert proc.wait() == 0, f"Could not download release attachment {name}"
    digest = hasher.hexdigest()
    assert size == item["size"] and "sha256:" + digest == item["digest"], name
    print("Verified release attachment", name, size, flush=True)
    return dict(name=name, bytes=size, sha256=digest), bytes(kept)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("prepare","publish"))
    parser.add_argument("--run", type=int, required=True)
    parser.add_argument("--certificate", type=Path, required=True)
    parser.add_argument("--publisher", required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    run = api(f"actions/runs/{args.run}")
    assert run["status"] == "completed" and run["conclusion"] == "success"
    assert run["head_sha"] == args.publisher and run["event"] == "workflow_dispatch"
    assert run["actor"]["login"] == "Richarddavis47" and run["head_branch"] == "release/2369-actions-publisher"
    artifacts = api(f"actions/runs/{args.run}/artifacts")["artifacts"]
    artifact, = [a for a in artifacts if a["name"] == f"guarded-release-2369-{args.stage}-{args.run}" and not a["expired"]]
    assert args.certificate.stat().st_size == artifact["size_in_bytes"]
    assert "sha256:" + sha256(args.certificate.read_bytes()).hexdigest() == artifact["digest"]
    with ZipFile(args.certificate) as package:
        assert package.testzip() is None
        cert = json.loads(package.read("publication.json"))
        outcome = json.loads(package.read("outcome.json"))
    assert outcome["passed"] is True and cert["operation"] == args.stage
    assert cert["publisher"] == args.publisher and cert["candidate"] == CANDIDATE and cert["tree"] == TREE
    assert cert["release_id"] == RELEASE
    release = api(f"releases/{RELEASE}")
    pr = api("pulls/459")
    main_meta = api("commits/main")
    assert pr["head"]["sha"] == CANDIDATE and release["tag_name"] == EXPECTED_TAG
    if args.stage == "prepare":
        assert release["draft"] and not release["immutable"] and cert["draft"] and not pr["merged"]
        assert release["target_commitish"] == CANDIDATE and cert["main"] == main_meta["sha"] == BASELINE
    else:
        assert not release["draft"] and release["immutable"] and not cert["draft"] and pr["merged"]
        assert cert["main"] == pr["merge_commit_sha"] == main_meta["sha"] == release["target_commitish"]
        assert main_meta["commit"]["tree"]["sha"] == TREE
        object_ref = api(f"git/ref/tags/{EXPECTED_TAG}")["object"]
        if object_ref["type"] == "tag":
            object_ref = api("git/tags/" + object_ref["sha"])["object"]
        assert object_ref["type"] == "commit" and object_ref["sha"] == main_meta["sha"]

    reads = {r["name"]: r for r in cert["attachments"]}
    assert len(reads) == len(release["assets"]) == len(cert["attachments"])
    with ThreadPoolExecutor(max_workers=3) as workers:
        observations = list(workers.map(readback, release["assets"]))
    attachments = {row["name"]: row for row, _ in observations}
    retained = {row["name"]: raw for row, raw in observations if raw}
    assert attachments == reads
    listed = dict(line.split("  ",1)[::-1] for line in retained["SHA256SUMS"].decode().splitlines())
    assert listed == {n: r["sha256"] for n,r in reads.items() if n != "SHA256SUMS"}
    manifest = json.loads(retained["evidence-manifest.json"])
    assert manifest["candidate"] == CANDIDATE and manifest["tree"] == TREE
    assert {row["name"]:row for row in manifest["files"]} == {
        n:row for n,row in reads.items() if n not in {"evidence-manifest.json","SHA256SUMS"}}
    for source in plan["artifacts"]:
        check = reads[source["file"]]
        assert (check["bytes"],check["sha256"])==(source["bytes"],source["sha256"])
    assert reads["canonical-independent-original.zip"]["sha256"] == plan["independent"]["sha256"]
    assert reads["Customer-Experience.zip"]["sha256"] == plan["recovery_sha256"]
    assert reads["Prior-attempts.zip"]["sha256"] == plan["prior_evidence_sha256"]
    validation = json.loads(retained["VALIDATION.json"])
    assert validation["candidate"] == CANDIDATE and validation["tree"] == TREE
    assert validation["canonical_arrangement"]["canonical_execution_count"] == 2
    assert validation["canonical_arrangement"]["local_canonical_executed"] is False
    args.receipt.write_text(json.dumps(dict(
        stage=args.stage, run=args.run, draft=release["draft"], immutable=release["immutable"], publisher=args.publisher,
        candidate=CANDIDATE, tree=TREE, main=main_meta["sha"], verified_at=datetime.now(timezone.utc).isoformat(),
        release_id=RELEASE, release_url=release["html_url"], certificates=cert, attachments=list(attachments.values()),
    ), indent=2) + "\n")
    print("Verified every attachment", len(attachments))


if __name__ == "__main__":
    main()
