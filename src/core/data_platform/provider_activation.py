"""Approved public-provider ingestion and explicit availability contracts."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Any
from src.platform.request_diagnostics import diagnosed, decode_json, span


FANTASYCALC_URL = "https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1"
DYNASTYPROCESS_VALUES_URL = "https://raw.githubusercontent.com/dynastyprocess/data/master/files/values.csv"
DYNASTYPROCESS_IDS_URL = "https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _source_id(value):
    cleaned = str(value).strip() if isinstance(value, (str, int)) and not isinstance(value, bool) else ""
    return cleaned if cleaned and cleaned != "NA" else None


def market_identity_map(rows) -> dict[str, str]:
    """Exact source IDs only; conflicting crosswalk identities remain unresolved."""
    candidates: dict[str, set[str]] = {}
    for row in rows:
        provider_id, sleeper_id = _source_id(row.get('fantasypros_id')), _source_id(row.get('sleeper_id'))
        if provider_id not in {None, '', 'NA'} and sleeper_id not in {None, '', 'NA'}:
            candidates.setdefault(str(provider_id), set()).add(str(sleeper_id))
    return {key: next(iter(values)) for key, values in candidates.items() if len(values) == 1}


def _status(
    *,
    enabled: bool,
    state: str,
    result: str,
    records: int = 0,
    refreshed_at: str | None = None,
    reason: str | None = None,
    refresh_hours: int = 24,
) -> dict[str, Any]:
    refreshed = refreshed_at or _now().isoformat()
    next_refresh = (_now() + timedelta(hours=refresh_hours)).isoformat() if enabled else None
    return {
        "enabled": enabled,
        "status": state,
        "last_refresh": refreshed,
        "next_refresh": next_refresh,
        "refresh_result": result,
        "records_retrieved": records,
        "reason": reason,
    }


def _evidence_capability(source):
    return {"enabled": True, "configured_capability": source, "status": "unknown",
            "last_refresh": None, "next_refresh": None, "records_retrieved": None,
            "refresh_result": "not_observed", "reason": "Coverage requires the selected league, player and period; configuration alone does not establish it."}


def provider_catalog(existing: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """Return complete provider state, including sources DTOS cannot activate."""
    catalog = dict(existing or {})
    catalog.setdefault("FantasyCalc", _status(enabled=True, state="waiting", result="Not refreshed yet"))
    catalog.setdefault("DynastyProcess", _status(enabled=True, state="waiting", result="Not refreshed yet"))
    catalog.update(
        {
            "Sleeper Players": _status(enabled=True, state="waiting", result="Refreshed with league synchronization"),
            "Sleeper Trending": _status(enabled=True, state="waiting", result="Refreshed with league synchronization"),
            "Sleeper Transactions": _status(enabled=True, state="waiting", result="Refreshed with league synchronization"),
            "Sleeper ADP": _status(enabled=False, state="unsupported", result="Disabled", reason="Sleeper's supported public API does not expose an ADP endpoint."),
            "Underdog ADP": _status(enabled=False, state="unsupported", result="Disabled", reason="No approved public Underdog ADP API is available to this deployment."),
            "KeepTradeCut": _status(enabled=False, state="unsupported", result="Disabled", reason="No approved public API or licensed integration is configured."),
            "Projections": _evidence_capability("Sleeper league-scoped projections"),
            "Production": _evidence_capability("Sleeper league matchup results"),
            "Usage": _evidence_capability("Auxiliary targets/carries/receptions; snaps and routes are not connected"),
        }
    )
    return catalog


def refresh_due(status: dict[str, Any] | None, *, hours: int = 24) -> bool:
    if not status or not status.get("last_refresh") or status.get("status") != "healthy":
        return True
    try:
        refreshed = datetime.fromisoformat(str(status["last_refresh"]).replace("Z", "+00:00"))
    except ValueError:
        return True
    return _now() - refreshed.astimezone(timezone.utc) >= timedelta(hours=hours)


@diagnosed('market_source_prepare')
async def refresh_public_market(client: Any, cached: dict[str, Any] | None = None) -> dict[str, Any]:
    """Refresh approved public market sources while retaining disclosed fallback data."""
    previous = dict(cached or {})
    providers = dict(previous.get("providers") or {})
    statuses = provider_catalog(previous.get("provider_status") or {})
    attribution = dict(previous.get("attribution") or {})
    pick_quotes = dict(previous.get("pick_quotes") or {})
    from src.core.data_platform.pick_quotes import pick_concept

    # Older healthy caches predate retained pick evidence. Materialize a missing
    # family during preparation; an existing empty family is a valid fetch result.
    if ("FantasyCalc" not in pick_quotes or refresh_due(statuses.get("FantasyCalc"))
            or _incomplete_cached_market(previous, "FantasyCalc")):
        try:
            response = await client.get(FANTASYCALC_URL)
            response.raise_for_status()
            rows = decode_json(response)
            stamp = _now().isoformat()
            normalized: dict[str, dict[str, Any]] = {}
            conflicting = set()
            retained_picks = []
            for row in rows if isinstance(rows, list) else ():
                player = row.get("player") or {}
                sleeper_id = _source_id(player.get("sleeperId"))
                value = row.get("value")
                if player.get('position') == 'PICK':
                    concept = pick_concept('FantasyCalc', str(player.get('name') or ''), sleeper_id)
                    if concept is not None and value is not None:
                        retained_picks.append({**concept, 'provider': 'FantasyCalc',
                            'market_format': 'fc:12:2qb:ppr', 'value_scale': 'fc_native',
                            'value': value, 'confidence': 85, 'availability': 'current',
                            'retrieved_at': stamp, 'source_updated_at': None,
                            'source_id': sleeper_id})
                    continue
                if sleeper_id is None or value is None:
                    continue
                quote = {
                    "value": value,
                    "confidence": 85,
                    "updated_at": stamp,
                    "retrieved_at": stamp,
                    "source_updated_at": None,
                    "timestamp_basis": "retrieved_at_source_timestamp_unavailable",
                    "format": "dynasty_2qb",
                    "format_details": {"num_teams": 12, "ppr": 1},
                    "independence_family": "fantasycalc_observed_trades",
                    "rank": row.get("overallRank"),
                    "position_rank": row.get("positionRank"),
                    "tier": row.get("maybeTier"),
                    "trend_30_day": row.get("trend30Day"),
                    "trade_frequency": row.get("maybeTradeFrequency"),
                    "roster_percent": row.get("maybeRosterPercent"),
                    "redraft_value": row.get("redraftValue"),
                    "fantasycalc_id": player.get("id"),
                    "detail": "FantasyCalc public dynasty market value",
                }
                if sleeper_id in normalized and normalized[sleeper_id] != quote:
                    conflicting.add(sleeper_id)
                normalized[sleeper_id] = quote
            for key in conflicting:
                normalized.pop(key, None)
            providers["FantasyCalc"] = normalized
            pick_quotes['FantasyCalc'] = retained_picks
            statuses["FantasyCalc"] = _status(enabled=True, state="healthy", result="success", records=len(normalized), refreshed_at=stamp)
            attribution["FantasyCalc"] = {"label": "FantasyCalc", "url": "https://fantasycalc.com/", "retrieval_mode": "public API"}
        except Exception as exc:  # provider isolation is intentional
            statuses["FantasyCalc"] = _status(enabled=True, state="failed", result="cached_fallback" if providers.get("FantasyCalc") else "failed", records=_cached_source_count(previous, "FantasyCalc", providers), reason=f"FantasyCalc temporarily unavailable: {type(exc).__name__}.")

    if ("DynastyProcess" not in pick_quotes or refresh_due(statuses.get("DynastyProcess"))
            or _incomplete_cached_market(previous, "DynastyProcess")):
        try:
            value_response = await client.get(DYNASTYPROCESS_VALUES_URL)
            ids_response = await client.get(DYNASTYPROCESS_IDS_URL)
            value_response.raise_for_status()
            ids_response.raise_for_status()
            with span('market_identity_parse'):
                identities = market_identity_map(csv.DictReader(io.StringIO(ids_response.text.lstrip("\ufeff"))))
            stamp = _now().isoformat()
            normalized = {}
            conflicting = set()
            retained_picks = []
            for row in csv.DictReader(io.StringIO(value_response.text.lstrip("\ufeff"))):
                if row.get('pos') == 'PICK':
                    concept = pick_concept('DynastyProcess', row.get('player') or '')
                    if concept is not None:
                        for variant in ('1qb', '2qb'):
                            raw_value = row.get(f'value_{variant}')
                            if raw_value not in {None, '', 'NA'}:
                                retained_picks.append({**concept, 'provider': 'DynastyProcess',
                                    'market_format': f'dp:{variant}', 'value_scale': 'dp_native',
                                    'value': raw_value, 'confidence': 75, 'availability': 'current',
                                    'retrieved_at': stamp,
                                    'source_updated_at': f"{row['scrape_date']}T00:00:00+00:00" if row.get('scrape_date') else None,
                                    'source_timestamp_precision': 'day', 'source_id': row.get('player')})
                    continue
                sleeper_id = identities.get(_source_id(row.get("fp_id")))
                value = row.get("value_2qb")
                if not sleeper_id or value in {None, "", "NA"}:
                    continue
                quote = {
                    "value": value,
                    "confidence": 75,
                    "updated_at": stamp,
                    "source_updated_at": row.get('scrape_date') or None,
                    "retrieved_at": stamp,
                    "source_timestamp_precision": "day",
                    "format": "dynasty_2qb",
                    "independence_family": "fantasypros_derived",
                    "rank": row.get("ecr_2qb"),
                    "position_rank": row.get("ecr_pos"),
                    "detail": "DynastyProcess public 2QB dynasty value",
                }
                if sleeper_id in normalized and normalized[sleeper_id] != quote:
                    conflicting.add(sleeper_id)
                normalized[sleeper_id] = quote
            for key in conflicting:
                normalized.pop(key, None)
            providers["DynastyProcess"] = normalized
            pick_quotes['DynastyProcess'] = retained_picks
            statuses["DynastyProcess"] = _status(enabled=True, state="healthy", result="success", records=len(normalized), refreshed_at=stamp)
            attribution["DynastyProcess"] = {"label": "DynastyProcess", "url": "https://github.com/dynastyprocess/data", "retrieval_mode": "public dataset"}
        except Exception as exc:  # provider isolation is intentional
            statuses["DynastyProcess"] = _status(enabled=True, state="failed", result="cached_fallback" if providers.get("DynastyProcess") else "failed", records=_cached_source_count(previous, "DynastyProcess", providers), reason=f"DynastyProcess temporarily unavailable: {type(exc).__name__}.")

    return {"providers": providers, "pick_quotes": pick_quotes, "provider_status": statuses, "attribution": attribution, "context_mode": "online" if providers else "offline", "allow_cached_fallback": bool(providers)}


def _incomplete_cached_market(market_data: dict[str, Any], provider: str) -> bool:
    """Recover a known incomplete curve during existing sync, never on reads.

    The normalizer works on a detached copy; preflight cannot mutate the
    last-valid publication. A healthy retained reference needs no source call.
    """
    from src.core.valuation.normalization import prepare_market_normalization
    candidate = {
        'providers': {provider: (market_data.get('providers') or {}).get(provider, {})},
        'pick_quotes': {provider: (market_data.get('pick_quotes') or {}).get(provider, ())},
        'provider_status': {provider: (market_data.get('provider_status') or {}).get(provider, {})},
    }
    try:
        prepare_market_normalization(candidate)
    except (ValueError, TypeError, AttributeError):
        return True
    return False


def _cached_source_count(previous: dict[str, Any], provider: str, providers: dict[str, Any]) -> int:
    """A failed fetch must not relabel a filtered cache as a complete source."""
    retained = len(providers.get(provider) or {})
    count = ((previous.get('provider_status') or {}).get(provider) or {}).get('records_retrieved')
    return count if retained and type(count) is int and count >= retained else retained


def player_context(player_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Build transparent Sleeper-derived player context without invented metrics."""
    player = (data.get("players") or {}).get(player_id) or {}
    trending = data.get("trending_players") or {}
    def trending_count(kind):
        counts = {row.get('count') for row in trending.get(kind) or []
                  if str(row.get('player_id')) == player_id and type(row.get('count')) is int and row['count'] >= 0}
        return next(iter(counts)) if len(counts) == 1 else None

    adds = trending_count('adds')
    drops = trending_count('drops')
    owners = [team for team in data.get("teams") or [] if any(str(row.get("id")) == player_id for row in team.get("players") or [])]
    from src.core.history_context.transaction_periods import admitted_metadata

    league = data.get('league') or {}
    coverage = admitted_metadata(data, league.get('league_id'), league.get('season'))
    week = coverage.get('through_week')
    period = coverage.get('periods', {}).get(str(week), {})
    rows = data.get('transactions')
    matches = {}
    conflicts = set()
    partial = False
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, dict) or str(row.get('league_id') or league.get('league_id')) != str(league.get('league_id')):
                partial = True
                continue
            moves = (row.get('adds'), row.get('drops'))
            if any(value is not None and not isinstance(value, dict) for value in moves):
                partial = True
                continue
            matched = any(any(str(key) == player_id for key in value or {}) for value in moves)
            identity = str(row.get('transaction_id') or '')
            if identity:
                if identity in matches and matches[identity] != matched:
                    conflicts.add(identity)
                matches.setdefault(identity, matched)
            elif matched:
                partial = True
    count = sum(matched for identity, matched in matches.items() if identity not in conflicts)
    feed = {'count': count if isinstance(rows, list) else None,
            'week': week if period.get('retrieved_at') else None,
            'partial': partial or bool(conflicts) or (bool(period) and period.get('state') not in {'observed', 'observed_empty'}),
            'retained': period.get('retained_last_valid') is True}
    role = player.get("depth_chart_position") or player.get("depth_chart_order")
    from .evidence_health import projection_evidence
    evidence = projection_evidence(player_id, data)
    projected = evidence['value']
    return {
        "metadata": {
            "team": player.get("team"),
            "position": player.get("position"),
            "age": player.get("age"),
            "status": player.get("status"),
            "bye_week": player.get("bye_week"),
            "depth_chart_role": role,
            "depth_chart_order": player.get("depth_chart_order"),
        },
        "league": {"trending_adds": adds, "trending_drops": drops, "owned_by": owners[0].get("team_name") if owners else None, "transaction_count": feed['count'], "transaction_feed": feed, "source": "Sleeper"},
        "projection_evidence": evidence,
        "availability": {
            "adp": "Sleeper and Underdog do not expose an approved public ADP feed to this deployment.",
            "production": "Consult canonical_evidence for season-scoped production; this legacy context does not attach a production window.",
            "projection": f"Available · Sleeper week {evidence.get('week')} · {projected} points" if projected is not None else "Canonical Sleeper projection evidence is unavailable for this player in the active league snapshot; missing evidence is not zero.",
            "usage": "No supported snap-share or route-usage provider is configured.",
            "depth_chart_role": None if role is not None else "Sleeper player metadata does not currently provide a depth-chart role for this player.",
            "bye_week": None if player.get("bye_week") is not None else "Consult canonical_evidence.schedule for source-backed schedule/bye evidence; Sleeper metadata alone does not supply this field.",
        },
    }
