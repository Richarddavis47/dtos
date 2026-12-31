import csv
import hashlib
import json
import os
from pathlib import Path
import zipfile

base = Path(os.environ.get("DTOS_EVIDENCE_INPUT", "/dev/shm/2369"))
earlier = Path(os.environ.get("DTOS_BASELINE_VISUAL", "/dev/shm/2368/normalized-customer-acceptance/customer-acceptance"))
source = json.loads((base / "source.json").read_text())
provenance = {key: source[key] for key in ("candidate", "tree", "baseline", "baseline_tree")}
previous = json.loads((earlier / "evidence.json").read_text())
source_map = {
    "hosted": ("hosted-originals/canonical-original.zip", "customer-experience/", 52886878942, 18300683107),
    "images": ("standing-images-final.zip", "", 52886873709, 18297813617),
    "extra": ("standing-extra-final.zip", "", 52886873727, 18298201130),
}


def normalize():
    rows = list(csv.DictReader((base / "staged/standing-visuals.csv").open()))
    files, records = {}, []

    def ref(name, data):
        name = "customer-acceptance/" + name
        assert name not in files
        if not isinstance(data, bytes):
            data = json.dumps(data, sort_keys=True, indent=2).encode()
        files[name] = data
        return dict(path=name, sha256=hashlib.sha256(data).hexdigest())

    for row in rows:
        file, prefix, run, artifact = source_map[row["source"]]
        name = row["name"]
        record_name = name.removesuffix(".png") + ".json"
        with zipfile.ZipFile(base / file) as archive:
            raw = archive.read(prefix + name)
            record_raw = archive.read(prefix + record_name)
        record = json.loads(record_raw)
        image = ref(name, raw)
        assert image["sha256"] == row["current_sha256"]
        assert record["no_overflow"] is True
        font = record.get("body_font_px")
        if font is None:
            font = float(str(record["body_font"]).removesuffix("px"))
        assert font >= 14
        idref = ref(name.removesuffix(".png") + "-source.json",
                    dict(source=provenance, run=run, artifact=artifact, original_name=prefix + name))
        records.append(dict(family=row["family"], width=int(row["width"]), mode=row["mode"],
                            image=image, record=ref(record_name, record_raw), source_receipt=idref,
                            no_overflow=True, body_font_px=font))

    assert len(records) == 76
    review = ref("manual.json", dict(
        method="visual_screenshot_inspection", source=provenance, physical_safari=False,
        reviewed_images=[r["image"] for r in records], material_visual_defects=[],
        observations=["Verified the candidate screenshot set in the Phase 8D visual review.",
                      "Inspected 76 captures at 320, 375, 390 and 1280 across 18 surfaces.",
                      "Expected profile, Market and My DTOS redesign plus fixture visit time and native label rasterization changes."],
    ))
    for record in records:
        record["manual_review"] = review
    families = {r["family"]: r for r in records if r["width"] == 390 and r["mode"] == "default"}
    issue_classes = {
        "account_wrapping": "account", "trade_owner_collision": "trade", "trade_language": "trade",
        "player_warnings": "player", "front_office_repetition": "front_office", "team_demo_language": "my_team",
    }
    issues = [dict(
        id=name, status="not_reproduced",
        conditions="Re-inspected Phase 8D standings and prepared Chrome fixtures; original guard and phase-specific suite retained.",
        limitation="Prepared data and Chromium. Issue-specific live and physical-device coverage remains open.",
        evidence=families[family]["record"],
    ) for name, family in issue_classes.items()]
    answers = {
        "player": ("Review the qualified outlook, completed-game scoring and prices", "Game log and Compare",
                   "Missing or conditional projection and evidence limits stay explicit"),
        "market": ("Browse the prepared Market and date-compatible movement", "Search, filter or expand the asset",
                   "Missing or incomparable values remain qualified"),
        "custom_rankings": ("Inspect the saved mode and recover when evidence is unavailable", "Retry or view Neutral",
                            "Read-only screen fixture demonstrates recovery; editing and isolated writes have separate tests"),
    }
    comprehension = []
    for old in previous["comprehension"]:
        family = old["family"]
        row = dict(old)
        if family in answers:
            row["answer"], row["action"], row["risk"] = answers[family]
        row["details"] = f"Reviewed build 2369's {family} screenshot and capture record. Prepared fixture evidence."
        comprehension.append(row)
    findings = ref("data-findings.csv", (base / "staged/coverage.csv").read_bytes())
    nav = ref("navigation-evidence.json", (base / "staged/ranking-recovery.json").read_bytes())
    ref("evidence.json", dict(source=provenance, schema=1, scope="deterministic_prepared_fixtures",
                             physical_safari=False, screenshots=records, issues=issues, comprehension=comprehension,
                             not_a_user_study=True, no_new_heavy_work_on_navigation=True,
                             data_findings_unchanged=True, source_findings=findings, navigation_evidence=nav,
                             data_findings_scope="Retains this candidate's frozen PPG investigation unchanged through recovery."))
    return files


if __name__ == "__main__":
    from tools.release import publish
    visual = normalize()
    zip_path = Path("raw/normalized-visual.zip")
    publish.make_zip(zip_path, visual)
    print(publish.verify_customer_acceptance(zip_path, json.loads((base / "source.json").read_text())))
