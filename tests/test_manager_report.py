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
        from services.manager_comparison import board

        for key, expected in (
            ("drafting_talent_evaluation", "No matching draft-time slot prices"),
            ("waivers_transactions", "0 across 1 bid"),
        ):
            _, period, _, rows = board({}, [score], lambda _: False, key, "2025")
            self.assertEqual(period, "2025")
            self.assertIn(expected, rows[0][1]["note"])
            self.assertNotIn("rank", rows[0][1])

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

    def test_at_trade_price_basis_maturity_and_duplicate_rejection(self):
        from src.core.fois.manager_history import season_decisions

        t = TradeFact(
            "t",
            2024,
            None,
            process_score=75,
            occurred_at="2024-09-15T00:00:00Z",
            outcome_score=75,
            outcome_classification="positive_outcome",
            outcome_maturity="mature",
            incoming_asset_ids=("PICK-2026-R1-ORIG8",),
            incoming_asset_types=("pick",),
            outgoing_asset_types=("player",),
            market_comparable=True,
            market_coverage_ratio=1,
            known_outgoing_value=80,
            known_incoming_value=100,
        )
        unpriced = replace(
            t, transaction_id="b", market_coverage_ratio=0.9, outcome_maturity="partial"
        )
        zero = replace(
            t, transaction_id="c", known_outgoing_value=0, outcome_maturity=None
        )
        other = replace(
            t,
            transaction_id="d",
            known_incoming_value=40,
            outcome_classification="negative_outcome",
        )
        summary = season_decisions([t, unpriced, zero, other])[0]
        self.assertEqual(summary["counts"]["trades"], 4)
        self.assertEqual(summary["counts"]["priced"], 3)
        self.assertEqual(summary["counts"]["first_in"], 4)
        self.assertEqual(summary["counts"]["favorable"], 1)
        self.assertEqual(summary["counts"]["unfavorable"], 1)
        self.assertEqual(summary["n"], 2)
        self.assertEqual(summary["average"], -12.5)  # (+25 - 50) / 2
        self.assertFalse(season_decisions([t, t]))
        from src.core.fois.manager_history import scouting
        from src.core.gm_behavioral_intelligence import GM_BEHAVIOR_METHOD_VERSION

        profile = dict(
            method_version=GM_BEHAVIOR_METHOD_VERSION,
            dimensions=[
                dict(key="draft_capital", supporting_asset_counts=dict(acquire_pick=4)),
                dict(key="package_style", supporting_counts=dict(consolidation=2)),
            ],
        )
        self.assertIn("Picks acquired · 4", scouting(profile))
        self.assertIn("Trades for fewer assets · 2", scouting(profile))
        self.assertFalse(scouting(dict(profile, method_version="prior")))

    def test_actual_surrendered_starts_follow_the_other_team_until_next_exit(self):
        from services import manager_outcomes as outcomes, planning_activity
        from components.manager_findings import packages

        data = history.observed_data()
        data["season_transactions"] = {
            "1": [history.completed()],
            "3": [
                history.completed(
                    "later", adds={"p": 1, "q": 2}, drops={"p": 2, "q": 1}
                )
            ],
        }
        data["season_matchups"] = dict(
            weeks={
                str(w): dict(
                    availability="available",
                    rows=[
                        dict(
                            roster_id=2,
                            players=["p"],
                            starters=["p"],
                            players_points={"p": v},
                        ),
                        dict(
                            roster_id=1,
                            players=["q"],
                            starters=["q"],
                            players_points={"q": 12},
                        ),
                    ],
                )
                for w, v in [(1, 999), (2, -3), (3, 88), (4, 100)]
            }
        )
        activity = planning_activity.events(data)
        moves = planning_activity.acquisitions(
            data, 1, dict(rostered={2: {"q": (12, True)}}), prepared=activity
        )
        weekly = dict(
            weekly=[],
            weeks=[dict(week=w) for w in range(1, 5)],
            slots={},
            expected_weeks=[1, 2, 3, 4],
        )
        result = outcomes.movement_study(
            data, dict(roster_id=1), dict(moves=moves), activity, weekly, {}
        )
        trade = next(r for r in result["decisions"] if r["move"]["source"] == "one")
        self.assertEqual(
            trade["sent"][0][1], dict(points=-3, starts=1, lineup=-3, weeks=1)
        )
        html = packages(result, ("trade",))
        self.assertIn("12.00 starting points", html)
        self.assertIn("-3.00 starting points for the recipient", html)
        self.assertIn("whole package", html)

    def test_draft_receipt_owner_slot_and_co_manager(self):
        from services.manager_outcomes import receipt

        data = history.observed_data()
        data["teams"][1].update(team_name="Original")
        data["drafts"] = [
            dict(
                draft_id="d",
                type="linear",
                league_id="league-a",
                season="2026",
                slot_to_roster_id={"1": 2},
            )
        ]
        pick = dict(pick_no=1, draft_slot=1, draft_id="d", roster_id=1, round=1)
        move = dict(selection=pick, draft="d", actor="A")
        team = dict(owner_id="A")
        self.assertEqual(
            receipt(data, team, move),
            dict(original="Original", credited=True, number=1),
        )
        for other in [dict(owner_id="B"), dict(owner_id="A", co_owners=["B"])]:
            self.assertFalse(receipt(data, other, move)["credited"])
        data["drafts"][0]["season"] = "2025"
        self.assertIsNone(receipt(data, team, move))

    def test_market_coverage_recovery_and_same_owner_reconciliation(self):
        from tests import test_franchise_value as value
        from services.manager_outcomes import market_pair, wealth
        from components.manager_findings import assets

        f = value.ValueEvidence()
        f.setUp()
        self.addCleanup(f.doCleanups)
        data = value.fixture()
        team = data["teams"][0]
        for i, price in enumerate((None, 100, 121)):
            s = value.capture(data, i, {"1a": price})
            value.store.record(s, f.db)
            data["value_observed_at"] = s["at"]
            pair = market_pair(data, f.db)
            result = wealth(data, team, pair)
            if i == 1:
                self.assertNotIn("movement", result)
        self.assertEqual(len(pair), 2)
        self.assertEqual(result["total"], 171)
        self.assertAlmostEqual(result["standing"]["share"], 17100 / 1521)
        self.assertIn("Held players +21", assets(dict(portfolio=result)))
        team["owner_id"] = "new owner"
        self.assertNotIn("total", wealth(data, team, pair))
        data["market_data"] = {"generation": "different"}
        self.assertFalse(market_pair(data, f.db))

    def test_requested_history_period_comparison_and_back(self):
        data, team, score = self.fixture()
        f = profiles.FOISPresentationTests()
        f.setUp()
        self.addCleanup(f.tearDown)
        f.data = data
        for i, s in enumerate((score, grade("B", league=score.league_id, rid=10))):
            f.repository.save(s, str(i))
        with f._client() as client:
            area = "area=results&period=recent"
            html = client.get("/fois?" + area).text
            self.assertIn("Average finish · 4.00", html)
            self.assertEqual(html.count("#1 of 2"), 2)
            self.assertIn("area=results&amp;period=recent", html)
            self.assertIn(
                "← Compare managers", client.get("/fois/gms/root:gm:A?" + area).text
            )
            current = client.get("/fois?area=lineup&period=current").text
            self.assertIn("12.00 recorded points", current)
            self.assertIn("1 of 11", current)
            self.assertNotIn("#1 of 2", current)
            self.assertIn(
                "3 recorded",
                client.get("/fois?area=trading_asset_management&period=2025").text,
            )

    def test_coaching_week_back_forward_explicit_and_changed_calendar(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium
        from tests.test_season_performance import fixture, season_calendar
        from components.front_office_planning import coaching
        from urllib.parse import urlsplit, parse_qsl

        d = fixture()
        league = d["league"]
        league["status"] = "complete"
        league["settings"].update(leg=14, last_scored_leg=14, playoff_week_start=14)
        archive = d["season_matchups"]
        archive["calendar_reference"] = season_calendar(league)["reference"]
        archive["brackets"] = {"winners_bracket": [dict(m=1, r=1, t1=1, t2=2)]}
        for w in [13, 14]:
            archive["weeks"][str(w)] = dict(
                availability="available",
                rows=[
                    dict(roster_id=r, points=p, matchup_id=1)
                    for r, p in enumerate((19, -8) if w == 14 else (10, 3), 1)
                ],
            )
        ctx = dict(rid=1, teams={1: dict(team_name="A"), 2: dict(team_name="B")})
        script = Path("static/js/contextual_navigation.js").read_text()
        active = [d]

        def serve(route):
            url = urlsplit(route.request.url)
            if url.path == "/ui.js":
                return route.fulfill(content_type="text/javascript", body=script)
            report = coaching(active[0], ctx, dict(parse_qsl(url.query)))
            route.fulfill(
                content_type="text/html",
                body='<script src="/ui.js" defer></script>'
                + report
                + '<a href="/away">Leave</a>',
            )

        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                p = browser.new_page()
                p.route("**/*", serve)
                sel = p.locator('select[name="week"]')

                def check(n):
                    p.wait_for_function(
                        'v=>document.querySelector("select[name=week]")?.value===v',
                        arg=n,
                        timeout=3000,
                    )
                    self.assertEqual(
                        sel.evaluate("e=>e.selectedOptions[0].defaultSelected"), True
                    )

                p.goto("http://fixture/weekly")
                check("14")
                sel.select_option("13")
                self.assertEqual(sel.input_value(), "13")
                p.get_by_text("Leave", exact=True).click()
                p.go_back()
                check("14")
                self.assertIn("19.00", p.inner_text("body"))
                p.go_forward()
                check("14")
                sel.select_option("13")
                p.get_by_role("button", name="Show report").click()
                check("13")
                p.reload()
                check("13")
                active[0] = fixture()
                active[0]["league"]["league_id"] = active[0]["season_matchups"][
                    "league_id"
                ] = "B"
                active[0]["league"]["season"] = active[0]["season_matchups"][
                    "season"
                ] = "2025"
                active[0]["season_matchups"]["calendar_reference"] = season_calendar(
                    active[0]["league"]
                )["reference"]
                p.reload()
                check("")
                p.goto("http://fixture/other")
                check("4")
                p.go_back()
                check("")
                p.go_forward()
                check("4")
            finally:
                browser.close()
