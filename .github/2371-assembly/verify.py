"""Run the same native evidence validators before the operational publisher."""
import json
import os
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile
from tools.release import publish, guard_2371 as guard

results = Path(sys.argv[1])
raw = Path(os.environ["DTOS_ASSEMBLY"]) / "raw"
plan = json.loads(Path(".github/release-plans/2371.json").read_text())
assert guard.authorized(plan)
publish.verify_plan(plan)
publish.verify_runs(plan)
with tempfile.TemporaryDirectory() as work:
    work = Path(work)
    recovery = publish.materialize_recovery(plan, work)
    prior = publish.materialize_prior_evidence(plan, work)
    publish.verify_prior_evidence(prior, plan)
    visual = publish.verify_customer_acceptance(recovery, plan)
    guard.visual_origins(plan, recovery, raw / "canonical-original.zip", work)
    second = raw / "canonical-independent-original.zip"
    assert publish.verify_canonical(second, plan)["passed"]
    for method in (publish.verify_source_health_tests, publish.verify_customer_experience_tests,
                   publish.verify_acquisition_tests, publish.verify_normal_execution_tests,
                   publish.verify_franchise_progress_tests, publish.verify_capital_test_execution,
                   publish.verify_market_roster_tests, publish.verify_roster_source_scope_tests):
        method(second, plan)
    supplements = guard.inspect_supplements(plan, recovery)
    for method, prefix in [
            (publish.verify_acquisition_recovery, None),
            (publish.verify_completed_trade_cases, None),
            (publish.verify_franchise_progress_cases, None),
            (publish.verify_draft_capital, "local-capital-capture/"),
            (publish.verify_partner_history_links, "partner-history/"),
            (publish.verify_team_need_handoff, "team-need/"),
            (publish.verify_recommended_protections, "protections/"),
            (publish.verify_franchise_progress_browser, "feature/"),
            (publish.verify_completed_trade_browser, "feature/"),
            (publish.verify_source_health_tests, "source-preservation/"),
            (publish.verify_normal_execution_tests, "fixture-isolation/")]:
        if prefix:
            method(recovery, plan, prefix=prefix)
        else:
            method(recovery, plan)
    with ZipFile(recovery) as package:
        publish.verify_handoff(package.read("SCOUT_HANDOFF.md"), plan)
        for key, files, method in [
            ("local-preflight", ("result.json", "raw.log", "SHA256SUMS"), publish.verify_preflight),
            ("restoration-unused", ("evidence/result.json", "raw.log", "prior-study.zip", "SHA256SUMS"), publish.verify_restoration_unused),
            ("local-restoration-unused", ("evidence/result.json", "raw.log", "prior-study.zip", "SHA256SUMS"), publish.verify_actuals_restoration),
            ("local-resident-refresh", ("evidence/result.json", "raw.log", "SHA256SUMS"), publish.verify_resident_refresh),
        ]:
            archive = work / f"{key}.zip"
            publish.make_zip(archive, {name:package.read(f"{key}/{name}") for name in files})
            method(archive, plan)
    publish.write_json(results / "reassembly-verification.json", dict(
        passed=True, plan_seal=guard.seal(plan), visual=visual, supplements=supplements))
