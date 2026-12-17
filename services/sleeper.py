"""Sleeper API synchronization and cache service for DTOS."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import tempfile
import threading
from dataclasses import asdict
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable

import httpx

from app_metadata import APPLICATION_NAME, VERSION
from src.core.data_platform import data_platform
from src.core.data_platform.normalization import PlayerIdentityResolver
from src.core.data_platform.provider_activation import refresh_public_market
from src.core.intelligence.cache import intelligence_cache
from src.core.history_context.results import standing_points
from src.core.provider_network import build_provider_network
from src.core.projection_intelligence import projection_service
from src.core.projection_intelligence.service import ProjectionService
from src.core.projection_intelligence.sleeper_provider import SleeperProjectionClient
from src.platform.lifecycle import HeavyWorkDeferred, lifecycle_coordinator
from src.platform.sync_diagnostics import SyncDiagnostics
from src.platform.runtime_errors import log_sync_failure
from src.core.sync_status import SYNC_ATTEMPT_BASELINE, safe_sync_state, synchronization_warning
from src.core.intelligence import sleeper_membership_verified
from src.platform.request_diagnostics import diagnosed, source_hooks, span
from src.core.valuation.automation import audit_market_calibration
from src.core.valuation_intelligence import build_valuation_intelligence
from services.history import player_history_evidence_batch
from services.standings import record_fields, standings_order
from services.matchup_season import number, source_player_actual
from config import (
    CACHE_FILE,
    LEAGUE_ID,
    LOG_LEVEL,
    REQUEST_TIMEOUT,
    SLEEPER_BASE,
    SYNC_MINUTES,
)

logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger("dtos.sleeper")

STATE: dict[str, Any] = {
    "data": {},
    "last_sync": None,
    "last_error": None,
    "syncing": False,
    "transactions_last_sync": None,
    "transactions_last_error": None,
    "transactions_syncing": False,
}
SYNC_LOCK = threading.Lock()
TRANSACTIONS_SYNC_LOCK = asyncio.Lock()
_LEAGUE_SYNC_LOCKS: dict[str, threading.Lock] = {}
_LEAGUE_TRANSACTION_LOCKS: dict[str, asyncio.Lock] = {}
SLEEPER_PROJECTION_CLIENT = SleeperProjectionClient(
    enabled=os.getenv("DTOS_SLEEPER_PROJECTIONS_ENABLED", "1").strip().lower()
    not in {"0", "false", "no", "off"}
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def selected_league_week(league: dict[str, Any], nfl_state: dict[str, Any] | None) -> int:
    """Resolve week within the selected league season, never another NFL season."""
    from src.core.intelligence.season_calendar import selected_league_week as select
    return select(league, nfl_state)


def league_cache_file(league_id: str) -> Path:
    """Resolve a league-specific cache while retaining the legacy default path."""
    if str(league_id) == str(LEAGUE_ID):
        return CACHE_FILE
    return CACHE_FILE.with_name(f"{CACHE_FILE.stem}.{league_id}{CACHE_FILE.suffix}")


def load_cache(
    *, state: dict[str, Any] | None = None, league_id: str = LEAGUE_ID,
) -> None:
    state = STATE if state is None else state
    cache_file = league_cache_file(league_id)
    if not cache_file.exists():
        return
    from src.platform.cache_budget import JSON_BUDGET, reusable
    if not reusable(cache_file, JSON_BUDGET):
        logger.warning("Cached league state requires source refresh under cache retention policy")
        return
    try:
        from src.platform.cache_json import load_cache_json
        with cache_file.open(encoding="utf-8") as handle:
            payload = load_cache_json(handle)
        cached_league = str(((payload.get("data") or {}).get("league") or {}).get("league_id") or league_id)
        if cached_league != str(league_id):
            raise ValueError("Cached Sleeper league identity does not match the requested runtime.")
        from src.core.intelligence.team_strength import restore_cached_week_keys
        restored_data = payload.get('data') or {}
        restore_cached_week_keys(restored_data)
        from services.player_evidence import bind_retained_actuals
        bind_retained_actuals(restored_data, expected_league_id=str(league_id))
        from src.core.intelligence.pick_context import publish_pick_context
        publish_pick_context(restored_data)
        state.update(safe_sync_state(payload))
        state["syncing"] = False
        state["transactions_syncing"] = False
    except Exception as exc:  # pragma: no cover
        log_sync_failure(exc, operation="cache_load")


def save_cache(
    *, state: dict[str, Any] | None = None, league_id: str = LEAGUE_ID,
) -> None:
    state = STATE if state is None else state
    cache_file = league_cache_file(league_id)
    temporary_path = None
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        payload = safe_sync_state({k: v for k, v in state.items() if not k.endswith("syncing")})
        encoder = json.JSONEncoder(separators=(",", ":"), ensure_ascii=False)
        from src.platform.cache_budget import json_admission
        with span('cache_size'):
            publication_bytes = sum(len(chunk.encode('utf-8')) for chunk in encoder.iterencode(payload))
        with ExitStack() as ownership:
            with span('cache_admission'):
                ownership.enter_context(json_admission(cache_file, CACHE_FILE, publication_bytes))
            with span('cache_lifecycle_wait'):
                phase = ownership.enter_context(lifecycle_coordinator.phase('cache_persistence'))
            phase.update({
                "serialization_state": "streaming",
                "cache_entry_count": len(payload),
            })
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=cache_file.parent,
                prefix=f".{cache_file.name}.", suffix=".tmp", delete=False,
            ) as handle:
                temporary_path = handle.name
                with span('cache_encode_write'):
                    for chunk in encoder.iterencode(payload):
                        handle.write(chunk)
                    handle.flush()
                with span('cache_fsync'):
                    os.fsync(handle.fileno())
            with span('cache_replace'):
                os.replace(temporary_path, cache_file)
            temporary_path = None
            phase["serialization_state"] = "complete"
    except Exception as exc:  # pragma: no cover
        log_sync_failure(exc, operation="cache_save")
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass


async def sleeper_get(client: httpx.AsyncClient, path: str) -> Any:
    return await data_platform.get_json(client, f"{SLEEPER_BASE}{path}")


def request_headers() -> dict[str, str]:
    """Return the shared DTOS identity used for Sleeper requests."""
    return {"User-Agent": f"{APPLICATION_NAME}/{VERSION} (+Front Office OS)"}


@diagnosed('sleeper_sync', activate=True, memory=True)
async def _sync_sleeper(
    force_players: bool = False,
    *,
    league_id: str = LEAGUE_ID,
    state: dict[str, Any] = STATE,
    projections: ProjectionService = projection_service,
    publish_data: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Fetch and normalize one explicitly identified Sleeper league state."""
    diagnostics = SyncDiagnostics(league_id)
    runtime_lock = _LEAGUE_SYNC_LOCKS.setdefault(str(league_id), threading.Lock())
    with runtime_lock:
        diagnostics.mark('league_lock_wait')
        if state["syncing"]:
            return state
        state["syncing"] = True
        last_valid = {
            "data": state.get("data") or {},
            "last_sync": state.get("last_sync"),
            "transactions_last_sync": state.get("transactions_last_sync"),
            "transactions_last_error": state.get("transactions_last_error"),
        }
        state[SYNC_ATTEMPT_BASELINE] = (bool(last_valid["data"].get("teams")), last_valid["last_sync"])
        try:
            lifecycle_context = lifecycle_coordinator.phase("sleeper_sync")
            lifecycle_context.__enter__()
            # The sync lease prevents a new coordinated FOIS flight. Reap its
            # idle process before allocating source/normalization publications.
            from src.core.fois.process_execution import retire_idle_fois_executor_sync
            await asyncio.to_thread(retire_idle_fois_executor_sync, force=True)
            diagnostics.mark('lifecycle_wait')
            timeout = httpx.Timeout(REQUEST_TIMEOUT)
            async with httpx.AsyncClient(
                timeout=timeout, headers=request_headers(), event_hooks=source_hooks(),
            ) as client:
                async def roster_snapshot():
                    rows = await sleeper_get(client, f"/league/{league_id}/rosters")
                    return rows, int(utcnow().timestamp() * 1000)

                league, users, roster_read, traded_picks, drafts, nfl_state = await asyncio.gather(
                    sleeper_get(client, f"/league/{league_id}"),
                    sleeper_get(client, f"/league/{league_id}/users"),
                    roster_snapshot(),
                    sleeper_get(client, f"/league/{league_id}/traded_picks"),
                    sleeper_get(client, f"/league/{league_id}/drafts"),
                    sleeper_get(client, "/state/nfl"),
                )
                rosters, roster_observed_ms = roster_read
                from src.core.intelligence.league_clock import publish_nfl_clock
                publish_nfl_clock(nfl_state)

                # Global NFL state can already describe the next season while
                # this connected league still describes the completed season.
                # Never fetch/publish another season's projections into it.
                projection_season = int(league["season"])
                matchup_week = selected_league_week(league, nfl_state)

                matchups, transactions, trending_adds, trending_drops = await asyncio.gather(
                    sleeper_get(client, f"/league/{league_id}/matchups/{matchup_week}"),
                    sleeper_get(client, f"/league/{league_id}/transactions/{matchup_week}"),
                    sleeper_get(client, "/players/nfl/trending/add?lookback_hours=24&limit=50"),
                    sleeper_get(client, "/players/nfl/trending/drop?lookback_hours=24&limit=50"),
                )
                from services.matchup_season import prepare_season_matchups
                from services.matchup_projections import capture_pregame
                previous_data = last_valid['data']
                previous_matchups = previous_data.get('season_matchups')
                prior_pregame = capture_pregame(previous_data, previous_data.get('projection_intelligence'))
                if prior_pregame:
                    previous_matchups = dict(previous_matchups, pregame={
                        **(previous_matchups.get('pregame') or {}), str(prior_pregame['week']): prior_pregame,
                    })
                season_matchups = await prepare_season_matchups(
                    league, matchup_week, matchups,
                    lambda path: sleeper_get(client, path), observed_at=utcnow().isoformat(),
                    previous=previous_matchups,
                    nfl_state=nfl_state,
                )
                from src.core.history_context.transaction_periods import acquire_previous_periods
                season_transactions, transaction_acquisition = await acquire_previous_periods(
                    league, matchup_week, transactions, state.get('data') or {},
                    lambda path: sleeper_get(client, path), observed_at=lambda: utcnow().isoformat(),
                )
                draft_picks = []
                from services.franchise_planning import rookie_index, selections as compact_selections
                active_draft_selections = {}
                active_draft_taken = {}
                draft_last_pick_evidence = {}
                for index, draft in enumerate(drafts or ()):
                    draft_id = str(draft.get("draft_id") or "")
                    status = str(draft.get("status") or "").casefold()
                    rookie_started = (status in {'drafting', 'paused'} and draft.get('type') == 'linear'
                                      and (draft.get('settings') or {}).get('player_type') == 1)
                    if draft_id and (status == "complete" or rookie_started):
                        selections = await sleeper_get(client, f"/draft/{draft_id}/picks")
                        detail = await sleeper_get(client, f"/draft/{draft_id}")
                        if isinstance(detail, dict) and str(detail.get("draft_id")) == draft_id and str(detail.get("league_id")) == str(league_id):
                            drafts[index] = {**draft, **detail}
                            picked_at = detail.get('last_picked')
                            if (detail.get('status') == status and type(picked_at) is int
                                    and picked_at == draft.get('last_picked')):
                                draft_last_pick_evidence[draft_id] = picked_at
                        if status == 'complete':
                            draft_picks.extend(selections or ())
                        elif (isinstance(selections, list) and all(isinstance(row, dict)
                              and str(row.get('draft_id')) == draft_id and type(row.get('round')) is int
                              and type(row.get('draft_slot')) is int for row in selections)):
                            active_draft_selections[draft_id] = compact_selections(selections)
                            active_draft_taken[draft_id] = {(row['round'], row['draft_slot']) for row in selections}

                cached_players = (state.get("data") or {}).get("players") or {}
                players_fetched_at = (state.get("data") or {}).get("players_fetched_at")
                players_stale = True
                if players_fetched_at:
                    try:
                        age = utcnow() - datetime.fromisoformat(players_fetched_at)
                        players_stale = age > timedelta(hours=24)
                    except ValueError:
                        pass
                fetched_player_catalog = force_players or not cached_players or players_stale
                if fetched_player_catalog:
                    players = await sleeper_get(client, "/players/nfl")
                    players_fetched_at = utcnow().isoformat()
                else:
                    players = cached_players

                market_data = await refresh_public_market(
                    client, (state.get("data") or {}).get("market_data")
                )
                projection_payload = None
                projection_bytes = 0
                projection_transport = None
                projection_week_payloads: list[tuple[int, Any]] = []
                projection_claimed = projections.begin_external_refresh()
                if projection_claimed:
                    try:
                        projection_payload, projection_bytes, projection_transport = await SLEEPER_PROJECTION_CLIENT.fetch(
                            client,
                            season=projection_season,
                            week=matchup_week,
                        )
                        for projection_week in range(1, 19):
                            if projection_week <= matchup_week:
                                continue
                            try:
                                week_payload, week_bytes, _week_transport = await SLEEPER_PROJECTION_CLIENT.fetch(
                                    client, season=projection_season, week=projection_week,
                                )
                                projection_week_payloads.append((projection_week, week_payload))
                                projection_bytes += week_bytes
                            except Exception as exc:
                                projection_week_payloads.append((projection_week, None))
                                logger.info(
                                    "Sleeper projection Week %s is unavailable: %s",
                                    projection_week, type(exc).__name__,
                                )
                    except Exception as exc:
                        projections.fail_external_refresh(
                            exc, transport_details=SLEEPER_PROJECTION_CLIENT.last_transport,
                            league_id=str(league_id),
                        )
                        logger.warning("Optional Sleeper projection refresh failed: %s", type(exc).__name__)

            diagnostics.mark('source_acquisition')
            user_by_id = {str(u.get("user_id")): u for u in users}
            team_rows = []
            history_by_player = player_history_evidence_batch(
                league_id, {str(pid) for roster in rosters for pid in (roster.get("players") or [])},
            )
            for roster in rosters:
                owner_id = str(roster.get("owner_id") or "")
                owner = user_by_id.get(owner_id, {})
                settings = roster.get("settings") or {}
                player_ids = roster.get("players") or []
                value_members = set(map(str, player_ids))
                starter_list = [str(x) for x in (roster.get("starters") or [])]
                starter_ids = set(starter_list)
                starter_index = {pid: idx for idx, pid in enumerate(starter_list)}
                lineup_slots = [slot for slot in (league.get("roster_positions") or []) if slot not in {"BN", "IR", "TAXI"}]
                player_rows = []
                for player_id in player_ids:
                    p = players.get(str(player_id), {}) if isinstance(players, dict) else {}
                    full_name = p.get("full_name") or " ".join(
                        part for part in [p.get("first_name"), p.get("last_name")] if part
                    ) or str(player_id)
                    reserve_ids = set(str(x) for x in (roster.get("reserve") or []))
                    taxi_ids = set(str(x) for x in (roster.get("taxi") or []))
                    pid = str(player_id)
                    if pid in starter_ids:
                        roster_slot = "Starter"
                    elif pid in taxi_ids:
                        roster_slot = "Taxi"
                    elif pid in reserve_ids:
                        roster_slot = "IR"
                    else:
                        roster_slot = "Bench"
                    player_rows.append({
                        "id": pid,
                        "name": full_name,
                        "position": p.get("position") or "—",
                        "team": p.get("team") or "Vacant",
                        "age": p.get("age"),
                        "bye_week": p.get("bye_week"),
                        "starter": pid in starter_ids,
                        "starter_index": starter_index.get(pid),
                        "starter_slot": lineup_slots[starter_index[pid]] if pid in starter_index and starter_index[pid] < len(lineup_slots) else None,
                        "roster_slot": roster_slot,
                        "historical_evidence": history_by_player[pid],
                    })
                slot_order = {"Starter": 0, "Bench": 1, "IR": 2, "Taxi": 3}
                pos_order = {"QB": 0, "RB": 1, "WR": 2, "TE": 3, "K": 4, "DEF": 5}
                player_rows.sort(key=lambda p: (slot_order.get(p["roster_slot"], 9), pos_order.get(p["position"], 8), p["name"]))
                from src.core.team_identity import sleeper_franchise_name
                franchise_name = sleeper_franchise_name(roster, owner)
                team_rows.append({
                    "roster_id": roster.get("roster_id"),
                    "owner_id": owner_id,
                    "co_owners": list(map(str, roster.get("co_owners") or ())),
                    "owner": owner.get("display_name") or owner.get("username") or "Unassigned",
                    "team_name": franchise_name or owner.get("display_name") or "Unassigned Franchise",
                    "verified_franchise_name": franchise_name,
                    "avatar": owner.get("avatar"),
                    "official_standing_rank": settings.get("rank"),
                    **record_fields(settings),
                    "division": settings.get("division"),
                    "points_for": standing_points(settings, "fpts"),
                    "points_against": standing_points(settings, "fpts_against"),
                    "max_points": standing_points(settings, 'ppts'),
                    "sleeper_membership_verified": sleeper_membership_verified(roster),
                    "value_membership_verified": isinstance(roster.get("players"), list) and
                    all(str(pid) in value_members for group in ("reserve", "taxi", "starters")
                        for pid in roster.get(group) or () if str(pid) not in ("0", "")),
                    "players": player_rows,
                })
            team_rows = standings_order({"league": league, "teams": team_rows})["teams"]

            # Build a complete future-pick ledger, including untraded original picks.
            try:
                current_season = int(league.get("season") or utcnow().year)
            except (TypeError, ValueError):
                current_season = utcnow().year
            future_years = {current_season + offset for offset in (1, 2, 3)}
            future_years.update(
                int(pick.get("season"))
                for pick in traded_picks
                if str(pick.get("season") or "").isdigit() and int(pick.get("season")) > current_season
            )
            draft_rounds = int((league.get("settings") or {}).get("draft_rounds") or 4)
            roster_name_by_id = {int(team["roster_id"]): team["team_name"] for team in team_rows}
            traded_owner = {}
            for pick in traded_picks:
                try:
                    key = (int(pick.get("season")), int(pick.get("round")), int(pick.get("roster_id")))
                    traded_owner[key] = int(pick.get("owner_id"))
                except (TypeError, ValueError):
                    continue

            from src.core.intelligence.pick_context import active_draft_slots
            active_slots = active_draft_slots({'drafts': drafts}, str(league_id), set(roster_name_by_id))
            if current_season in active_slots and active_slots[current_season][0] in active_draft_taken:
                future_years.add(current_season)
            pick_ledger = []
            for season in sorted(future_years):
                draft_id, active_rounds, slots = active_slots.get(season, (None, 0, {}))
                for original_roster_id in sorted(roster_name_by_id):
                    for round_number in range(1, (active_rounds if draft_id in active_draft_taken else draft_rounds) + 1):
                        if (round_number, slots.get(original_roster_id)) in active_draft_taken.get(draft_id, ()):
                            continue
                        current_owner_id = traded_owner.get(
                            (season, round_number, original_roster_id), original_roster_id
                        )
                        pick_ledger.append({
                            "season": season,
                            "round": round_number,
                            "original_roster_id": original_roster_id,
                            "original_team": roster_name_by_id.get(original_roster_id, "Unassigned Franchise"),
                            "current_owner_id": current_owner_id,
                            "current_owner": roster_name_by_id.get(current_owner_id, "Unassigned Franchise"),
                            "is_traded": current_owner_id != original_roster_id,
                        })

            for team in team_rows:
                roster_id = int(team["roster_id"])
                team["picks_owned"] = [p for p in pick_ledger if p["current_owner_id"] == roster_id]
                team["picks_traded_away"] = [
                    p for p in pick_ledger
                    if p["original_roster_id"] == roster_id and p["current_owner_id"] != roster_id
                ]
                team["pick_counts"] = {
                    str(round_number): sum(1 for p in team["picks_owned"] if p["round"] == round_number)
                    for round_number in range(1, draft_rounds + 1)
                }

            matchup_by_roster = {str(m.get("roster_id")): m for m in matchups}
            matchup_groups: dict[str, list[dict[str, Any]]] = {}
            for team in team_rows:
                m = matchup_by_roster.get(str(team["roster_id"]), {})
                matchup_id = str(m.get("matchup_id") or "Unassigned")
                players_points = m.get("players_points") or {}
                starters = [str(x) for x in (m.get("starters") or [])]
                starter_points = {pid: source_player_actual(m, pid, index)
                                  for index, pid in enumerate(starters)}
                team_player_by_id = {str(p["id"]): p for p in team.get("players", [])}
                lineup = []
                for index, player_id in enumerate(starters):
                    player = team_player_by_id.get(player_id, {
                        "id": player_id, "name": player_id, "position": "—", "team": "Vacant"
                    })
                    lineup.append({
                        "id": player_id,
                        "name": player.get("name") or player_id,
                        "position": player.get("position") or "—",
                        "nfl_team": player.get("team") or "Vacant",
                        "slot": player.get("starter_slot") or (
                            lineup_slots[index] if index < len(lineup_slots) else "START"
                        ),
                        "points": starter_points[player_id],
                    })
                bench = []
                for player_id in (m.get("players") or []):
                    pid = str(player_id)
                    if pid in set(starters):
                        continue
                    player = team_player_by_id.get(pid)
                    if not player:
                        continue
                    bench.append({
                        "id": pid,
                        "name": player.get("name") or pid,
                        "position": player.get("position") or "—",
                        "nfl_team": player.get("team") or "Vacant",
                        "points": source_player_actual(m, pid),
                    })
                matchup_groups.setdefault(matchup_id, []).append({
                    "team": team["team_name"],
                    "owner": team["owner"],
                    "points": round(number(m.get("points")), 2) if number(m.get("points")) is not None else None,
                    "custom_points": m.get("custom_points"),
                    "roster_id": team["roster_id"],
                    "record": f'{team["wins"]}-{team["losses"]}-{team["ties"]}',
                    "lineup": lineup,
                    "bench": sorted(bench, key=lambda p: (p["points"] is None, -(p["points"] if p["points"] is not None else 0), p["name"])),
                })

            resolver = PlayerIdentityResolver(players if isinstance(players, dict) else {})
            normalized_players = {player_id: asdict(player) for player_id in players if (player := resolver.resolve(player_id))} if isinstance(players, dict) else {}
            diagnostics.mark('roster_identity')
            synced_at = utcnow().isoformat()
            for provider_name, records in (
                ("Sleeper Players", len(players) if isinstance(players, dict) else 0),
                ("Sleeper Trending", len(trending_adds) + len(trending_drops)),
                ("Sleeper Transactions", len(transactions)),
            ):
                market_data["provider_status"][provider_name] = {
                    "enabled": True,
                    "status": "healthy",
                    "last_refresh": synced_at,
                    "next_refresh": (utcnow() + timedelta(minutes=SYNC_MINUTES)).isoformat(),
                    "refresh_result": "success",
                    "records_retrieved": records,
                    "reason": None,
                }
            previous_data = state.get("data") or {}
            retained_history = {
                "calibration_state": previous_data.get("calibration_state") or {},
                "calibration_history": previous_data.get("calibration_history") or [],
                "provider_reliability_history": previous_data.get("provider_reliability_history") or [],
                "valuation_intelligence_timeline": previous_data.get("valuation_intelligence_timeline") or {},
                "valuation_intelligence": previous_data.get("valuation_intelligence") or {},
                "brain_semantic_metrics": previous_data.get("brain_semantic_metrics") or {},
            }
            # Finish provider normalization before exposing the replacement league
            # publication. Readers may keep the prior coherent snapshot while
            # this bounded preparation runs; no partially normalized table leaks.
            from src.core.valuation.normalization import prepare_market_normalization
            from src.core.relevant_players.service import prepare_ranking_player_names
            await asyncio.to_thread(prepare_market_normalization, market_data)
            diagnostics.mark('market_normalization')
            candidate = {
                "league": league,
                "scoring_settings": league.get("scoring_settings") or {},
                "league_settings": league.get("settings") or {},
                "roster_positions": league.get("roster_positions") or [],
                "owners": users,
                "teams": team_rows,
                "roster_observed_ms": roster_observed_ms,
                "traded_picks": traded_picks,
                "pick_ledger": pick_ledger,
                "drafts": drafts,
                "draft_picks": draft_picks,
                "active_draft_selections": active_draft_selections,
                "draft_last_pick_evidence": draft_last_pick_evidence,
                "rookie_index": (rookie_index(players, league["season"], nfl_state)
                                 if fetched_player_catalog or not previous_data.get("rookie_index")
                                 or str((previous_data.get("league") or {}).get("season")) != str(league["season"])
                                 else previous_data["rookie_index"]),
                "transactions": transactions,
                "season_transactions": season_transactions,
                "transaction_acquisition": transaction_acquisition,
                "matchups": matchup_groups,
                "season_matchups": season_matchups,
                "nfl_state": nfl_state,
                "week": matchup_week,
                "players": players,
                "normalized_players": normalized_players,
                "trending_players": {"adds": trending_adds, "drops": trending_drops, "source": "Sleeper", "updated_at": utcnow().isoformat()},
                "players_fetched_at": players_fetched_at,
                "sleeper_ranking_names": (prepare_ranking_player_names(players) if fetched_player_catalog
                                          else previous_data.get('sleeper_ranking_names') or {}),
                "market_data": market_data,
                **retained_history,
            }
            from src.core.history_context import minimal_metadata_store
            from src.core.intelligence.pick_context import prepare_pick_context
            await asyncio.to_thread(prepare_pick_context, candidate, minimal_metadata_store, observed_at=synced_at)
            if publish_data is None:
                state['data'] = candidate
            else:
                publish_data(candidate)
            # Drop synchronization-only references before provider, valuation,
            # and persistence phases allocate their own bounded working sets.
            del previous_data, retained_history, cached_players
            del history_by_player, user_by_id, matchup_by_roster, resolver
            state["last_sync"] = synced_at
            state["last_error"] = None
            state["transactions_last_sync"] = synced_at
            state["transactions_last_error"] = None
            from src.core.history_context import canonical_history_store
            from src.core.relevant_players import (
                apply_relevant_player_filter, build_relevant_player_universe,
            )
            canonical_history_store.update_current(league_id, state["data"])
            diagnostics.mark('initial_history')
            from src.core.valuation.ranking import prepare_global_player_ranks
            state["data"]["global_player_ranks"] = await asyncio.to_thread(prepare_global_player_ranks, state["data"])
            diagnostics.mark('global_ranks')
            state["data"]["relevant_player_universe"] = await asyncio.to_thread(
                build_relevant_player_universe,
                state["data"], canonical_history_store, league_id,
            )
            apply_relevant_player_filter(
                state["data"], state["data"]["relevant_player_universe"],
            )
            # Keep global ranks for the selected runtime's members without
            # retaining another full catalog or recomputing a league percentile.
            rank_members = set(state["data"]["relevant_player_universe"]["member_ids"])
            global_ranks = state["data"]["global_player_ranks"]
            global_ranks["players"] = {key: row for key, row in global_ranks["players"].items()
                if key.removeprefix("player:") in rank_members}
            diagnostics.mark('relevance')
            try:
                with lifecycle_coordinator.phase("provider_network") as phase:
                    await asyncio.to_thread(build_provider_network, state["data"], state)
                    phase["provider_count"] = len(
                        (state["data"].get("provider_network") or {}).get("providers") or []
                    )
                diagnostics.mark('provider_network')
                try:
                    if projection_payload is not None:
                        with span('projection_publish', memory=True):
                            await asyncio.to_thread(
                                projections.publish_horizon,
                                {matchup_week: projection_payload, **dict(projection_week_payloads)},
                                data=state["data"], league_id=league_id,
                                season=projection_season, current_week=matchup_week,
                                response_bytes=projection_bytes, transport_details=projection_transport,
                            )
                    else:
                        restored = projections.restore_into(state["data"])
                        if not restored:
                            await asyncio.to_thread(
                                projections.generate, state["data"], league_id,
                            )
                except Exception:
                    logger.exception(
                        "Projection generation failed; canonical intelligence will publish an explicit unavailable state"
                    )
                diagnostics.mark('projections')
                try:
                    from src.core.intelligence.team_strength import prepare_for_data
                    from src.core.intelligence.strength_history import record_strength_history
                    from src.core.history_context.metadata import minimal_metadata_store
                    with span('team_strength_prepare', memory=True):
                        strength = await asyncio.to_thread(prepare_for_data, projections, state['data'])
                    await asyncio.to_thread(record_strength_history, minimal_metadata_store, strength,
                                            observed_at=utcnow().isoformat())
                except Exception:
                    state['data'].pop('team_strength', None)
                    logger.exception('Team Strength preparation unavailable; projection evidence remains separate')
                from services.weekly_lineups import capture_week
                from services.value_archive import restore_lineups, save_lineups
                try:
                    await asyncio.to_thread(restore_lineups, state['data'])
                except Exception:
                    logger.exception("Week evidence restoration deferred")
                capture_week(state['data'], utcnow().isoformat())
                try:
                    await asyncio.to_thread(save_lineups, state['data'], synced_at)
                except Exception:
                    logger.exception("Week evidence publication deferred")
                pregame = capture_pregame(state['data'], projections.snapshot())
                if pregame:
                    season_matchups.setdefault('pregame', {})[str(pregame['week'])] = pregame
                diagnostics.mark('team_strength')
                with lifecycle_coordinator.phase("valuation_intelligence") as phase:
                    from services.player_evidence import prepare_player_production
                    with span('production_prepare'):
                        production_evidence = await asyncio.to_thread(
                            prepare_player_production, state["data"],
                            expected_league_id=league_id, as_of=utcnow().isoformat(),
                        )
                    state["data"]["canonical_player_production"] = production_evidence
                    with span('valuation_prepare'):
                        await asyncio.to_thread(build_valuation_intelligence, state["data"], state)
                    phase["canonical_generation"] = (
                        state["data"].get("valuation_intelligence") or {}
                    ).get("generated_at")
                diagnostics.mark('valuation')
                await asyncio.to_thread(audit_market_calibration, state["data"], state, apply=True)
                diagnostics.mark('calibration')
            except Exception:
                logger.exception("Provider network or automated market calibration audit failed")
                state["data"]["calibration_error"] = "Provider evidence evaluation failed; no model adjustment was applied."
            canonical_history_store.update_current(league_id, state["data"])
            minimal_metadata_store.record_sync_generation(league_id, synced_at)
            diagnostics.mark('final_history')
            from src.core.intelligence_memory import checkpoint_pipeline
            try:
                with span('checkpoint_prepare', memory=True):
                    await asyncio.to_thread(
                        checkpoint_pipeline.ingest_runtime, state["data"], observed_at=synced_at,
                    )
            except Exception:
                logger.exception("Intelligence checkpoint ingestion failed")
            diagnostics.mark('checkpoints')
            try:
                from services.value_archive import prepare as prepare_value
                await asyncio.to_thread(prepare_value, state['data'], synced_at)
            except Exception:
                logger.exception("Franchise observation deferred")
            save_cache(state=state, league_id=league_id)
            diagnostics.mark('cache_publication')
            intelligence_cache.invalidate("snapshot:")
            intelligence_cache.invalidate("crawl:")
            logger.info("Sleeper sync complete: %s teams", len(team_rows))
            state['preparation_state'] = 'ready'
        except HeavyWorkDeferred:
            # The source request never began. This is scheduling, not a source
            # failure or evidence that the retained roster does not exist.
            state['preparation_state'] = 'waiting_for_capacity'
            raise
        except Exception as exc:
            # Candidate construction mutates process-local working state before
            # the final durable cache publication. Any uncaught preparation
            # failure must restore the exact last-valid read generation.
            if publish_data is None:
                state['data'] = last_valid['data']
            else:
                publish_data(last_valid['data'])
            state["last_sync"] = last_valid["last_sync"]
            state["transactions_last_sync"] = last_valid["transactions_last_sync"]
            state["transactions_last_error"] = last_valid["transactions_last_error"]
            state["last_error"] = synchronization_warning(state)
            state['preparation_state'] = 'failed'
            log_sync_failure(exc, operation="league_sync")
        finally:
            state["syncing"] = False
            state.pop(SYNC_ATTEMPT_BASELINE, None)
            if "lifecycle_context" in locals():
                lifecycle_context.__exit__(None, None, None)
            diagnostics.finish(failed=bool(state.get('last_error')),
                               deferred=state.get('preparation_state') == 'waiting_for_capacity')
        return state


async def sync_sleeper(force_players: bool = False, *, publish_data=None) -> dict[str, Any]:
    """Synchronize Sleeper without blocking the application event loop."""
    return await sync_sleeper_league(LEAGUE_ID, STATE, force_players=force_players,
                                    projections=projection_service, publish_data=publish_data)


async def sync_sleeper_league(
    league_id: str,
    state: dict[str, Any],
    *,
    force_players: bool = False,
    projections: ProjectionService | None = None,
    publish_data: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    """Synchronize a league without replacing process-global league state."""
    service = projections or ProjectionService(league_id=str(league_id))
    loop = asyncio.get_running_loop()

    def commit(data):
        # Only the sync worker waits here. Never acquire an asyncio lock from
        # the worker's private loop or block the request-serving event loop.
        asyncio.run_coroutine_threadsafe(publish_data(data), loop).result()

    worker = asyncio.create_task(asyncio.to_thread(
        lambda: asyncio.run(_sync_sleeper(
            force_players=force_players,
            league_id=str(league_id),
            state=state,
            projections=service,
            publish_data=commit if publish_data is not None else None,
        )),
    ))
    try:
        return await asyncio.shield(worker)
    except HeavyWorkDeferred:
        # Existing startup/periodic/manual callers consume the state contract.
        # Cold runtime acquisition translates this typed state into deferral;
        # do not kill the global refresh loop or turn scheduling into success.
        return state
    except asyncio.CancelledError:
        # Eviction/shutdown cannot abandon a still-writing league sync thread.
        while not worker.done():
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        # Observe a failed worker without replacing the caller's cancellation.
        if not worker.cancelled():
            worker.exception()
        raise


async def sync_transactions(
    *, state: dict[str, Any] = STATE, league_id: str = LEAGUE_ID,
    publish_data: Callable[..., Awaitable[None]] | None = None,
) -> bool:
    """Refresh only the cached transaction list from Sleeper."""
    transaction_lock = _LEAGUE_TRANSACTION_LOCKS.setdefault(
        str(league_id), asyncio.Lock(),
    )
    async with transaction_lock:
        if state.get("transactions_syncing"):
            return False
        state["transactions_syncing"] = True
        try:
            data = state.get("data") or {}
            if not data:
                raise RuntimeError("League data must be loaded before refreshing transactions.")
            week = int(data.get("week") or 1)
            timeout = httpx.Timeout(REQUEST_TIMEOUT)
            async with httpx.AsyncClient(
                timeout=timeout, headers=request_headers()
            ) as client:
                transactions = await sleeper_get(
                    client, f"/league/{league_id}/transactions/{week}"
                )
            from src.core.history_context.transaction_periods import current_period_metadata
            acquisition = current_period_metadata(data, week, transactions, utcnow().isoformat())
            if publish_data is not None:
                # Only the bounded source mutation holds the owner lock;
                # network, checkpoints and persistence stay outside it.
                await publish_data(data, transactions, week, acquisition=acquisition)
            else:
                data['transactions'] = transactions
                data.setdefault('season_transactions', {})[str(week)] = transactions
                data['transaction_acquisition'] = acquisition
            from src.core.history_context import canonical_history_store
            canonical_history_store.update_current(league_id, data)
            state["transactions_last_sync"] = utcnow().isoformat()
            state["transactions_last_error"] = None
            from src.core.intelligence_memory import checkpoint_pipeline
            await asyncio.to_thread(
                checkpoint_pipeline.ingest_transactions, data, transactions,
                observed_at=state["transactions_last_sync"],
            )
            save_cache(state=state, league_id=league_id)
            intelligence_cache.invalidate("snapshot:")
            intelligence_cache.invalidate("crawl:")
            logger.info("Transaction sync complete: %s transactions", len(transactions))
            return True
        except Exception as exc:
            state["transactions_last_error"] = synchronization_warning(state, transactions=True)
            log_sync_failure(exc, operation="transaction_sync")
            return False
        finally:
            state["transactions_syncing"] = False



async def ensure_data_fresh(*, publish_data=None) -> None:
    """Queue a cached Sleeper refresh without delaying the calling route."""
    if not STATE.get("data"):
        start_sleeper_sync(force_players=True, publish_data=publish_data)
        return
    last_sync = STATE.get("last_sync")
    if not last_sync:
        start_sleeper_sync(publish_data=publish_data)
        return
    try:
        age = utcnow() - datetime.fromisoformat(last_sync)
    except (TypeError, ValueError):
        start_sleeper_sync(publish_data=publish_data)
        return
    if age > timedelta(minutes=SYNC_MINUTES):
        start_sleeper_sync(publish_data=publish_data)


_SLEEPER_SYNC_TASK: asyncio.Task[dict[str, Any]] | None = None


def start_sleeper_sync(
    *, force_players: bool = False, publish_data=None,
) -> asyncio.Task[dict[str, Any]]:
    """Return the one tracked in-process refresh task for this app worker."""
    global _SLEEPER_SYNC_TASK
    if _SLEEPER_SYNC_TASK is None or _SLEEPER_SYNC_TASK.done():
        _SLEEPER_SYNC_TASK = asyncio.create_task(
            sync_sleeper(force_players=force_players, publish_data=publish_data),
            name="dtos-sleeper-sync",
        )
    return _SLEEPER_SYNC_TASK

