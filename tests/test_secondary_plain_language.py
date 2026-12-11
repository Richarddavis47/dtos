"""Secondary-page evidence language on the actual rendered routes."""
from dataclasses import replace

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit
import os

from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from components.commissioner import front_office_summary
from routes.fois import create_fois_router
from routes.hq import create_hq_router
from routes.valuation import create_valuation_router
from src.core.fois.engine import FOISEngine
from src.core.fois.facts import FOISFacts, SeasonResult
from src.core.fois.repository import FOISRepository
from src.core.fois.service import FOISService
from src.core.intelligence.confidence import calculate_confidence
from src.core.intelligence.evidence import UnifiedEvidence
from tests.test_commissioner import CommissionerDeskTests
from tools.validation.browser_runtime import launch_chromium

STAMP = "2026-11-20T13:00:00+00:00"
PAGES = ("/fois", "/fois/gms/retained", "/commissioner", "/brain", "/valuation/calibration")


def fixture_pages(name, superflex):
    from dtos_app import page

    fixture = CommissionerDeskTests()
    fixture.setUp()
    data = fixture.data
    data["league"].update(name=f"{name} fixture", roster_positions=["QB", "RB", "WR", "TE"] + (
        ["SUPER_FLEX", "BN"] if superflex else ["FLEX", "BN"]))
    data["players"]["a-qb"].update(full_name="Fixture QB", position="QB")
    data["normalized_players"] = data["players"]
    state = {"data": data, "last_sync": STAMP}
    if not superflex:
        data["valuation_intelligence"] = {
            "availability": "available", "generated_at": STAMP,
            "assets": {"player:a-qb": {}}, "asset_count": 1, "diagnostics": {},
            "summary": {"average_coverage": 55, "average_confidence": 62, "average_agreement": 0},
        }
    view = fixture.build(data=data)
    evidence = (UnifiedEvidence("Team evidence", "prepared input", "Observed", "A roster input is recorded.", 1, True),)
    confidence = calculate_confidence(evidence, providers=4, market_available=True, sample_size=4)
    view["unified_recommendation"] = replace(
        view["unified_recommendation"], title="Additional evidence needed", confidence=confidence,
        recommendation="Review the acquisition-price relationship and available evidence; long-term intrinsic improvement is unavailable.",
    )
    with TemporaryDirectory() as folder:
        repository = FOISRepository(Path(folder) / "grades.sqlite3")
        service = FOISService(repository)
        for gm in ("retained", "current"):
            facts = FOISFacts(
                "league-1", f"franchise-{gm}", f"owner-{gm}",
                (SeasonResult(2025, 8, 6, 3, league_size=10),),
                gm_id=gm, gm_name=f"{gm.title()} manager",
            )
            grade = replace(FOISEngine().evaluate(facts), generated_at=STAMP)
            if gm == "retained":
                grade = replace(grade, evidence_state="retained_not_revalidated", evidence_integrity_version=None)
            repository.save(grade, gm)
        app = FastAPI()
        app.include_router(create_fois_router(service=service, require_data=lambda: data, page=page))
        app.include_router(create_hq_router(ensure_fresh=AsyncMock(), require_data=lambda: data, page=page,
                                           state=state, league_id="league-1"))
        app.include_router(create_valuation_router(ensure_fresh=AsyncMock(), require_data=lambda: data,
                                                  state=state, page=page))
        with (patch("routes.hq.build_commissioner_desk", return_value=view),
              patch.object(service, "generate", side_effect=AssertionError("render should not regrade")),
              TestClient(app) as client):
            pages = {}
            for path in PAGES:
                response = client.get(path)
                response.raise_for_status()
                pages[path] = response.text
        return pages, view


def inspect_browser(test=None):
    out = os.environ.get("DTOS_SECONDARY_EVIDENCE")
    with sync_playwright() as playwright:
        browser = launch_chromium(playwright, headless=True)
        for league, superflex in (("Day Traders", True), ("Granite Gridiron", False)):
            pages, view = fixture_pages(league, superflex)
            assert view["unified_recommendation"].confidence.score == 86
            for width in (320, 390):
                page = browser.new_page(viewport={"width": width, "height": 800}, has_touch=True)
                page.route("**/*", lambda route: route.fulfill(
                    status=200 if urlsplit(route.request.url).path in pages else 404,
                    content_type="text/html", body=pages.get(urlsplit(route.request.url).path, ""),
                ))
                for path in PAGES:
                    page.goto(f"https://dtos.test{path}")
                    if out:
                        target = Path(out)
                        target.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=target / f"{league.split()[0]}-{width}-{path.strip('/').replace('/', '-')}.png",
                                        full_page=True)
                    if test is None:
                        continue
                    body = page.locator("body").inner_text()
                    test.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width, path)
                    if path == "/fois":
                        test.assertIn("Last calculated Nov 20, 2026", body)
                        test.assertIn("Current grade · Limited evidence", body)
                        test.assertNotIn("RETAINED / NOT REVALIDATED", body)
                    elif path == "/fois/gms/retained":
                        test.assertIn("Last calculated Nov 20, 2026", body)
                        test.assertIn("DTOS has not checked this grade against current evidence", body)
                        details = page.get_by_text("About this grade", exact=True)
                        details.focus()
                        details.press("Enter")
                        test.assertIn("How much of the grade’s evidence is available", page.locator("body").inner_text())
                        test.assertIn("RETAINED / NOT REVALIDATED", page.locator("body").inner_text())
                    elif path == "/commissioner":
                        recommendation = page.locator('[data-dtos-component="recommendation"]').first
                        test.assertIn("Long-term trade value needs more evidence", recommendation.inner_text())
                        test.assertNotIn("86%", recommendation.inner_text())
                        recommendation.get_by_text("Detailed Evidence", exact=True).tap()
                        test.assertIn("86%", recommendation.inner_text())
                        test.assertIn("A specific trade can still lack the evidence needed", recommendation.inner_text())
                    elif path == "/brain":
                        expected = ("DTOS has not prepared a valuation evidence snapshot" if superflex else
                                    "0/100")
                        test.assertIn(expected, body)
                        test.assertNotIn("Unavailable", body)
                        details = page.get_by_text("About price evidence", exact=True)
                        details.focus()
                        details.press("Enter")
                        test.assertIn("Agreement describes how closely independent sources match", page.locator("body").inner_text())
                        test.assertNotIn("Brain schema", page.locator("body").inner_text())
                    else:
                        test.assertIn("No comparable Market and DTOS values", body)
                        test.assertIn("Uses an older Sleeper update", body)
                        details = page.get_by_text("Price sources and coverage", exact=True)
                        details.focus()
                        details.press("Enter")
                        test.assertTrue(details.evaluate("node => node.parentElement.open"))
                        test.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                page.close()
        browser.close()


class SecondaryPlainLanguageTests(TestCase):
    def test_phone_evidence_states_and_details(self):
        inspect_browser(self)

    def test_commissioner_backup_reason_preserves_the_underlying_status(self):
        from types import SimpleNamespace

        _, view = fixture_pages("Day Traders", True)
        view["front_office_summary"]["lineup_evidence"] = SimpleNamespace(
            optimal_lineup_projection=0, projection_week=4, projection_covered=2, roster_count=4,
            limitations=("Excluded from usable cover · IR",),
        )
        rendered = front_office_summary(view)
        self.assertIn("0 projected points", rendered)
        self.assertIn("Excluded from backup options · IR", rendered)
        self.assertIn("Excluded from usable cover · IR", rendered)
