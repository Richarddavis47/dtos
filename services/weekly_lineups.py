"""Small, week-bound Sleeper receipts. Only the ordinary sync writes these."""

import hashlib
import json

from services.matchup_projections import _scoring, starter_ids, starting_slots
from src.core.intelligence.lineup_review import (
    player_game,
    timestamp,
    manual_substitutions_supported,
)
from src.core.intelligence import lineup_eligible_positions
from services.player_week_evidence import known_byes, participation, player_projection

METHOD = "sleeper-week-roster-v1"


def binding(data, week):
    league = data["league"]
    slots = starting_slots(league, data)
    scoring = _scoring(data)
    archive = data.get("season_matchups") or {}
    settings = league.get("settings") or {}
    if (
        not scoring
        or not 1 <= len(slots) <= 32
        or league.get("roster_positions")
        and starting_slots(league) != slots
        or archive.get("league_id") != str(league.get("league_id"))
        or archive.get("season") != str(league.get("season"))
        or archive.get("scoring_fingerprint") != scoring
    ):
        return None
    return dict(
        method=METHOD,
        league=str(league["league_id"]),
        year=str(league["season"]),
        week=week,
        slots=slots,
        scoring=scoring,
        rules=[
            settings.get(k)
            for k in (
                "best_ball",
                "sub_start_time_eligibility",
                "sub_lock_if_starter_active",
                "reserve_slots",
                "taxi_slots",
                "reserve_allow_out",
                "taxi_allow_vets",
            )
        ],
    )


def digest(context, rid, record):
    return hashlib.sha256(
        json.dumps(
            [context, rid, record], sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def capture_week(data, now):
    """Capture positions even if forecasts, a matchup partner or a kickoff are missing.

    Never merge pre-lock observations from different rosters into a synthetic bench.
    """
    league = data["league"]
    week = data.get("week")
    through = (league.get("settings") or {}).get("last_scored_leg")
    if (
        type(week) is not int
        or not 1 <= week <= 18
        or type(through) is not int
        or through >= week
        or league.get("status") not in ("in_season", "post_season")
    ):
        return
    context = binding(data, week)
    archive = data.get("season_matchups") or {}
    current = (archive.get("weeks") or {}).get(str(week)) or {}
    rows = current.get("rows") or []
    clock = timestamp(now)
    observed = timestamp(current.get("observed_at"))
    if (
        not context
        or not observed
        or not clock
        or observed > clock
        or current.get("availability") != "available"
        or not 1 <= len(rows) <= 32
    ):
        return
    previous = (archive.get("lineup_evidence") or {}).get(str(week)) or {}
    if previous and previous.get("context") != context:
        return
    records = dict(previous.get("records") or {})
    profile = data.get("team_strength") or {}
    from services.global_evidence import current_game_schedule
    from services.matchup_season import _prepared_schedule

    calendar, verified = _prepared_schedule(data, week)
    if not verified:
        return
    schedule = current_game_schedule(data, calendar)
    byes = (
        set(known_byes(profile, week))
        if (
            profile.get("league_id") == context["league"]
            and str(profile.get("season")) == context["year"]
            and profile.get("calendar_reference") == calendar["reference"]
        )
        else set()
    )
    catalog = data.get("players") or {}
    from src.core.projection_intelligence.service import snapshot_compatibility

    snapshot = data.get("projection_intelligence") or {}
    forecast_at = timestamp(snapshot.get("generated_at"))
    if not (
        forecast_at
        and forecast_at <= clock
        and snapshot.get("week") == week
        and str(snapshot.get("season")) == context["year"]
        and snapshot.get("league_id") == context["league"]
        and snapshot.get("canonical_provider") == "Sleeper"
        and snapshot.get("projection_snapshot_id")
        and snapshot.get("sleeper_evidence_snapshot_id")
        and snapshot.get("scoring_settings") == league.get("scoring_settings")
        and snapshot_compatibility(snapshot)[0] == "compatible"
    ):
        snapshot = {}

    for row in rows:
        rid = str(row["roster_id"])
        matches = [t for t in data["teams"] if str(t.get("roster_id")) == rid]
        if len(matches) != 1 or len(records) >= 32 and rid not in records:
            continue
        roster = matches[0].get("players") or []
        starters = starter_ids(row)
        members = list(map(str, row.get("players") or []))
        if (
            not 1 <= len(roster) <= 64
            or len(starters) != len(context["slots"])
            or not 1 <= len(members) <= 64
            or len(set(members)) != len(members)
        ):
            continue
        people = {}
        for player in roster:
            pid = str(player.get("id") or "")
            source = catalog.get(pid) or {}
            if (
                not pid
                or pid in people
                or str(source.get("player_id", pid)) != pid
                or str(source.get("id", pid)) != pid
            ):
                break
            role = player.get("roster_slot")
            pos = (
                source.get("position")
                if source.get("position") == player.get("position")
                else None
            )
            game, _ = player_game(data, schedule, week, pid, source, player)
            if game.get("status") not in (None, "scheduled", "pregame"):
                game = {}
            kickoff = timestamp(game.get("kickoff"))
            projected, evidence, _ = (
                player_projection(snapshot, pid)
                if snapshot and kickoff and clock < kickoff
                else (None, {}, None)
            )
            status, reason, _ = participation(
                evidence, week, on_bye=pid in byes, current=True
            )
            people[pid] = [
                role,
                pos,
                list(lineup_eligible_positions(source)) if pos else [],
                game.get("kickoff"),
                game.get("reference"),
                reason if status in ("absent", "bye") else None,
                projected,
            ]
        if len(people) != len(roster):
            continue
        active = {
            pid for pid, item in people.items() if item[0] in ("Starter", "Bench")
        }
        if set(members) not in (active, set(people)) or set(starters) - {"0"} != {
            pid for pid, item in people.items() if item[0] == "Starter"
        }:
            continue
        record = dict(
            observed=clock.isoformat(),
            source=observed.isoformat(),
            starters=starters,
            members=sorted(members),
            people=people,
            owner=matches[0].get("owner_id"),
            matchup=row.get("matchup_id"),
            projection=snapshot.get("projection_snapshot_id")
            if any(p[6] is not None for p in people.values())
            else None,
            forecast_at=snapshot.get("generated_at")
            if any(p[6] is not None for p in people.values())
            else None,
        )
        history = list(records.get(rid) or [])
        if any(
            not isinstance(item, list)
            or len(item) != 2
            or item[0] != digest(context, rid, item[1])
            or not timestamp(item[1].get("observed"))
            for item in history
        ):
            continue
        if history and timestamp(history[-1][1]["observed"]) >= clock:
            continue
        if history and all(
            history[-1][1].get(k) == record[k]
            for k in record
            if k not in ("observed", "source")
        ):
            continue
        history.append([digest(context, rid, record), record])
        # Keep the first, most recent fully open and latest observations. Never
        # overwrite a trustworthy open set with a post-kickoff partial update.
        open_sets = [entry for entry in history if _pool(entry[1], league)]
        keep = [history[0], *open_sets[-1:], history[-1]]
        records[rid] = [item for item in history if item in keep][-3:]
    if records:
        archive.setdefault("lineup_evidence", {})[str(week)] = dict(
            context=context, records=records
        )


def _pool(record, league):
    if not manual_substitutions_supported(league):
        return None
    players, excluded = {}, {}
    clock = timestamp(record["observed"])
    source = timestamp(record.get("source"))
    forecast = timestamp(record.get("forecast_at"))
    stamped = bool(clock and source and source <= clock and forecast
                   and forecast <= clock and record.get("projection"))
    for pid in record["members"]:
        role, position, eligible, kickoff, ref, absence, prediction = record["people"][
            pid
        ]
        if role in ("IR", "Taxi"):
            excluded[pid] = role
        elif absence and role == "Bench":
            excluded[pid] = absence
        elif (
            role not in ("Starter", "Bench")
            or not eligible
            or not ref
            or not timestamp(kickoff)
            or not clock
            or clock >= timestamp(kickoff)
        ):
            return None
        else:
            # Keep the submitted player for hindsight, without treating
            # confirmed absence or a missing forecast clock as playing evidence.
            players[pid] = [eligible, prediction if stamped and not absence else None, position]
    return dict(players=players, excluded=excluded)


def read_week(data, row, week):
    archive = (data["season_matchups"].get("lineup_evidence") or {}).get(
        str(week)
    ) or {}
    if (
        not archive
        or not archive.get("context")
        or archive["context"] != binding(data, week)
    ):
        return None, None
    rid = str(row["roster_id"])
    members = sorted(map(str, row.get("players") or []))
    latest = None
    for check, record in reversed((archive.get("records") or {}).get(rid, [])[:3]):
        if check != digest(archive["context"], rid, record):
            return None, None
        if record["matchup"] != row.get("matchup_id") or record[
            "starters"
        ] != starter_ids(row):
            continue
        if latest is None:
            latest = record
        if record["members"] != members or latest["members"] != members:
            continue
        # Never splice players across snapshots. A later loss of schedule
        # coverage need not erase an intact earlier observation of the same team.
        if any(
            pid not in latest["people"]
            or latest["people"][pid][:3] != entry[:3]
            or (latest["people"][pid][3] and latest["people"][pid][3] != entry[3])
            or (latest["people"][pid][5] and latest["people"][pid][5] != entry[5])
            for pid, entry in record["people"].items()
        ):
            continue
        pool = _pool(record, data["league"])
        if pool:
            return record, pool
    return latest, None
