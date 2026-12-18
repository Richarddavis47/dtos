"""Identical stored grades through league and profile read paths."""
import asyncio
from dataclasses import replace
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import patch

from components.manager_report import card, highlights
from services.league_maintenance import ensure_fois_refresh
from services.manager_coaching import coaching_actions
from services import manager_report
from src.core.fois.category_findings import current_category_fields
from src.core.league_runtime import LeagueRuntime, RuntimeState
from src.platform.fois_admission import FOISMemoryDeferred
from tests import test_fois_presentation as profiles
from tests.test_manager_report import grade


class ManagerCoachingTests(TestCase):
    def test_legacy_grade_summary_does_not_name_an_ungraded_area(self):
        fixture = profiles.FOISPresentationTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        for i, (old_high, old_low) in enumerate((
            ("Trading and Asset Management", "Asset Management"),
            ("Roster Construction", "Trading and Asset Management"),
        )):
            owner = str(i)
            score = replace(
                grade(owner, prices=(25, 25, 25), league="active-league", rid=i + 1),
                strongest_category=old_high, weakest_category=old_low,
                executive_summary=f"Strongest supported category: {old_high}. Weakest supported category: {old_low}.",
                strengths=(old_high,), weaknesses=(old_low,),
            )
            self.assertTrue(fixture.repository.save(score, owner))
            with fixture._client() as client:
                profile = client.get(f"/fois/gms/{score.gm_id}")
                self.assertEqual(profile.status_code, 200)
                self.assertIn("Asset management · No grade yet", profile.text)
                self.assertIn("Review first</b> · Trading.", profile.text)
                self.assertNotIn(score.executive_summary, profile.text)
                board = client.get("/api/fois/leagues/active-league/rankings").json()["rankings"]
                summary = next(row for row in board if row["gm_id"] == score.gm_id)
                self.assertEqual(summary["strongest_category"], "Competitive results")
                self.assertEqual(summary["weakest_category"], "Trading")
                self.assertEqual(summary["improvement_areas"], ["Trading"])
            persisted = fixture.repository.score_for_gm("active-league", score.gm_id, score.model_version)
            self.assertEqual(persisted.executive_summary, score.executive_summary)
            self.assertEqual(persisted.overall_score, score.overall_score)

    def test_pending_failed_and_retained_do_not_serve_current_findings(self):
        score = grade()
        for state, generation in (("pending", "running"), ("retained", "failed"),
                                  ("retained", "deferred"), ("retained", "waiting")):
            context = SimpleNamespace(
                league_id=score.league_id, fois_state=state,
                runtime=SimpleNamespace(lifecycle={"fois_generation": generation}),
            )
            from routes.fois import _summary, _availability_notice
            with self.subTest(state=state, generation=generation), patch(
                "routes.fois.current_league_context", return_value=context
            ):
                fields = _summary(score)
                self.assertEqual(fields["executive_score"], score.overall_score)
                self.assertEqual(fields["evidence_state"], "retained_not_revalidated")
                self.assertIsNone(fields["strongest_category"])
                self.assertEqual(fields["improvement_areas"], ())
                service = SimpleNamespace(status=lambda: {})
                note = _availability_notice(service)
                self.assertIn("remain usable", note)
        earlier = replace(score, evidence_integrity_version=None)
        self.assertIn("Earlier assessment", highlights(earlier, True))
        retained_report = card({}, earlier, {}, {}, True)
        self.assertIn("These are earlier grades", retained_report)
        self.assertIn("haven’t been checked against the latest league information", retained_report)
        self.assertIsNone(current_category_fields(earlier)["weakest_category"])

    def test_ties_and_zero_have_no_arbitrary_singular_winner(self):
        score = grade()
        rows = [row for row in score.category_scores if row.normalized_score is not None]
        zero = replace(rows[0], normalized_score=0)
        other = replace(rows[1], normalized_score=0)
        tied = replace(score, category_scores=(zero, other), strongest_category="Roster Construction")
        self.assertIn("tied", highlights(tied, False))
        self.assertEqual(current_category_fields(tied)["strengths"], ())
        with_zero = replace(tied, category_scores=(zero, rows[1]))
        self.assertEqual(current_category_fields(with_zero)["weakest_category"], "Competitive results")
        self.assertIn("· 0", card({}, with_zero, {}, {}, False))

    def test_franchise_results_do_not_follow_former_owner_or_other_league(self):
        score = grade()
        team = {"owner_id": "A", "roster_id": 2}
        data = {"league": {"league_id": "current", "root_league_id": "root", "season": "2026"},
                "teams": [team]}
        self.assertIs(manager_report.current_team(data, score), team)
        team["owner_id"] = "new"
        self.assertIsNone(manager_report.current_team(data, score))
        team["owner_id"] = "A"
        data["league"]["league_id"] = "other"
        self.assertIsNone(manager_report.current_team(data, score))

    def test_actions_use_measured_ownership_periods_without_trade_verdict(self):
        player = dict(name="Fixture Receiver", starts=2, weeks=3, tracked=3, starter_points=22.5)
        sample = dict(season=2026, automatic=False, groups={"waiver": {"leader": player}},
                      rookies=[dict(name="Fixture Rookie", points=6, weeks=2, peers=2, median=3)])
        move = dict(kind="trade", tid="recorded-trade", players=[player])
        current = dict(sample=sample, study=dict(decisions=[dict(move=move)]),
                       detail=dict(week=11),
                       opportunity=dict(gain=15, moves=[("SUPER_FLEX", "A", "B")]),
                       portfolio=dict(draft_delta=-30, prior="2026-05-18", at="2026-06-03"),
                       peer=dict(weeks=[11], wins=1, losses=4, ties=0))
        own = coaching_actions(current, own_team=True)
        self.assertEqual(len(own), 6)
        self.assertIn("22.50 starting points across 2 starts", own["trading_asset_management"].reason)
        self.assertIn("Check the players and picks sent away", own["trading_asset_management"].reason)
        self.assertEqual(own["trading_asset_management"].href, "/trades/history/recorded-trade")
        self.assertIn("Fixture Rookie scored 6.00 over 2 matched weeks", own["drafting_talent_evaluation"].reason)
        self.assertIn("hindsight", own["lineup"].reason)
        self.assertTrue(own["lineup"].href.endswith("week=11"))
        self.assertIn("-30 Market points", own["roster_construction"].reason)
        self.assertIn("1–4–0", own["results"].reason)
        self.assertEqual(coaching_actions(current)["lineup"].href, "")
        sample["automatic"] = True
        self.assertNotIn("lineup", coaching_actions(current))
        player["tracked"] = 2
        self.assertNotIn("trading_asset_management", coaching_actions(current))
        self.assertEqual(coaching_actions({}), {})


class PreparationPublicationTests(IsolatedAsyncioTestCase):
    async def test_old_failure_leaves_new_assessment_context_intact(self):
        for error in (RuntimeError("old input failed"), FOISMemoryDeferred("memory reserved")):
            runtime = LeagueRuntime("one", status=RuntimeState.WARM)
            runtime.state["data"] = {"league": {"league_id": "one"}}
            runtime.canonical_context = SimpleNamespace(fois_state="ready")
            entered, release = asyncio.Event(), asyncio.Event()

            async def generate(data):
                entered.set()
                await release.wait()
                raise error

            ensure_fois_refresh(runtime, generate)
            await entered.wait()
            self.assertEqual(runtime.canonical_context.fois_state, "pending")
            replacement = SimpleNamespace(fois_state="ready")
            await runtime.publish_source({"league": {"league_id": "one"}})
            runtime.canonical_context = replacement
            release.set()
            await asyncio.gather(*tuple(runtime.background_tasks))
            self.assertEqual(replacement.fois_state, "ready")
            self.assertEqual(runtime.lifecycle["fois_generation"], "superseded")
            self.assertEqual("fois_retry_after_monotonic" in runtime.lifecycle,
                             isinstance(error, FOISMemoryDeferred))
