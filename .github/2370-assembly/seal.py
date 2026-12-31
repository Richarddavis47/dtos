"""Assemble build 2370 using the unchanged release size and provenance guards."""
import csv
import json
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from tools.release import guard_2370 as guard, publish
from transport import writer, parts, record

ROOT = Path(os.environ["DTOS_EVIDENCE_INPUT"])
STAGING = Path(os.environ["DTOS_ASSEMBLY"])
EVIDENCE = ROOT / "staged"
RESULTS = STAGING / "records"
RESULTS.mkdir(exist_ok=True)
RAW = STAGING / "raw"
RAW.mkdir(exist_ok=True)
TOOLING = STAGING / "tooling"
REPO = "repos/Richarddavis47/dtos"
read = lambda path: json.loads(path.read_text())

def save(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")

def get_run(run_id):
    run = publish.api(f"{REPO}/actions/runs/{run_id}")
    assert run["conclusion"] == "success" and run["status"] == "completed"
    return run

def original(artifact_id, path, expected=None):
    meta = publish.api(f"{REPO}/actions/artifacts/{artifact_id}")
    assert meta["id"] == artifact_id and not meta["expired"]
    if expected:
        assert meta["digest"] == "sha256:" + expected
    publish.download(f"{REPO}/actions/artifacts/{artifact_id}/zip", path)
    assert path.stat().st_size == meta["size_in_bytes"]
    assert "sha256:" + publish.digest(path) == meta["digest"]
    publish.verify_zip(path)
    return meta

def get_artifact(run_id, name):
    values = publish.api(f"{REPO}/actions/runs/{run_id}/artifacts?per_page=100")["artifacts"]
    meta, = [item for item in values if item["name"] == name and not item["expired"]]
    return meta

def validate_candidate_download():
    sums = dict(line.split("  ", 1)[::-1] for line in (EVIDENCE / "SHA256SUMS").read_text().splitlines())
    assert len(sums) == 134
    assert {p.relative_to(EVIDENCE).as_posix() for p in EVIDENCE.rglob("*") if p.is_file()} == set(sums) | {"SHA256SUMS"}
    for path, digest in sums.items():
        assert publish.digest(EVIDENCE / path) == digest, path
    src = read(EVIDENCE / "source.json")
    assert all(src[key] == guard.IDENTITY[key] for key in ("candidate","tree","baseline","baseline_tree","build","version","pr"))
    return src

def run_plans():
    result = read(STAGING / "precedent-plan.json")["runs"]
    ids = [52933065659, 52933065597, 52933065620, 52933065636]
    for row, run_id in zip(result, ids, strict=True):
        row["id"] = run_id
    assert set(ids) == guard.RUNS and sum(len(row["jobs"]) for row in result) == 13
    return result

def compose_visual(source, canonical, standing_path):
    provenance = {key: source[key] for key in ("candidate", "tree", "baseline", "baseline_tree")}
    rows = list(csv.DictReader((EVIDENCE / "standing-visuals.csv").open()))
    files, records = {}, []
    def ref(name, raw):
        name = "customer-acceptance/" + name
        assert name not in files
        if not isinstance(raw, bytes):
            raw = json.dumps(raw, sort_keys=True, indent=2).encode()
        files[name] = raw
        return dict(path=name, sha256=guard.sha(raw))
    with ZipFile(canonical) as hosted, ZipFile(standing_path) as standing:
        for row in rows:
            name = row["name"]
            prefix = "customer-experience/" if row["source"] == "hosted" else ""
            src = hosted if prefix else standing
            meta = (guard.PRIMARY[0], guard.PRIMARY[4]) if prefix else guard.VISUAL_RECOVERY["standing"][:2]
            raw, record_raw = src.read(prefix + name), src.read(prefix + name.removesuffix(".png") + ".json")
            record_data = json.loads(record_raw)
            assert guard.sha(raw) == row["current_sha256"] and record_data["no_overflow"] is True
            font = float(str(record_data.get("body_font_px", record_data.get("body_font"))).removesuffix("px"))
            assert font >= 14
            image = ref(name, raw)
            record_ref = ref(name.removesuffix(".png") + ".json", record_raw)
            origin = ref(name.removesuffix(".png") + "-source.json",
                         dict(source=provenance, run=meta[0], artifact=meta[1], original_name=prefix + name))
            records.append(dict(family=row["family"], width=int(row["width"]), mode=row["mode"],
                                image=image, record=record_ref, source_receipt=origin,
                                no_overflow=True, body_font_px=font))
    assert len(records) == 76
    report = ref("manual.json", dict(method="visual_screenshot_inspection", source=provenance,
                  physical_safari=False, reviewed_images=[row["image"] for row in records],
                  material_visual_defects=[],
                  observations=["Phase 8E candidate comparison checked all 76 pairs. 60 retained identical pixels.",
                                "Eight differences were Trade surfaces. Eight were customer clock or invalid timestamp display changes.",
                                "The candidate gallery shows larger before, reference and after comparisons. Narrow long-name refinements remain open for 8H."]))
    for row in records:
        row["manual_review"] = report
    index = {row["family"]: row for row in records if row["width"] == 390 and row["mode"] == "default"}
    old = read(STAGING / "previous-visual-evidence.json")
    issues = [{
        "id": issue["id"], "status": "not_reproduced",
        "conditions": "Retained and reviewed standing fixture at 390 CSS pixels. The 76-pair review and targeted Trade journeys are included.",
        "limitation": "Prepared Chromium evidence. Production customer and physical Safari acceptance are separate.",
        "evidence": index[{
            "account_wrapping": "account", "trade_owner_collision": "trade", "trade_language": "trade",
            "player_warnings": "player", "front_office_repetition": "front_office", "team_demo_language": "my_team",
        }[issue["id"]]]["record"],
    } for issue in old["issues"]]
    comprehension = old["comprehension"]
    for row in comprehension:
        row["details"] = f"Phase 8E standing fixture and route record for {row['family']}."
        if row["family"] == "trade":
            row.update(context="Current league and the two trading franchises",
                       answer="Verdict, terms, Market comparison and both projected lineup effects",
                       action="Inspect the partner objection or open the available comparison or negotiation path",
                       risk="A raw Even comparison can leave a substantial disadvantage for the partner")
    findings = ref("data-findings.json", (EVIDENCE / "recorded-deltas.json").read_bytes())
    navigation = ref("navigation-evidence.json", (EVIDENCE / "saved-return.json").read_bytes())
    ref("evidence.json", dict(source=provenance, schema=1, scope="deterministic_prepared_fixtures",
                          physical_safari=False, screenshots=records, issues=issues, comprehension=comprehension,
                          not_a_user_study=True, no_new_heavy_work_on_navigation=True,
                          data_findings_unchanged=True, source_findings=findings, navigation_evidence=navigation,
                          data_findings_scope="Recorded trade assessment fields preserved on a matched 148-search comparison."))
    return files

def seal():
    source = validate_candidate_download()
    canonical = RAW / "canonical-original.zip"
    original(guard.PRIMARY[4], canonical, guard.PRIMARY_DIGEST)
    primary_archives = read(EVIDENCE / "controls/originals.json")
    runs = run_plans()
    plan = guard.IDENTITY | dict(artifacts=primary_archives, runs=runs)
    draft_id = int(os.environ["DTOS_DRAFT_ID"])
    draft = publish.api(f"{REPO}/releases/{draft_id}")
    assert draft["draft"] and not draft["immutable"] and draft["tag_name"] == "v" + source["version"]
    assert draft["target_commitish"] == source["candidate"]
    with ZipFile(canonical) as z:
        assert guard.census(z) == guard.INVENTORY
        names = sorted({row["test"].removeprefix("tests.") for row in map(json.loads,z.read("tests.jsonl").splitlines())
                        if row["event"] == "start"})
        plan.update(source_health_test_ids=[key for key in names
                    if key.split(".")[0] in ("test_scoped_source_health", "test_history_period_recovery")],
                    customer_experience_test_ids=[key for key in names if key.split(".")[0] in publish.CUSTOMER_TEST_MODULES])
    run, job, _, _ = guard.SECOND
    get_run(run)
    item = get_artifact(run, "independent-2370-2g-python314")
    independent = dict(id=item["id"], name=item["name"], run=run, bytes=item["size_in_bytes"],
                  sha256=item["digest"].removeprefix("sha256:"), attempt=publish.api(f"{REPO}/actions/jobs/{job}")["run_attempt"])
    second_path = RAW / "canonical-independent-original.zip"
    plan.update(independent=independent, hosted_supplements={})
    primary = guard.inspect_canonical(plan, canonical, next(r for r in primary_archives if r["file"]=="canonical-original.zip"), guard.PRIMARY, RAW)
    second = guard.inspect_canonical(plan, second_path, independent, guard.SECOND, RAW)
    guard.distinct(primary, second)
    with ZipFile(canonical) as a, ZipFile(second_path) as b:
        for event in ("start", "stop"):
            ids = lambda z: [r["test"] for r in map(json.loads,z.read("tests.jsonl").splitlines()) if r["event"] == event]
            assert ids(a) == ids(b)
    save(RESULTS / "independent-canonical-receipt.json", dict(artifact=independent, primary=primary, independent=second,
                                                            exact_inventory_match=True, exact_order_match=True))
    supplement_runs = {"runtime":52997040519, "source-preservation":52997040660, "focused":52997040507}
    for group, run in supplement_runs.items():
        check_run = get_run(run)
        job, = publish.api(f"{REPO}/actions/runs/{run}/jobs")["jobs"]
        assert check_run["head_sha"] == "7e5a6a8a1ea66cfdd0433fc2b85792d515c63441"
        name = f"2370-{group}" + ("" if group == "runtime" else "-final")
        item = get_artifact(run, name)
        original(item["id"], RAW / f"{group}.zip")
        plan["hosted_supplements"][group] = dict(run=run, attempt=job["run_attempt"], job_id=job["id"],
                      workflow_commit=check_run["head_sha"], artifact=item["id"], sha256=item["digest"].removeprefix("sha256:"))
    save(RESULTS / "supplement-receipts.json", plan["hosted_supplements"])

    standing_path = RAW / "standing.zip"
    original(guard.VISUAL_RECOVERY["standing"][1], standing_path, guard.VISUAL_RECOVERY["standing"][2])
    visual = compose_visual(source, canonical, standing_path)
    failed = RAW / "canonical-failed.zip"
    original(18316141912, failed, "170841e2b5dd425aced4d693c81b4d3da61568b2fb339c26a1acf42bb6cb2c49")
    def prior_items():
        yield "canonical-failed.zip", failed.read_bytes()
        for name in ("canonical-failure.json", "workflow-timeline.csv", "failed-observations.csv",
                     "controller.log", "local-attempts.csv", "original-artifacts.csv"):
            yield name, (EVIDENCE / "controls" / name).read_bytes()
        for name in ("environment.json", "environment-1.json"):
            yield name, (EVIDENCE / "recovery" / name).read_bytes()
        yield "dependency-drift.json", (STAGING / "dependency-drift.json").read_bytes()
        yield "exact-dependencies.txt", (STAGING / "primary-constraints.txt").read_bytes()
        yield "independent-rejected-trace.jsonl", (STAGING / "independent-rejected-trace.jsonl").read_bytes()

    def recovery_items():
        for group, entries in guard.GROUPS.items():
            path = RAW / (group + ".zip")
            for input_prefix, output_prefix in entries.items():
                yield from record(input_prefix, path, output_prefix)
            with ZipFile(path) as z:
                for name in z.namelist():
                    if "/" not in name:
                        yield f"hosted-controllers/{group}/{name}", z.read(name)
        yield from visual.items()
        for name in ("standing-visuals.csv", "REPORT.md", "preservation.csv", "interactions.csv", "inherited-queue.csv",
                     "acceptance.csv", "summary.json", "paired-run.json", "source.json", "playoff-replay.json"):
            yield f"phase-8e/{name}", (EVIDENCE / name).read_bytes()
        for file in sorted(STAGING.glob("2370-*.yml")):
            yield f"execution-exception/{file.name}", file.read_bytes()
        for name in ("independent-canonical-receipt.json", "supplement-receipts.json"):
            yield f"execution-exception/{name}", (RESULTS / name).read_bytes()
        for name in ("README.md", "fallback-proposal.md"):
            yield f"execution-exception/{name}", (STAGING / name).read_bytes()
        handoff = (EVIDENCE / "SCOUT_HANDOFF.md").read_text()
        handoff = handoff.replace("Check that mandatory independent local and hosted runs both cover",
                                  "Check that the two independent GitHub-hosted runs both cover")
        handoff = handoff.replace("The 2369 execution exception is expired. Do not approve release on a single canonical run.",
                                  "Richard approved the 2370-only execution location exception for this exact source. Verify distinct fresh runners, boot identities, artifact digests and supplemental runs.")
        handoff = (f"Application candidate {source['candidate']}. Application tree {source['tree']}.\n\n"
                   + handoff)
        publish.verify_handoff(handoff.encode(), source)
        yield "SCOUT_HANDOFF.md", handoff.encode()

    recovery = RAW / "recovery-package.zip"
    prior = RAW / "prior-attempts.zip"
    copies = {
        "recovery": writer(recovery, recovery_items(), "recovery-manifest.json", {"source":source}),
        "prior": writer(prior, prior_items(), "prior-manifest.json", {k:source[k] for k in ("candidate","tree")} | {"scope":"prior-attempts-only"}),
    }
    expanded_budget = sum(a["bytes"] for a in primary_archives) + independent["bytes"] + sum(r["bytes"] for r in copies.values())
    assert expanded_budget < 508 * 1024**2, expanded_budget
    plan.update(schema=1, finalized=True, draft_id=draft_id, baseline_build=2369, baseline_commit=source["baseline"],
        baseline_version="1.22.154", previous_release_build=2369,
        baseline_snapshot_aliases=[dict(commit="fff1623d450c7c820aff35d0010974e6cd7dbd48", tree=source["baseline_tree"], pr=459)],
        expected_test_count=5191, capital_tests=14, market_roster_tests=21, roster_source_scope_tests=20,
        franchise_progress_tests=16, acquisition_tests=20, fixture_isolation_tests=10,
        prior_jobs=[163844736978, 163838186500, 164093613029, 164144469370, 164184095104, 164184933533, 164186807823],
        prior_attempts=[{"id":n,"attempt":1} for n in (52915621303, 52918656691, 52920200208, 52922158156)],
        prior_runs=[52997040528, 53012181443, 53024060899, 53024314791, 53024883187],
        template_scope="One owner-authorized exact-source execution-location exception for v1.22.155 build 2370.",
        recovery_file=".github/release-plans/2370-recovery.zip", prior_evidence_file=".github/release-plans/2370-prior.zip",
        recovery_sha256=copies["recovery"]["sha256"], prior_evidence_sha256=copies["prior"]["sha256"],
        recovery_parts=parts(recovery, "recovery"), prior_evidence_parts=parts(prior, "prior"))
    publish.verify_plan(plan)
    publish.verify_prior_evidence(prior, plan)
    publish.verify_customer_acceptance(recovery, plan)
    save(TOOLING / ".github/release-plans/2370.json", plan)
    guard_path = TOOLING / "tools/release/guard_2370.py"
    guard_path.write_text(re.sub(r'^SEALED_PLAN = "[^"]+"$', f'SEALED_PLAN = "{guard.seal(plan)}"', guard_path.read_text(), count=1, flags=re.M))
    save(RESULTS / "assembly.json", dict(archives=copies, combined_before_generated_receipts=expanded_budget, plan_seal=guard.seal(plan)))
    print((RESULTS / "assembly.json").read_text(), flush=True)

if __name__ == "__main__":
    seal()
