"""Targeted tests for deterministic Team Headquarters intelligence."""
from __future__ import annotations

import asyncio
import copy
import threading
import time
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from httpx import ASGITransport, AsyncClient

from routes.teams import create_teams_router
from services.team_headquarters import build_team_directory, build_team_headquarters, calculate_team_grades
from tests.test_trade_intelligence import fixture_data


class TeamHeadquartersTests(unittest.TestCase):
    def setUp(self) -> None:
        players = [
            {"id": "qb1", "name": "Young QB", "position": "QB", "team": "BUF", "roster_slot": "Starter"},
            {"id": "qb2", "name": "Reserve QB", "position": "QB", "team": "MIA", "roster_slot": "Bench"},
            {"id": "rb1", "name": "Lead Back", "position": "RB", "team": "NYJ", "roster_slot": "Starter"},
            {"id": "rb2", "name": "Old Back", "position": "RB", "team": "NE", "roster_slot": "Bench"},
            {"id": "wr1", "name": "Wide One", "position": "WR", "team": "DAL", "roster_slot": "Starter"},
            {"id": "wr2", "name": "Wide Two", "position": "WR", "team": "PHI", "roster_slot": "Bench"},
            {"id": "te1", "name": "Tight One", "position": "TE", "team": "KC", "roster_slot": "Starter"},
            {"id": "k1", "name": "Kicker", "position": "K", "team": "BAL", "roster_slot": "Bench"},
        ]
        self.data = {
            "league": {"league_id": "league"},
            "players": {
                "qb1": {"age": 23}, "qb2": {"age": 27}, "rb1": {"age": 24},
                "rb2": {"age": 29}, "wr1": {"age": 25}, "wr2": {"age": 22},
                "te1": {"age": 30}, "k1": {"age": 31},
            },
            "teams": [
                {
                    "roster_id": 1, "team_name": "Alpha", "owner": "Alice", "avatar": "avatar",
                    "wins": 5, "losses": 2, "ties": 0, "points_for": 700,
                    "points_against": 650, "max_points": 820, "players": players,
                    "picks_owned": [
                        {"season": 2027, "round": 1, "original_roster_id": 1, "current_owner_id": 1, "original_team": "Alpha", "is_traded": False},
                        {"season": 2027, "round": 1, "original_roster_id": 2, "current_owner_id": 1, "original_team": "Bravo", "is_traded": True},
                        {"season": 2028, "round": 2, "original_roster_id": 1, "current_owner_id": 1, "original_team": "Alpha", "is_traded": False},
                    ],
                },
                {
                    "roster_id": 2, "team_name": "Bravo", "owner": "Bob", "wins": 4,
                    "losses": 3, "ties": 0, "players": [], "picks_owned": [],
                },
            ],
            "transactions": [
                {"transaction_id": "older", "type": "free_agent", "status": "complete", "created": 1000,
                 "roster_ids": [1], "adds": {"wr2": 1}, "drops": None, "draft_picks": []},
                {"transaction_id": "newer", "type": "trade", "status": "complete", "created": 2000,
                 "roster_ids": [1, 2], "adds": {"qb1": 2}, "drops": {"qb1": 1}, "draft_picks": []},
            ],
        }

    def test_builds_complete_objective_headquarters_model(self) -> None:
        view = build_team_headquarters(self.data, 1, "2026-07-20T12:00:00+00:00")
        self.assertIsNotNone(view)
        assert view is not None
        self.assertIsNone(view["rank"])
        self.assertEqual(view["snapshot"]["total_players"], 8)
        self.assertEqual(view["snapshot"]["total_picks"], 3)
        self.assertEqual(view["snapshot"]["first_round_picks"], 2)
        self.assertEqual(view["snapshot"]["young_players"], 3)
        self.assertEqual(view["snapshot"]["veteran_players"], 3)
        self.assertEqual(view["performance"]["streak"], "Unavailable")
        self.assertEqual(view["timeline"][0]["id"], "newer")
        self.assertEqual(len(view["picks_by_year"][2027]), 2)

    def test_every_grade_is_bounded_and_explainable(self) -> None:
        view = build_team_headquarters(self.data, 1)
        assert view is not None
        self.assertEqual(
            set(view["grades"]),
            {"QB", "RB", "WR", "TE", "Youth", "Depth", "Draft Capital", "Flexibility", "Roster Construction"},
        )
        for grade in view["grades"].values():
            self.assertRegex(grade["grade"], r"^(A|B|C|D)[+-]?$|^F$|^Unavailable$")
            if grade["score"] is not None:
                self.assertGreaterEqual(grade["score"], 0)
                self.assertLessEqual(grade["score"], 100)
            self.assertTrue(grade["data"])
            self.assertTrue(grade["calculation"])
            self.assertTrue(grade["why"])

    def test_summary_discloses_model_limits(self) -> None:
        view = build_team_headquarters(self.data, 1)
        assert view is not None
        combined = " ".join(view["summary"].values())
        self.assertIn("does not yet calculate a validated overall team grade", combined)
        self.assertIn("lineup strength, depth, Market value and future outlook separately", combined)
        self.assertIsNone(view["team_intelligence"].overall.score)
        self.assertIsNone(view["team_intelligence"].overall.rank)
        self.assertIn("isn’t enough information to forecast long-term value", combined)
        self.assertIn("review draft picks and player career stages", combined)

    def test_missing_assessment_does_not_use_neutral_baseline(self) -> None:
        players = [{"id": "unknown", "position": "QB", "roster_slot": "Starter"}]
        grades = calculate_team_grades(players, {"picks_owned": []})
        self.assertIsNone(grades["Youth"]["score"])
        self.assertEqual(grades["Youth"]["grade"], "Unavailable")

    def test_unknown_team_returns_none(self) -> None:
        self.assertIsNone(build_team_headquarters(self.data, 999))

    def test_team_and_directory_reads_never_request_trade_opportunity_search(self):
        from src.core.intelligence import IntelligenceCache, IntelligenceOrchestrator, IntelligenceRegistry
        engine = IntelligenceOrchestrator(IntelligenceRegistry(), IntelligenceCache())
        original = copy.deepcopy(self.data)
        with patch('services.team_headquarters.intelligence_orchestrator', engine), \
                patch('src.core.intelligence.orchestrator.trade_intelligence.opportunities',
                      side_effect=AssertionError('Team read must not search trades')), \
                patch.object(engine, 'analyze', wraps=engine.analyze) as analyze:
            first = build_team_headquarters(self.data, 1)
            again = build_team_headquarters(self.data, 1)
            directory = build_team_directory(self.data)
        self.assertEqual(first['assessment'], again['assessment'])
        self.assertEqual(set(directory), {1, 2})
        self.assertTrue(all(call.kwargs['include_trade_opportunities'] is False for call in analyze.call_args_list))
        self.assertEqual(self.data, original)


class TeamHeadquartersRequestSchedulingTests(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def _history_graph(*_args, **_kwargs):
        class Graph:
            @staticmethod
            def franchise_history(_roster_id: str) -> dict[str, list]:
                return {
                    "franchise_id": "league:1",
                    "identities": [],
                    "roster_snapshots": [],
                    "standings": [],
                    "transactions": [],
                }

        return Graph()

    async def _application(self, data: dict) -> FastAPI:
        async def noop() -> None:
            return None

        app = FastAPI()
        app.include_router(create_teams_router(
            ensure_fresh=noop,
            require_data=lambda: data,
            state={"last_sync": "2026-07-20T12:00:00+00:00"},
            page=lambda _, body: HTMLResponse(body),
        ))

        @app.get("/market")
        async def market() -> dict[str, bool]:
            return {"ready": True}

        return app

    async def test_slow_team_hq_does_not_block_lightweight_request(self) -> None:
        data = fixture_data()
        data["league"].setdefault("settings", {})["best_ball"] = 0
        started = threading.Event()
        release = threading.Event()
        real_builder = build_team_headquarters

        def slow_builder(payload: dict, roster_id: int, last_sync=None, **kwargs):
            started.set()
            self.assertTrue(release.wait(2.0))
            return real_builder(payload, roster_id, last_sync)

        app = await self._application(data)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with (
                patch("routes.teams.build_team_headquarters", side_effect=slow_builder),
                patch("routes.teams.historical_graph", side_effect=self._history_graph),
            ):
                team_request = asyncio.create_task(client.get("/teams/1"))
                for _ in range(100):
                    if started.is_set():
                        break
                    await asyncio.sleep(0.005)
                self.assertTrue(started.is_set())
                began = time.perf_counter()
                lightweight = await asyncio.wait_for(client.get("/market"), 0.25)
                lightweight_ms = (time.perf_counter() - began) * 1000
                self.assertFalse(team_request.done())
                release.set()
                team_response = await team_request

        self.assertEqual(lightweight.status_code, 200)
        self.assertLess(lightweight_ms, 100)
        self.assertEqual(team_response.status_code, 200)
        self.assertIn("<h1>Team 1</h1>", team_response.text)
        self.assertIn('data-dtos-component="recommendation"', team_response.text)
        self.assertIn('submitted starters</summary>', team_response.text)
        self.assertIn('Full Roster · ', team_response.text)
        self.assertIn('projections</summary>', team_response.text)

    async def test_team_hq_worker_failure_propagates(self) -> None:
        app = await self._application(fixture_data())
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            with patch(
                "routes.teams.build_team_headquarters",
                side_effect=RuntimeError("team-hq-worker-failure"),
            ):
                with self.assertRaisesRegex(RuntimeError, "team-hq-worker-failure"):
                    await client.get("/teams/1")


if __name__ == "__main__":
    unittest.main()
