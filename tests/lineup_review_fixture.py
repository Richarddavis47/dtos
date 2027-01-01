"""Synthetic publication -> existing preparation -> authorized matchup HTTP."""

import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from routes.matchups import create_matchups_router
from services.matchup_season import prepare_season_matchups
from src.core.intelligence.team_strength import prepare_for_data
from src.core.projection_intelligence.service import ProjectionService


def prepared(
    owner,
    *,
    empty=False,
    league_id="lineup-A",
    points=None,
    slots=None,
    nfl_team="BUF",
    schedule_team=None,
    uncertain=None,
    absent=None,
    playoff_week_start=15,
    earlier_backup=False,
    bench_position="QB",
    separate_early_rb=False,
    playoff_teams=4,
    bracket_rows=None,
    league_status="in_season",
):
    tmp = TemporaryDirectory()
    owner.addCleanup(tmp.cleanup)
    now = datetime.now(timezone.utc)
    league = dict(
        league_id=league_id,
        name="Disposable Lineup League",
        season="2026",
        sport="nfl",
        status=league_status,
        roster_positions=slots or ["QB", "RB", "FLEX", "SUPER_FLEX", "BN"],
        scoring_settings={"pass_yd": 0.04, "rush_yd": 0.1},
        settings=dict(
            leg=8,
            last_scored_leg=7,
            start_week=1,
            playoff_week_start=playoff_week_start,
            playoff_teams=playoff_teams,
            playoff_round_type=0,
            playoff_type=0,
            best_ball=0,
            sub_start_time_eligibility=0,
        ),
    )
    data = dict(
        league=league,
        week=8,
        roster_positions=league["roster_positions"],
        scoring_settings=league["scoring_settings"],
        teams=[],
        players={},
    )
    values = {"q": 10, "bq": 25, "r": 12, "w": 14, "s": 11, "br": 2}
    values.update(points or {})
    absences = {absent} if isinstance(absent, str) else set(absent or ())
    payloads, rows = {8: [], 9: []}, []
    for rid in (1, 2):
        roster = dict(
            roster_id=rid,
            team_name=f"Fixture team {rid}",
            owner=f"Fixture manager {rid}",
            players=[],
        )
        starters = [f"{rid}-q", f"{rid}-r", f"{rid}-w", f"{rid}-s"]
        if empty and rid == 1:
            starters[0] = "0"
        positions = [
            ("q", "QB"),
            ("bq", bench_position),
            ("r", "RB"),
            ("w", "WR"),
            ("s", "RB"),
        ]
        if separate_early_rb:
            positions.append(("br", "RB"))
        for label, pos in positions:
            pid = f"{rid}-{label}"
            early = (earlier_backup and label == "bq") or label == "br"
            player_team = "KC" if early else nfl_team
            player = dict(
                id=pid,
                player_id=pid,
                full_name=f"Example {label.upper()} {rid}",
                name=f"Example {label.upper()} {rid}",
                position=pos,
                fantasy_positions=[pos],
                team=player_team,
                status="Active",
                injury_status=("Out" if label in absences else "Questionable" if label in (uncertain if isinstance(uncertain, tuple) else (uncertain,)) else None) if rid == 1 else None,
                roster_slot="Starter" if pid in starters else "Bench",
                starter_index=starters.index(pid) if pid in starters else None,
            )
            data["players"][pid] = deepcopy(player)
            roster["players"].append(player)
            for week in payloads:
                value = values[label]
                stat, scale = ("pass_yd", 0.04) if pos == "QB" else ("rush_yd", 0.1)
                payloads[week].append(
                    dict(
                        player_id=pid,
                        week=week,
                        season=2026,
                        team=player_team,
                        opponent="NYJ",
                        player=dict(position=pos, fantasy_positions=[pos]),
                        updated_at=now.isoformat(),
                        stats={stat: (value + (week - 8) * 2) / scale}
                        if value is not None
                        else {"adp_dd_ppr": 1000},
                    )
                )
        data["teams"].append(roster)
        rows.append(
            dict(
                roster_id=rid,
                matchup_id=1,
                starters=starters,
                players=[p["id"] for p in roster["players"]],
                points=0,
                starters_points=[0] * 4,
            )
        )

    if bracket_rows is not None:
        for rid in range(3, playoff_teams + 2):
            data["teams"].append(dict(roster_id=rid, team_name=f"Fixture team {rid}", players=[]))

    async def fetch(path):
        if path.endswith("/winners_bracket"):
            return deepcopy(bracket_rows or [])
        return deepcopy(rows) if "/matchups/" in path else []

    data["season_matchups"] = asyncio.run(
        prepare_season_matchups(league, 8, rows, fetch, observed_at=now.isoformat())
    )
    service = ProjectionService(
        Path(tmp.name, "projections.sqlite"), league_id=league_id
    )
    service.publish_horizon(
        payloads, data=data, league_id=league_id, season=2026, current_week=8
    )
    # Controlled public schedule facts enter the actual existing preparation
    # handoff; no production catalog or private account data enters this fixture.
    facts = [
        dict(
            family="schedule",
            season=2026,
            week=week,
            provider="nflverse",
            fingerprint=f"fixture-game-{week}",
            values=dict(
                home_team=schedule_team or nfl_team,
                away_team="NYJ",
                game_type="REG",
                game_id=f"fixture-game-{week}",
                kickoff=(now + timedelta(hours=2, days=7 * (week - 8))).isoformat(),
            ),
        )
        for week in (8, 9)
    ]
    if earlier_backup or separate_early_rb:
        facts.append(dict(
            family="schedule", season=2026, week=8, provider="nflverse",
            fingerprint="fixture-early-game",
            values=dict(home_team="KC", away_team="DEN", game_type="REG",
                        kickoff=(now + timedelta(minutes=5)).isoformat()),
        ))
    store = SimpleNamespace(read=lambda *a, **kw: deepcopy(facts))
    with patch("services.global_evidence.retained_global_evidence", return_value=store):
        prepare_for_data(service, data)
    return data, service, datetime.now(timezone.utc)


def http(owner, data, service, *, membership_league=None, roster_id=1):
    from dtos_app import CSS

    app = FastAPI()
    app.include_router(
        create_matchups_router(
            ensure_fresh=AsyncMock(),
            require_data=lambda: data,
            page=lambda title, body: HTMLResponse(
                '<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width,initial-scale=1">'
                + f'<style>{CSS}</style></head><body><main class="wrap"><h1>{title}</h1>{body}</main></body></html>'
            ),
        )
    )
    owner.enterContext(
        patch(
            "routes.matchups.current_league_context",
            return_value=SimpleNamespace(projection=service),
        )
    )
    owner.enterContext(
        patch(
            "routes.matchups.current_account",
            return_value=SimpleNamespace(
                membership=SimpleNamespace(
                    league_id=membership_league or data["league"]["league_id"],
                    roster_id=roster_id,
                )
            ),
        )
    )
    client = TestClient(app)
    owner.addCleanup(client.close)
    return client


def authenticated_prepared(owner, *, empty=True, **fixture_options):
    """Disposable real account/session -> normal shared page renderer."""
    from tests.test_roster_diagnostic_http import DiagnosticHTTPTests

    f = DiagnosticHTTPTests()
    f.setUp()
    owner.addCleanup(f.doCleanups)
    data, service, now = prepared(owner, league_id="league-1", empty=empty, **fixture_options)
    base = f.f.f.data
    template = deepcopy(base["teams"][0])
    data["teams"] = [{**deepcopy(template), **team} for team in data["teams"]]
    base.update(data)
    owner.enterContext(
        patch("src.core.projection_intelligence.projection_service", service)
    )
    for route in ("teams", "matchups"):
        owner.enterContext(
            patch(
                f"routes.{route}.current_league_context",
                return_value=SimpleNamespace(projection=service),
            )
        )
    import dtos_app

    f.f.f.client.app.include_router(
        create_matchups_router(
            ensure_fresh=AsyncMock(), require_data=lambda: base, page=dtos_app.page
        )
    )
    return f, base, service, now


def recheck_fixture(owner):
    from routes.api import create_api_router

    fixture, data, service, now = authenticated_prepared(
        owner, empty=False, uncertain="bq", bench_position="RB",
    )
    client = fixture.f.f.client
    state = {"data": data, "last_error": None, "preparation_state": "ready"}
    sync = AsyncMock(return_value=state)
    client.app.include_router(create_api_router(
        ensure_fresh=AsyncMock(), require_data=lambda: state["data"],
        sync_sleeper=sync, state=state, league_id="league-1",
    ))
    published = data["season_matchups"]
    published["observed_at"] = published["weeks"]["8"]["observed_at"] = (
        now - timedelta(minutes=5)
    ).isoformat()
    return fixture, client, data, service, state, sync


async def publish_rb_lineup(data, service, *, backup_starts):
    """Replay conflicting stale and fresh submitted slots through preparation."""
    previous = data["season_matchups"]
    source = deepcopy(previous["weeks"]["8"]["rows"])
    original = source[0]["starters"][1]
    starter = "1-bq" if backup_starts else "1-r"
    for player in data["teams"][0]["players"]:
        if player["id"] in {original, starter}:
            player.update(roster_slot="Starter" if player["id"] == starter else "Bench",
                          starter_index=1 if player["id"] == starter else None)
    source[0]["starters"][1] = starter

    async def fetch(path):
        return deepcopy(previous["weeks"].get(path.rsplit("/", 1)[-1], {}).get("rows") or [])

    data["season_matchups"] = await prepare_season_matchups(
        data["league"], 8, source, fetch, previous=previous,
        observed_at=datetime.now(timezone.utc).isoformat(),
    )
    games = (data["team_strength"].get("lineup_review_schedule") or {}).get("games") or {}
    facts = []
    for key, row in games.items():
        week, team = key.split(":")
        if team == "BUF" and row:
            facts.append(dict(provider="nflverse", family="schedule", season=2026, week=int(week),
                              fingerprint=row["reference"], values=dict(
                                  game_type="REG", home_team=team, away_team="NYJ", kickoff=row["kickoff"])))
    with patch("services.global_evidence.retained_global_evidence", return_value=SimpleNamespace(read=lambda *a, **k: facts)):
        prepare_for_data(service, data)
