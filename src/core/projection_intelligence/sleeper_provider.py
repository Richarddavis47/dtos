"""Optional, undocumented Sleeper projection evidence provider."""
from __future__ import annotations

import hashlib
import json
from math import isfinite
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from src.core.projection_intelligence.scoring import STAT_KEYS, fantasy_points

PROVIDER_ID = "sleeper_projections"
SOURCE_CLASSIFICATION = "Sleeper Canonical Weekly Projection Evidence"
PARSER_VERSION = "3.4"
TRANSPORT_VERSION = "1.0"
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
ALLOWED_PROJECTION_HOSTS = frozenset({"api.sleeper.app", "api.sleeper.com"})
MAX_REDIRECTS = 3
ALLOWED_STATS = frozenset({
    "pass_yd", "pass_td", "pass_int", "pass_2pt", "rush_yd", "rush_td",
    "rush_2pt", "rec", "rec_yd", "rec_td", "rec_2pt", "fum_lost",
    "fgm", "fgmiss", "xpm", "xpmiss", "pts_std", "pts_half_ppr", "pts_ppr",
}) | frozenset(STAT_KEYS)


def source_update_time(value: Any) -> str | None:
    """Sleeper projection timestamps are Unix milliseconds or explicit ISO times."""
    if value is None or isinstance(value, bool):
        return None
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat()
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone(timezone.utc).isoformat() if parsed.tzinfo else None
    except (ValueError, TypeError, OverflowError, OSError):
        return None


class SleeperProjectionSchemaError(ValueError):
    """A sanitized contract error from the undocumented source."""


class SleeperProjectionTransportError(RuntimeError):
    """A sanitized bounded-transport contract failure."""


def _digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode()).hexdigest()


def parse_projection_feed(
    payload: Any, *, season: int, week: int, scoring: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], str, dict[str, int]]:
    """Validate and normalize one bulk weekly response without retaining raw payloads."""
    if not isinstance(payload, list):
        raise SleeperProjectionSchemaError("Sleeper projection response must be a list.")
    rows: dict[str, dict[str, Any]] = {}
    conflicts: set[str] = set()
    malformed = duplicates = 0
    for item in payload:
        if not isinstance(item, dict):
            malformed += 1
            continue
        player_id = str(item.get("player_id") or "")
        stats = item.get("stats")
        if not player_id or not isinstance(stats, dict):
            malformed += 1
            continue
        try:
            item_season = int(item.get("season"))
            item_week = int(item.get("week"))
        except (TypeError, ValueError, OverflowError):
            malformed += 1
            continue
        if (item_season != season or item_week != week
                or str(item.get("week")) != str(week) or str(item.get("season")) != str(season)
                or item.get("sport", "nfl") != "nfl" or item.get("season_type", "regular") != "regular"
                or not isinstance(item.get("player") or {}, dict)):
            malformed += 1
            continue
        normalized_stats: dict[str, float] = {}
        invalid = False
        for key in stats:
            if key not in ALLOWED_STATS:
                continue
            try:
                normalized_stats[key] = float(stats[key])
                if isinstance(stats[key], bool) or not isfinite(normalized_stats[key]):
                    invalid = True
                    break
            except (TypeError, ValueError, OverflowError):
                invalid = True
                break
        if invalid:
            malformed += 1
            continue
        position = str((item.get("player") or {}).get("position") or item.get("position") or "")
        displayed = stats.get("pts_ppr")
        row = {
            "player_id": player_id,
            "season": season,
            "week": week,
            "position": position,
            "fantasy_positions": (item.get("player") or {}).get("fantasy_positions"),
            "team": item.get("team"),
            "opponent": item.get("opponent"),
            "projected_stats": normalized_stats,
            "source_stat_order": list(normalized_stats),
            "displayed_projection": float(displayed) if displayed is not None else None,
            "league_projection": (fantasy_points(normalized_stats, scoring, position)
                if any(key in STAT_KEYS for key in normalized_stats) else None),
            "source_company": item.get("company"),
            "source_updated_at": source_update_time(item.get("updated_at") or item.get("last_modified")),
        }
        if player_id in conflicts or player_id in rows:
            duplicates += 1
            if rows.get(player_id) != row:
                conflicts.add(player_id)
                rows.pop(player_id, None)
            continue
        rows[player_id] = row
    if payload and not rows:
        raise SleeperProjectionSchemaError("Sleeper projection response contained no valid records.")
    fingerprint = _digest({"parser": PARSER_VERSION, "season": season, "week": week, "players": {
        player_id: {
            key: value for key, value in row.items()
            if key in {
                "player_id", "season", "week", "position", "fantasy_positions", "team",
                "opponent", "projected_stats", "source_stat_order", "source_updated_at", "source_company",
            }
        }
        for player_id, row in rows.items()
    }})
    return rows, fingerprint, {
        "received": len(payload), "accepted": len(rows),
        "malformed": malformed, "duplicates": duplicates,
    }


@dataclass
class SleeperProjectionClient:
    """One-call bulk client; orchestration must invoke it only in background work."""

    base_url: str = "https://api.sleeper.app"
    enabled: bool = True
    last_transport: dict[str, Any] | None = None

    async def fetch(
        self, client: httpx.AsyncClient, *, season: int, week: int,
    ) -> tuple[Any, int, dict[str, Any]]:
        if not self.enabled:
            raise RuntimeError("Sleeper projection provider is disabled by its kill switch.")
        url = f"{self.base_url}/projections/nfl/{season}/{week}"
        params = [
            ("season_type", "regular"), ("position[]", "QB"),
            ("position[]", "RB"), ("position[]", "WR"),
            ("position[]", "TE"), ("position[]", "FLEX"),
            ("position[]", "K"), ("position[]", "DEF"),
        ]
        current = httpx.URL(url).copy_merge_params(params)
        visited: set[str] = set()
        redirects = 0
        encountered = False
        try:
            while True:
                marker = str(current)
                if marker in visited:
                    raise SleeperProjectionTransportError("Sleeper projection redirect loop detected.")
                visited.add(marker)
                response = await client.get(current)
                if response.status_code not in REDIRECT_STATUSES:
                    response.raise_for_status()
                    details = {
                        "redirect_encountered": encountered,
                        "redirect_count": redirects,
                        "final_status": response.status_code,
                        "final_host_classification": "allowed_sleeper_host",
                        "transport_version": TRANSPORT_VERSION,
                    }
                    self.last_transport = details
                    from src.platform.request_diagnostics import decode_json
                    return decode_json(response), len(response.content), details
                encountered = True
                location = response.headers.get("location")
                if not location:
                    raise SleeperProjectionTransportError(
                        "Sleeper projection redirect omitted its Location header."
                    )
                redirects += 1
                if redirects > MAX_REDIRECTS:
                    raise SleeperProjectionTransportError(
                        "Sleeper projection redirect limit exceeded."
                    )
                target = response.url.join(location)
                if target.scheme != "https":
                    raise SleeperProjectionTransportError(
                        "Sleeper projection redirect attempted an insecure transport."
                    )
                if target.host not in ALLOWED_PROJECTION_HOSTS:
                    raise SleeperProjectionTransportError(
                        "Sleeper projection redirect targeted an unexpected host."
                    )
                current = target
        except Exception:
            self.last_transport = {
                "redirect_encountered": encountered,
                "redirect_count": redirects,
                "final_status": None,
                "final_host_classification": "rejected_or_unavailable",
                "transport_version": TRANSPORT_VERSION,
            }
            raise


def freshness_state(timestamp: str | None, *, now: datetime | None = None) -> str:
    if not timestamp:
        return "Unavailable"
    try:
        observed = datetime.fromisoformat(timestamp)
        if observed.tzinfo is None:
            return "Unavailable"
        age = (now or datetime.now(timezone.utc)) - observed
    except (TypeError, ValueError, OverflowError):
        return "Unavailable"
    if age < timedelta(0):
        return "Unavailable"
    if age < timedelta(hours=1):
        return "Fresh"
    if age < timedelta(hours=6):
        return "Aging"
    return "Stale"
