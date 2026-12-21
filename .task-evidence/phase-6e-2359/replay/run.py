"""Read-only four-format replay. Provider retrieval and application execution are separate."""
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter, process_time
from unittest.mock import patch
import asyncio
import csv
import hashlib
import json
import os
import resource
import sys
import tempfile

import httpx

ARCHIVE = Path("/archive/.task-evidence/phase-6d-2357/production")
FROZEN = Path("/freeze")
OUT = Path("/output")
HEAD = os.environ.get("DTOS_BENCH_HEAD", "")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, sort_keys=True, default=str) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def configs():
    with (ARCHIVE / "method/funnel.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 56
    assert sum(r["strategy"] == "WIN NOW" for r in rows) == 24
    return rows


def views():
    return [read(ARCHIVE / f"inputs/occupancy{i}.json") for i in range(4)]


async def capture():
    # Existing public provider clients. This is the only network-enabled step.
    from src.core.data_platform.provider_activation import refresh_public_market
    from src.core.projection_intelligence.sleeper_provider import SleeperProjectionClient

    clubs = views()
    owned = {pid for cfg in clubs for roster in cfg["teams"].values() for pid in roster}
    existing = read(ARCHIVE / "inputs/configurations.json")
    season, = {int(x["season"]) for x in existing}
    minimum_week = min(x["settings"]["trade_deadline"] for x in existing)
    FROZEN.mkdir(exist_ok=True)
    calls = Counter()
    failure = {}
    at = datetime.now(timezone.utc).isoformat()
    async with httpx.AsyncClient(timeout=35, follow_redirects=False, event_hooks={
        "request": [lambda _: count(calls)]}) as client:
        response = await client.get("https://api.sleeper.app/v1/players/nfl")
        response.raise_for_status()
        all_players = response.json()
        players = {i: all_players[i] for i in sorted(owned) if i in all_players}
        # Exclude private sleeper resources. Retain only fields used by DTOS.
        keys = {"first_name", "last_name", "full_name", "position", "fantasy_positions", "team",
                "age", "status", "injury_status", "years_exp", "player_id"}
        players = {i: {k: p[k] for k in keys if k in p} for i, p in players.items()}
        source = SleeperProjectionClient()
        rows = {}
        for week in range(minimum_week, 19):
            try:
                payload, _, _ = await source.fetch(client, season=season, week=week)
                if not isinstance(payload, list):
                    raise ValueError("Expected Sleeper's bulk row array")
                rows[week] = [r for r in payload if isinstance(r, dict) and str(r.get("player_id")) in owned]
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                failure[week] = type(exc).__name__
        market = await refresh_public_market(client)
    market["providers"] = {provider: {str(k): v for k, v in provider_rows.items() if str(k) in owned}
                           for provider, provider_rows in market.get("providers", {}).items()}
    # Require genuinely usable live evidence. Empty payloads cannot prove 56 conclusions.
    receipt = dict(captured_at=at, season=season, source="recovered historical rosters with one fresh public feed",
        owned=len(owned), players_matched=len(players), week_rows={w: len(r) for w, r in rows.items()},
        misses=failure, prices={p: len(r) for p, r in market["providers"].items()}, provider_requests=sum(calls.values()),
        caveats=["archived reserve designations", "partial pick ownership: exact recorded packages only",
                 "current player records on a historical simulated trade window",
                 "standings and schedule not reconstructed"])
    write(OUT / "capture.json", receipt)
    print("CAPTURE " + json.dumps(receipt), flush=True)
    assert len(players) and any(rows.values()) and any(market["providers"].values()), "Capture lacks usable evidence"
    for name, value in (("players", players), ("weeks", rows), ("market", market)):
        write(FROZEN / (name + ".json"), value)
    receipt["sha256"] = {p.name: digest(p) for p in sorted(FROZEN.glob("*.json"))}
    write(OUT / "capture.json", receipt)


async def count(calls):
    calls["http"] += 1


def evidence_path(root):
    for key in ("CACHE", "PROJECTION_DB", "METADATA_DB", "INTELLIGENCE_CHECKPOINT",
                "FOIS_DB", "HISTORY_DB", "ACCOUNT_DB"):
        name = key + (".json" if key == "CACHE" else ".sqlite3")
        os.environ[f"DTOS_{key}_FILE"] = str(root / name)
    os.environ.update(DTOS_DURABLE_HISTORY_REQUIRED="0", SLEEPER_BASE_URL="http://127.0.0.1:9/v1",
                      DTOS_FIXTURE_ROOT=str(root), DTOS_HISTORY_STORAGE_ROOT=str(root),
                      DTOS_SLEEPER_SEASON_CACHE_ROOT=str(root / "seasons"))


def pick_claims(index):
    # Recorded proposal and counterparties yield bounded inferred ownership.
    # Claim only consistent observed identities; leave unobserved picks absent.
    ledger = defaultdict(set)
    for row in read(ARCHIVE / "method/targets.json"):
        if row["i"] != index:
            continue
        for club, field in ((row["a"], "give"), (row["b"], "take")):
            for pid in row[field]:
                if "-R" in pid:
                    year, rnd, origin = pid.split("-")
                    ledger[(int(year), int(rnd[1:]), int(origin))].add(club)
    return {p: next(iter(owners)) for p, owners in ledger.items() if len(owners) == 1}


def prepared(index, root, roster_spec, config, players, projections, market):
    from services.global_evidence import retained_global_evidence
    from src.core.intelligence.pick_context import publish_pick_context
    from src.core.intelligence.team_strength import prepare_for_data
    from src.core.projection_intelligence.service import ProjectionService
    from src.core.valuation.normalization import prepare_market_normalization

    week = config["settings"]["trade_deadline"]
    season = int(config["season"])
    league_id = f"offline-{index}"
    roster_positions = config["slots"]
    scoring_settings = config["scoring"]
    settings = dict(config["settings"], **{k: v for k, v in roster_spec["rules"].items()
        if k not in config["settings"]})
    settings.update(leg=week, last_scored_leg=week-1, start_week=1, disable_trades=0)
    league = dict(league_id=league_id, name=f"Format {index}", season=str(season),
        sport="nfl", status="in_season", roster_positions=roster_positions, scoring_settings=scoring_settings,
        settings=settings, total_rosters=config["teams"])
    roster = {}
    teams = []
    for rid, ids in sorted(roster_spec["teams"].items(), key=lambda item: int(item[0])):
        rows = []
        for pid, slot in ids.items():
            raw = players.get(pid, {})
            p = dict(raw, id=pid, name=raw.get("full_name") or pid, roster_slot=slot)
            rows.append(p)
            roster[pid] = raw or {"player_id": pid}
        teams.append(dict(roster_id=int(rid), team_name=f"Club {rid}", owner=f"Manager {rid}",
            players=rows, picks_owned=[], value_membership_verified=True, sleeper_membership_verified=True))
    assert [t["roster_id"] for t in teams] == list(range(1, len(teams)+1))
    known_picks = pick_claims(index)
    picks = []
    for (year, round_no, origin), owner in sorted(known_picks.items()):
        pick = dict(season=year, round=round_no, original_team=f"Club {origin}",
                    original_roster_id=origin, current_owner_id=owner)
        picks.append(pick)
        teams[owner-1]["picks_owned"].append(pick)
    traded = [dict(season=str(p["season"]), round=p["round"], roster_id=p["original_roster_id"],
                   owner_id=p["current_owner_id"]) for p in picks if p["current_owner_id"] != p["original_roster_id"]]
    data = dict(week=week, season=season, league=league, teams=teams, players=roster, market_data=market,
        league_settings=settings, roster_positions=roster_positions, scoring_settings=scoring_settings,
        pick_ledger=picks, traded_picks=traded, transactions=[])
    prepare_market_normalization(data["market_data"])
    # The reconstructed pick ledger is partial. Do not publish a complete inventory.
    projection_service = ProjectionService(root / f"p{index}.sqlite3")
    payloads = {int(w): [r for r in rows if str(r.get("player_id")) in roster]
                for w, rows in projections.items() if int(w) >= week and rows}
    projection_service.publish_horizon(payloads, data=data, league_id=league_id, season=season, current_week=week)
    with patch("services.global_evidence.retained_global_evidence", return_value=None):
        prepare_for_data(projection_service, data)
    return data, projection_service


def serialize_offer(row):
    e = row.get("evaluation") or {}
    p = row.get("proposal") or {}
    d = e.get("dimensions") or {}
    return dict(
        identity=[p.get("active_roster_id"), p.get("partner_roster_id"),
                  sorted(p.get("assets_sent") or []), sorted(p.get("assets_received") or [])],
        strategy=(e.get("decision_depth") or {}).get("strategy"), status=row.get("search_result_type"),
        verdict=e.get("recommendation"), eligible=e.get("generated_trade_eligible"),
        partner=(d.get("counterparty_plausibility") or {}).get("assessment"), values=e.get("values"),
        effects={s: (x or {}).get("delta") for s, x in (e.get("lineup_impact") or {}).items()
                 if s in ("active", "partner")},
        why=(e.get("recommendation_trace") or {}).get("rule_reasons"),
        variants=[serialize_offer(x) for x in row.get("variants") or []])


def run():
    from copy import deepcopy
    memory = Path("/sys/fs/cgroup")
    assert (memory / "memory.max").read_text().strip() == "2147483648"
    assert (memory / "memory.swap.max").read_text().strip() == "0"
    # Private throw-away state per application checkout. Never reuse persisted preferences.
    with tempfile.TemporaryDirectory() as tmp:
        evidence_path(Path(tmp))
        from services.trade_intelligence import generate_trade_workflow, evaluate_trade_request
        from services.trade_search_policy import SearchFunnel

        match = configs()
        archived_names = ["Day Traders", "Granite Gridiron", "Arkham Asylum", "Dynasty Best Ball"]
        config = read(ARCHIVE / "inputs/configurations.json")
        cases = read(ARCHIVE / "method/targets.json")
        rosters = views()
        players = read(FROZEN / "players.json")
        weekly = read(FROZEN / "weeks.json")
        raw_market = read(FROZEN / "market.json")
        cap_events = (memory / "memory.events").read_text()
        published = {}
        paths = []
        errors = []
        cpu, start = process_time(), perf_counter()
        for index, name in enumerate(archived_names):
            prepared_cpu, prepared_start = process_time(), perf_counter()
            data, pub = prepared(index, Path(tmp), rosters[index], config[index], players, weekly, deepcopy(raw_market))
            published[name] = {"wall": perf_counter()-prepared_start, "cpu": process_time()-prepared_cpu,
                "input_players": len(data["players"]), "known_picks": len(data["pick_ledger"])}
            records = []
            original_assessed = SearchFunnel.assessed
            def observed(self, row, *args, **kwargs):
                result = original_assessed(self, row, *args, **kwargs)
                records.append(serialize_offer(row))
                return result

            call_count = 0
            async def no_http(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                raise AssertionError("prepared evaluation attempted a provider call")
            def no_sync(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                raise AssertionError("prepared evaluation attempted a provider call")
            def search(key, request):
                records.clear()
                t, c = perf_counter(), process_time()
                out = generate_trade_workflow(data, request)
                result = dict(search=key, league=name, request=request, elapsed=perf_counter()-t,
                    cpu=process_time()-c, peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                    assessment_records=list(records), funnel=out.get("search_evidence", {}),
                    returned=[serialize_offer(x) for x in out.get("results") or []],
                    markets=[[serialize_offer(x) for x in a.get("returns") or []] for a in out.get("markets") or []],
                    exploratory=[serialize_offer(x) for x in out.get("exploratory_results") or []],
                    count=out.get("count"), quiet=out.get("quiet_state"), provider_calls=call_count)
                path = OUT / f"{HEAD}-{key}.json"
                write(path, result)
                paths.append(path.name)
                print("SEARCH " + json.dumps(dict(search=key, count=result["count"], seconds=result["elapsed"],
                    evaluated=len(records), provider_calls=call_count)), flush=True)

            with patch("services.trade_intelligence._trade_projection_service", return_value=pub), \
                 patch.object(SearchFunnel, "assessed", observed), \
                 patch.object(httpx.AsyncClient, "send", no_http), patch.object(httpx.Client, "send", no_sync):
                for row in match:
                    key = row["search"]
                    if not key.startswith(f"{index}-"):
                        continue
                    try:
                        search(key, json.loads(row["active_config"]))
                    except (ValueError, RuntimeError, KeyError, TypeError) as exc:
                        errors.append(dict(search=key, error=type(exc).__name__, reason=str(exc)[:180]))
                        print("SEARCH ERROR " + json.dumps(errors[-1]), flush=True)
                key = f"{index}-main-8"
                args = next(json.loads(row["active_config"]) for row in match if row["search"] == key)
                search(f"{key}-repeat", args)
                for goal in ("WIN NOW", "RETOOL", "REBUILD"):
                    request = dict(args, strategy=goal)
                    search(f"{index}-goal-{goal.lower().replace(' ', '-')}", request)
                for case in cases:
                    if case["i"] != index:
                        continue
                    request = dict(active_roster_id=case["a"], partner_roster_id=case["b"],
                        strategy=case["strategy"], assets_sent=case["give"], assets_received=case["take"])
                    try:
                        result = evaluate_trade_request(data, request, projection_reader=pub)
                        write(OUT / f"{HEAD}-case-{case['key']}.json", serialize_offer(result))
                    except (ValueError, RuntimeError, KeyError, TypeError) as exc:
                        errors.append(dict(case=case["key"], error=type(exc).__name__, reason=str(exc)[:180]))
                        print("CASE ERROR " + json.dumps(errors[-1]), flush=True)
            assert not call_count, "prepared request called a provider"
        receipt = dict(head=HEAD, elapsed=perf_counter()-start, cpu=process_time()-cpu,
            peak=int((memory/"memory.peak").read_text()), memory_max=2147483648, swap_max=0,
            events_before=cap_events, events_after=(memory/"memory.events").read_text(), files=paths,
            errors=errors, preparation=published, input_sha={p.name:digest(p) for p in sorted(FROZEN.glob("*.json"))})
        write(OUT / f"{HEAD}-summary.json", receipt)
        print("REPLAY " + json.dumps(receipt), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["capture"]:
        asyncio.run(capture())
    elif sys.argv[1:] == ["run"] and HEAD:
        run()
    else:
        raise SystemExit("expected capture or run")
