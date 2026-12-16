"""Matched disposable Trade Calculator screenshots and bounded evaluator cost."""
import json
import logging
import os
from pathlib import Path

from app_metadata import BUILD_NUMBER
from resource import RUSAGE_SELF, getrusage
from statistics import median
from time import perf_counter
from unittest.mock import patch

from tests import test_trade_decision_http_browser as browser_fixtures
from tests import test_trade_endorsement_integrity as endorsement

OUT = Path(os.environ["DTOS_PLANNING_OUTPUT"])
candidate = Path("/app/tests/test_personalized_trade_behavior.py").exists()
logging.basicConfig(level=logging.ERROR)
release_source = json.loads(Path("/evidence/source.json").read_text())
assert BUILD_NUMBER in (release_source["build"] - 1, release_source["build"])
source_commit = release_source["candidate" if BUILD_NUMBER == release_source["build"] else "baseline"]
label = "after" if BUILD_NUMBER == release_source["build"] else "before"

fixture = endorsement.EndorsementIntegrityTests()
fixture.setUp()
harness = browser_fixtures.DecisionHTTPBrowserTests()
harness.setUp()


def price_and_fit(result):
    evidence = result["dimensions"]["league_partner_context"]
    return {
        "sent": result["values"]["sent"],
        "received": result["values"]["received"],
        "legal": result["legal"],
        "recommendation": result["recommendation"],
        "generated_trade_eligible": result["generated_trade_eligible"],
        "active_delta": result["dimensions"]["strategic_fit"]["active"]["production_evidence"]["mean_weekly_delta"],
        "partner_delta": result["dimensions"]["strategic_fit"]["partner"]["production_evidence"]["mean_weekly_delta"],
        "past_deals": evidence.get("package_history_match"),
        "history_ordering_match": evidence.get("manager_ordering_match"),
        "concern": evidence.get("current_cost"),
        "json_bytes": len(json.dumps(result).encode()),
    }


try:
    fixture.configure(sent=400, received=400, delta=4, spare_qb=False)
    for i, team in enumerate(fixture.data["teams"], 1):
        team["owner_id"] = f"fixture-owner-{i}"
    fixture.data["teams"][1]["team_name"] = "A Very Long Recorded Counterparty Franchise Name"
    fixture.publisher.publish()
    if candidate:
        from tests.test_personalized_trade_behavior import publish, trade

        rows = [trade(i, incoming=("P123",), positions=("QB",), incoming_ages=(30,)) for i in range(6)]
        publish(fixture.data, rows)
    harness.data, harness.f = fixture.data, fixture.publisher
    durations = []
    for _ in range(20):
        start = perf_counter()
        result = fixture.evaluate(strategy="RETOOL")
        durations.append(round((perf_counter() - start) * 1000, 3))
    recorded = price_and_fit(result)
    assert (recorded["sent"], recorded["received"], recorded["active_delta"], recorded["partner_delta"]) == (400, 400, 4, 8)
    if candidate:
        assert "6 of 6 recent" in recorded["past_deals"]
        assert recorded["history_ordering_match"]
        original_qb = fixture.publisher.points["2qb"]
        fixture.publisher.points["2qb"] = 28
        fixture.publisher.publish()
        publish(fixture.data, rows)
        changed_need = price_and_fit(fixture.evaluate(strategy="RETOOL"))
        assert changed_need["past_deals"] == recorded["past_deals"]
        fixture.publisher.points["2qb"] = original_qb
        fixture.publisher.publish()
        publish(fixture.data, rows)
    else:
        changed_need = None
    browser = []
    with patch("services.trade_intelligence._trade_projection_service", return_value=fixture.publisher.reader):
        with patch("src.core.projection_intelligence.projection_service", fixture.publisher.reader):
            for width, height in [(320, 500), (390, 720), (430, 860), (1280, 850)]:
                with harness.browser(width, height) as page:
                    harness.ready(page)
                    page.select_option("#trade-partner", "2")
                    page.select_option("#trade-strategy", "RETOOL")
                    harness.select(page, "sent", "1q")
                    harness.select(page, "received", "2w")
                    page.get_by_role("button", name="Evaluate Trade", exact=True).click()
                    result_block = page.locator("#trade-result")
                    result_block.get_by_text("400", exact=False).first.wait_for()
                    original_count = len(harness.responses)
                    page.screenshot(path=OUT / f"{label}-matched-trade-{width}.png", full_page=True)
                    disclosure = page.locator("summary").filter(
                        has_text="Why this partner?" if candidate else "Both teams · depth, costs and conditions"
                    ).first
                    disclosure.focus()
                    disclosure.press("Enter")
                    assert disclosure.evaluate("el => el.parentElement.open")
                    assert len(harness.responses) == original_count
                    assert page.evaluate("document.documentElement.scrollWidth") <= width
                    page.screenshot(path=OUT / f"{label}-matched-trade-expanded-{width}.png", full_page=True)
                    browser.append({
                        "width": width, "height": height, "post_count": original_count,
                        "response_ms": harness.measurements[-1]["http_ms"],
                        "expanded": disclosure.locator("..").inner_text(),
                        "overflows": page.evaluate("document.documentElement.scrollWidth > innerWidth"),
                    })
    report = {
        "source": source_commit, "build": BUILD_NUMBER,
        "surface": "disposable authenticated fixture through real application router",
        "recorded": recorded, "changed_only_current_need": changed_need,
        "browser": browser, "evaluation_times_ms": durations,
        "median_evaluation_ms": median(durations), "peak_process_rss_kib": getrusage(RUSAGE_SELF).ru_maxrss,
        "provider_transport": "network disabled and approved prepared projection reader fixture",
    }
    (OUT / f"{label}-trade-behavior-study.json").write_text(json.dumps(report, indent=2) + "\n")
finally:
    harness.doCleanups()
    fixture.doCleanups()
