"""Hand-checked decision, identity and peer controls over existing grade facts."""

from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from components.manager_report import card
from services import manager_report as report
from src.core.fois.engine import FOISEngine
from src.core.fois.facts import (
    FOISFacts,
    SeasonResult,
    TradeFact,
    DraftFact,
    WaiverFact,
)
from src.core.fois.registry import DEFAULT_METRIC_REGISTRY
from tests import (
    test_fois_presentation as profiles,
    test_history_intelligence as history,
)


def grade(
    owner="A",
    prices=(60, 60, 60),
    league="current",
    rid=2,
    years=(2023, 2024, 2025),
    **kwargs,
):
    facts = FOISFacts(
        league,
        f"root:franchise:{rid}",
        owner,
        tuple(
            SeasonResult(year, 8, 6, 5 - i, league_size=10, playoff=True)
            for i, year in enumerate(years)
        ),
        trades=tuple(
            TradeFact(f"t{i}", 2025, None, process_score=n, partner_id="p")
            for i, n in enumerate(prices)
        ),
        gm_id=f"root:gm:{owner}",
        gm_name=f"Manager {owner}",
        **kwargs,
    )
    return replace(
        FOISEngine().evaluate(facts, generated_at="2026-01-15T17:30:00Z"),
        franchise_name="North Division",
    )


def comparisons(*scores):
    return report.comparisons(scores, lambda s: False)


class ManagerReportTests(TestCase):
    def fixture(self, single=False, save=True):
        t = history.HistoricalIntelligenceTests()
        self.addCleanup(t.doCleanups)
        data = t.sample(single, save)
        rid = 6 if single else 2
        data["league"]["root_league_id"] = "root"
        team = next(t for t in data["teams"] if t["roster_id"] == rid)
        team.update(owner_id="A")
        score = grade(league=str(data["league"]["league_id"]), rid=rid)
        return data, team, score

    def test_ties_same_opportunities_and_excluded_extreme_single_trade(self):
        high = grade("B", (80, 80, 80), rid=3)
        equal = grade("C", rid=4)
        one = grade("D", (100,), rid=5)
        peers = comparisons(grade(), high, equal, one)
        self.assertEqual(peers["root:gm:A"][None]["rank"], 2)
        self.assertEqual(peers["root:gm:C"][None]["rank"], 2)
        self.assertEqual(peers["root:gm:B"][None]["size"], 3)
        self.assertNotIn(None, peers[one.gm_id])
        self.assertEqual(peers[high.gm_id]["trading_asset_management"]["median"], 77.5)
        self.assertEqual(peers[high.gm_id]["results"]["size"], 4)

    def test_outlier_revised_grade_and_independent_coverage(self):
        # Mean 40 maps to 62.5. One 100 raises that mean to 60, giving 77.5.
        initial = grade(prices=(40, 40, 40))
        revision = grade(prices=(40, 40, 100))
        other = grade("B", (50, 50, 50), rid=4)
        self.assertEqual(initial.category_scores[1].normalized_score, 62.5)
        self.assertEqual(revision.category_scores[1].normalized_score, 77.5)
        self.assertEqual(comparisons(initial, other)[initial.gm_id][None]["rank"], 2)
        self.assertEqual(comparisons(revision, other)[initial.gm_id][None]["rank"], 1)
        self.assertEqual(
            initial.overall_score,
            round(
                (initial.category_scores[0].normalized_score * 30 + 62.5 * 25) / 55, 2
            ),
        )

    def test_missing_year_tenure_opportunity_or_retained_grade(self):
        a = grade()
        for other in (
            grade("B", years=(2022, 2024, 2025)),
            grade("B", years=(2024, 2025)),
            grade("B", expected_seasons=5),
            grade("B", prices=(60, 60, 60, 60)),
            grade("B", prices=(60, 60, 60, None)),
            grade("B", league="outside"),
            replace(grade("B"), evidence_integrity_version=None),
            replace(grade("B"), configuration_version="new"),
        ):
            self.assertNotIn(None, comparisons(a, other)[a.gm_id])
        self.assertFalse(report.comparisons([a, grade("B")], lambda s: s == a))

    def test_recent_finish_requires_consecutive_like_size_seasons(self):
        original = grade()
        self.assertEqual([x["finish"] for x in report.recent_finish(original)], [4, 3])
        self.assertIsNone(report.recent_finish(grade(years=(2022, 2023, 2025))))
        original.category_scores[0].details["timeline"][-1]["league_size"] = 12
        self.assertIsNone(report.recent_finish(original))

    def test_no_filled_grade_for_empty_or_automated_samples(self):
        score = grade(years=(), prices=())
        markup = card({}, score, {}, {}, False)
        self.assertIsNone(score.overall_score)
        self.assertEqual(markup.count("<summary>"), 6)
        self.assertIn("No grade yet", markup)
        data, team, s = self.fixture()
        data["league"]["settings"]["best_ball"] = 1
        current = report.current_results(data, team)
        self.assertIn("No manual lineup grade", card(data, s, {}, current, False))

    def test_legal_chain_and_absent_bench_retain_submitted_points(self):
        for single in (True, False):
            for save in (True, False):
                data, t, s = self.fixture(single, save)
                current = report.current_results(data, t)
                html = card(data, s, {}, current, False)
                self.assertIn("Submitted starters scored 12.00", html)
                if save:
                    self.assertIn(
                        "29.00 (+17.00)" if single else "27.00 (+15.00)", html
                    )
                    self.assertIn("hindsight", html)
                    if not single:
                        self.assertIn("Superflex", html)
                else:
                    self.assertNotIn("Best legal lineup", html)

    def test_root_identity_requires_exact_season_and_owner(self):
        data, team, s = self.fixture()
        self.assertIs(report.current_team(data, s), team)
        for other in (
            replace(s, owner_id="former"),
            replace(s, league_id="other"),
            replace(s, franchise_id="other:franchise:2"),
            replace(s, gm_id="other:gm:A"),
        ):
            self.assertIsNone(report.current_team(data, other))
        team.update(season="1970")
        self.assertIsNone(report.current_team(data, s))

    def test_draft_and_waiver_samples_and_true_zero(self):
        score = grade(
            drafts=(DraftFact("d", 2025, 7, None),),
            waivers=(
                WaiverFact("w", 2025, None, faab_bid=0),
                WaiverFact("q", 2025, None),
            ),
        )
        html = card({}, score, {}, {}, False)
        self.assertIn("Waiver bids recorded · 1. Zero bids · 1.", html)
        self.assertIn("Drafting · 1 decision", html)
        self.assertIn("Waivers and free agency · 2 decisions", html)
        self.assertIn("Current direction needs matching", html)

    def test_profile_route_reuses_one_season_and_no_generation(self):
        data, team, score = self.fixture()
        f = profiles.FOISPresentationTests()
        f.setUp()
        self.addCleanup(f.tearDown)
        f.repository.save(score, "one")
        f.data = data
        with (
            patch.object(f.service, "generate", side_effect=AssertionError),
            patch.object(report, "season_sample", wraps=report.season_sample) as sample,
            f._client() as client,
        ):
            response = client.get("/fois/gms/root:gm:A")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(sample.call_count, 1)
            self.assertIn("Manager Report Card", response.text)
            self.assertIn("Results from roster moves", response.text)
            self.assertIn("27.00 (+15.00)", response.text)
            team["owner_id"] = "B"
            revised = client.get("/fois/gms/root:gm:A").text
            self.assertNotIn("27.00 (+15.00)", revised)
            self.assertNotIn("Results from roster moves", revised)

    def test_all_registry_metrics_are_audited_once(self):
        doc = Path("docs/MANAGER_REPORT_CARDS.md").read_text()
        for metric in DEFAULT_METRIC_REGISTRY:
            self.assertEqual(doc.count(f"`{metric.key}`"), 1, metric.key)

    def test_route_rank_and_card_keyboard_at_phone_and_desktop_widths(self):
        from tests import test_fois_trust_browser as browser
        import dtos_app

        f = profiles.FOISPresentationTests()
        f.setUp()
        self.addCleanup(f.tearDown)
        f.data = {"league": {"league_id": "current"}}
        for score in (grade(), grade("B", (80, 80, 80), rid=4)):
            f.repository.save(score, score.gm_id)
        with (
            patch.object(profiles, "_page", side_effect=dtos_app.page),
            f._client() as client,
        ):
            pages = {
                path: client.get(path).text for path in ("/fois", "/fois/gms/root:gm:A")
            }
            ranks = client.get("/api/fois/leagues/current/rankings").json()["rankings"]
            self.assertEqual([r["comparison_rank"] for r in ranks], [1, 2])

        def check(page, path, width):
            if path == "/fois":
                badge = page.locator(".fois-rank b").first
                self.assertEqual(badge.inner_text(), "#1 of 2")
                self.assertTrue(
                    badge.evaluate(
                        "e=>e.scrollHeight<=e.clientHeight+1 && e.scrollWidth<=e.clientWidth+1 && e.clientHeight < parseFloat(getComputedStyle(e).fontSize)*2"
                    )
                )
                return
            details = page.locator(".manager-report summary")
            self.assertEqual(details.count(), 6)
            for control in details.all():
                self.assertGreaterEqual(control.bounding_box()["height"], 44)
                control.focus()
                control.press("Enter")
                self.assertTrue(control.evaluate("e=>e.parentElement.open"))
                control.press("Enter")

        browser.FOISTrustBrowserTests().inspect(pages, check)
