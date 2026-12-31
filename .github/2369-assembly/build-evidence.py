"""Build deterministic release transport parts from verified originals."""
import argparse
import ast
import csv
import hashlib
import io
import os
import json
import subprocess
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from tools.release import guard_2369 as guard
from tools.release import publish

ROOT = Path(os.environ.get("DTOS_EVIDENCE_INPUT", "/dev/shm/2369"))
CURRENT = Path(os.environ.get("DTOS_ASSEMBLY", "/tmp/p8d/exception-2369"))
OUT = CURRENT / "tooling/.github/release-plans"
RAW = CURRENT / "raw"
DRAFT = 504904774


def record(name, source, dest):
    with ZipFile(source) as archive:
        for member in archive.namelist():
            if not member.startswith(name + "/") or member.endswith("/"):
                continue
            target = guard.supplement_destination(dest, member[len(name) + 1:])
            yield target, archive.read(member)


def parts(path, family):
    rows = []
    with path.open("rb") as stream:
        for i in range(1, 5):
            data = stream.read(64 * 1024**2)
            if not data:
                break
            part = OUT / f"2369-{family}-{i:03d}.part"
            part.write_bytes(data)
            rows.append(dict(path=f".github/release-plans/{part.name}", bytes=len(data), sha256=guard.sha(data)))
        assert stream.read(1) == b""
    assert sum(row["bytes"] for row in rows) == path.stat().st_size
    return rows


def payload_digest(data):
    return {"bytes": len(data), "sha256": guard.sha(data)}


def writer(path, items, manifest_path, manifest):
    seen = {}
    with ZipFile(path, "w", ZIP_DEFLATED, compresslevel=5) as archive:
        for name, raw in items:
            assert name not in seen, name
            if name.endswith(".png"):
                assert raw.startswith(b"\x89PNG\r\n\x1a\n"), name
            elif name.endswith(".pdf"):
                assert raw.startswith(b"%PDF-"), name
            elif name == "local-resident-refresh/inputs/projections.sqlite3":
                assert raw.startswith(b"SQLite format 3\x00")
                assert guard.sha(raw) == "43541f6a3c738d0ebeac0794cdfd7c009bd27f450816919315b824b512a7b708"
            elif name.endswith(".zip"):
                assert raw.startswith(b"PK\x03\x04"), name
                with ZipFile(io.BytesIO(raw)) as z:
                    assert z.testzip() is None, name
            else:
                assert not publish.TOKEN.search(raw), name
                raw.decode()
            seen[name] = payload_digest(raw)
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, raw)
        archive.writestr(manifest_path, json.dumps(manifest | {
            "files": [dict(name=name, **row) for name, row in seen.items()]
        }, indent=2) + "\n")
    publish.verify_zip(path)
    with ZipFile(path) as archive:
        assert set(archive.namelist()) == set(seen) | {manifest_path}
        assert all(payload_digest(archive.read(name)) == value for name, value in seen.items())
    return dict(bytes=path.stat().st_size, sha256=publish.digest(path), entries=len(seen))


def recovery_items():
    for group, entries in guard.GROUPS.items():
        original = RAW / (group + ".zip")
        for src, dst in entries.items():
            yield from record(src, original, dst)
        with ZipFile(original) as archive:
            for name in archive.namelist():
                if not name.endswith("/") and "/" not in name:
                    yield f"hosted-controllers/{group}/{name}", archive.read(name)
    with ZipFile(RAW / "normalized-visual.zip") as archive:
        for name in archive.namelist():
            yield name, archive.read(name)
    staged = ROOT / "staged"
    for name in ("standing-visuals.csv", "visual-review.csv", "field-assertions.csv", "coverage.csv",
                 "review-queue.csv", "ranking-recovery.json", "canonical-resources.json",
                 "product-test-counts.json", "final-report.md", "visual-receipts.json"):
        yield f"phase-8d/{name}", (staged / name).read_bytes()
    for file in ("2369-independent.yml", "2369-focused-final.yml", "2369-runtime.yml", "2369-source-preservation-final.yml"):
        yield "execution-exception/" + file, (CURRENT / file).read_bytes()
    for name in ("independent-canonical-receipt.json", "supplement-receipts.json"):
        yield "execution-exception/" + name, (CURRENT / name).read_bytes()
    yield "execution-exception/README.md", (CURRENT / "execution-exception.md").read_bytes()
    yield "SCOUT_HANDOFF.md", (CURRENT / "SCOUT_HANDOFF.md").read_bytes()


def prior_items():
    stage = ROOT / "staged"
    for path in list(stage.glob("prior-*.json")) + list(stage.glob("previous-product-*.json")):
        yield path.name, path.read_bytes()
    for path in (ROOT / "local-preflight.log", ROOT / "final-local-preflight.log", ROOT / "publisher-tests.log",
                 ROOT / "failed-2f783367/hosted-originals/canonical-failed.zip",
                 ROOT / "failed-2f783367/product-decoded-original.log"):
        yield path.name, path.read_bytes()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / "source.json").read_text())
    primary = json.loads((ROOT / "artifact-download-queue.json").read_text())
    original_bytes = sum(a["bytes"] for a in primary)
    runs = json.loads((ROOT / "validation-runs.json").read_text())["runs"]
    independent = json.loads((CURRENT / "independent-canonical-receipt.json").read_text())["artifact"]
    supplements = json.loads((CURRENT / "supplement-receipts.json").read_text())
    recovery, prior = RAW / "recovery-package.zip", RAW / "prior-attempts.zip"
    copies = {
        "recovery": writer(recovery, recovery_items(), "recovery-manifest.json", {"source": source}),
        "prior": writer(prior, prior_items(), "prior-manifest.json",
                        {k: source[k] for k in ("candidate","tree")} | {"scope": "prior-attempts-only"}),
    }
    check_bytes = original_bytes + independent["bytes"] + sum(row["bytes"] for row in copies.values())
    assert check_bytes < 512 * 1024**2, check_bytes
    draft = json.loads((CURRENT / "empty-draft.json").read_text())
    assert draft["id"] == DRAFT and draft["draft"] and draft["target_commitish"] == source["candidate"]
    metadata = guard.IDENTITY | dict(
        schema=1, finalized=True, draft_id=DRAFT, baseline_build=2368, baseline_commit=source["baseline"],
        baseline_version="1.22.153", previous_release_build=2368,
        baseline_snapshot_aliases=[dict(commit="e4000ee2eb1025b0f8b3363ed0bc52f000b63071", tree=source["baseline_tree"], pr=458)],
        expected_test_count=5189, artifacts=primary, runs=runs, independent=independent,
        hosted_supplements=supplements, capital_tests=14, market_roster_tests=21, roster_source_scope_tests=20,
        franchise_progress_tests=16, acquisition_tests=20, fixture_isolation_tests=10,
        customer_experience_test_ids=json.loads((ROOT / "customer-test-population-final.json").read_text())["test_ids"],
        source_health_test_ids=json.loads((ROOT / "source-health-test-inventory.json").read_text())["test_ids"],
        prior_jobs=[163683143028, 163666055160, 163666055101, 163669831787, 163669831401, 163672764617],
        prior_attempts=[{"id": n, "attempt": 1} for n in (52873050290,52868011386,52869133832,52869999442)],
        prior_runs=[],
        template_scope="Owner-authorized execution-location exception for v1.22.154 only. Two exact-source canonical runs on distinct GitHub runners.",
        recovery_file=".github/release-plans/2369-recovery.zip",
        prior_evidence_file=".github/release-plans/2369-prior.zip",
        recovery_sha256=copies["recovery"]["sha256"], prior_evidence_sha256=copies["prior"]["sha256"],
        recovery_parts=parts(recovery, "recovery"), prior_evidence_parts=parts(prior, "prior"),
    )
    publish.verify_plan(metadata)
    publish.verify_prior_evidence(prior, metadata)
    publish.verify_customer_acceptance(recovery, metadata)
    (OUT / "2369.json").write_text(json.dumps(metadata, indent=2) + "\n")
    code = CURRENT / "tooling/tools/release/guard_2369.py"
    text = code.read_text()
    import re
    code.write_text(re.sub(r'^SEALED_PLAN = "[^"]+"$', f'SEALED_PLAN = "{guard.seal(metadata)}"', text, count=1, flags=re.M))
    print(json.dumps({"archives": copies, "combined_before_generated_receipts": check_bytes,
                      "plan_seal": guard.seal(metadata)}, indent=2))


if __name__ == "__main__":
    main()
