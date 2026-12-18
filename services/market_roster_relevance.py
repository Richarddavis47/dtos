"""Bounded presentation join of admitted Market movement and prepared roster need.

No ranking model, acquisition, lineup calculation, cache or runtime owner. Tokens
identify evidence; existing manager membership and target ownership authorize it.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
from urllib.parse import urlencode

from services.team_trade_need import prepared_need
from src.core.intelligence.roster_diagnostics import prepared_diagnostics
from src.core.market_trends.current import current_comparison
from src.core.market_trends.models import has_comparable_movement
from src.core.player_ownership import PlayerOwnershipIndex
from src.platform.account_context import current_account
from src.platform.league_context import current_league_context

SAMPLE_LIMIT = 10
CARD_LIMIT = 3


def need_context(data, roster_id, *, snapshot=None, reader=None):
    account = current_account()
    membership = account.membership if account else None
    league = str((data.get("league") or {}).get("league_id") or "")
    if (
        not membership
        or membership.league_id != league
        or membership.roster_id != roster_id
    ):
        return (
            None,
            "Personal relevance needs your authorized active franchise. Neutral Market information remains available.",
        )
    # Market can remain usable without a prepared analytical publication.
    # Do not ask diagnostics to resolve an absent runtime projection owner.
    from src.core.projection_intelligence import projection_service

    runtime = current_league_context()
    runtime_reader = (
        getattr(runtime, "projection", None) if runtime else projection_service
    )
    if runtime_reader is None:
        return (
            None,
            "Compatible prepared roster projections are unavailable for this league. Neutral Market information remains available.",
        )
    reader = reader or runtime_reader
    snapshot = reader.snapshot() if snapshot is None else snapshot
    if snapshot is None:
        return (
            None,
            "Compatible prepared roster projections are unavailable for this league. Neutral Market information remains available.",
        )
    diagnostic = prepared_diagnostics(data, snapshot, projection_reader=reader)
    need = prepared_need(data, roster_id, diagnostic)
    if need:
        return need, need["reason"]
    if not diagnostic:
        return (
            None,
            "A matching prepared roster comparison is unavailable for this league, week, scoring and availability. Neutral movement is still usable.",
        )
    row = (diagnostic.get("teams") or {}).get(str(roster_id)) or {}
    evidence = row.get("evidence") or {}
    reasons = list(dict.fromkeys(evidence.get("limitations") or []))[:2]
    if evidence.get("conclusion_state") != "current":
        return (
            None,
            "Roster evidence is provisional or incomplete; no current personalized relevance is established. "
            + " ".join(str(r)[:240] for r in reasons),
        )
    return (
        None,
        "No current supported starter or depth need maps to this view. This does not mean no useful trades exist.",
    )


def handoff_token(data, need, asset_id):
    asset = ((data.get("valuation_intelligence") or {}).get("assets") or {}).get(
        asset_id
    ) or {}
    value = ((asset.get("valuation_layers") or {}).get("market_value") or {}).get(
        "value"
    )
    evidence = current_comparison(data, asset_id, value)
    if not need or not evidence:
        return None
    return sha256(
        json.dumps(
            [need["fingerprint"], asset_id, evidence],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()


def admitted_handoff(data, roster_id, player_id, token):
    need, _ = need_context(data, roster_id)
    identity = "player:" + str(player_id)
    player = (data.get("players") or {}).get(str(player_id)) or {}
    if not need or player.get("position") != need["position"]:
        return None
    ownership = PlayerOwnershipIndex(data).resolve(str(player_id), roster_id)
    if (
        "TRADE_FOR" not in ownership.get("actions", ())
        or handoff_token(data, need, identity) != token
    ):
        return None
    return {
        **need,
        "asset_id": identity,
        "name": str(player.get("full_name") or player.get("name") or identity)[:100],
    }


def _age(stamp):
    try:
        observed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        observed = (
            observed if observed.tzinfo else observed.replace(tzinfo=timezone.utc)
        )
        days = (datetime.now(timezone.utc) - observed).total_seconds() / 86400
        return (
            f"about {int(days)} days since the comparison endpoint"
            if days >= 0
            else "Observation age unknown"
        )
    except (ValueError, TypeError, OverflowError):
        return "Observation age unknown"


def movement_inputs(rows, selected=""):
    """Neutral, bounded DTO alongside the existing cached page; no runtime owner."""
    fields = (
        "asset_id",
        "magnitude",
        "comparison_reasons",
        "comparison_units",
        "comparison_start_at",
        "comparison_end_at",
        "comparison_start_value",
        "comparison_end_value",
        "checkpoint_count",
        "comparison_scope",
        "comparison_providers",
        "current_qualification",
    )
    result = []
    for row in _sample(rows, selected):
        trend = row.get("market_trend") or {}
        provenance = trend.get("provenance") or {}
        result.append(
            dict(
                asset_id=row.get("asset_id"),
                display_name=row.get("display_name"),
                position=row.get("position"),
                values={"market_value": (row.get("values") or {}).get("market_value")},
                market_trend={
                    **{key: trend.get(key) for key in fields},
                    "provenance": {
                        "current_endpoint_comparable": provenance.get(
                            "current_endpoint_comparable"
                        ),
                        "current_evidence": {
                            "providers": (
                                (provenance.get("current_evidence") or {}).get(
                                    "providers"
                                )
                                or []
                            )[:5]
                        },
                    },
                },
            )
        )
    return result


def _sample(rows, selected):
    sample = rows[:SAMPLE_LIMIT]
    if selected:
        sample += [row for row in rows[SAMPLE_LIMIT:] if row.get("asset_id") == selected][:1]
    return sample


def movement_view(
    data, rows, roster_id, ownership, *, market_data=None, snapshot=None, reader=None,
    selected="",
):
    need, reason = need_context(data, roster_id, snapshot=snapshot, reader=reader)
    sample = rows[:SAMPLE_LIMIT]
    candidates = []
    selected_card = None
    for index, row in enumerate(_sample(rows, selected)):
        trend = row.get("market_trend") or {}
        identity = str(row.get("asset_id") or "")
        if not has_comparable_movement(trend, identity):
            continue
        resolved = (
            ownership.resolve(identity[7:], roster_id)
            if identity.startswith("player:")
            else {}
        )
        related = bool(
            need
            and (trend.get("provenance") or {}).get("current_endpoint_comparable")
            is True
            and row.get("position") == need["position"]
            and "TRADE_FOR" in resolved.get("actions", ())
        )
        token = handoff_token(market_data or data, need, identity) if related else None
        providers = trend.get("comparison_providers") or ()
        source = (
            "Canonical Market · " + ", ".join(str(p)[:80] for p in providers[:5])
            if providers else "Retained canonical Market observations"
        )
        href = (
            "/trades/trade-for?"
            + urlencode(
                dict(
                    front_office=roster_id,
                    asset_id=identity[7:],
                    owner_roster_id=resolved["owner"]["roster_id"],
                    team_need=token,
                )
            )
            if token
            else None
        )
        card = dict(
            asset_id=identity,
            name=str(row.get("display_name") or identity)[:100],
            trend=trend,
            related=related,
            href=href,
            source=source,
            age=_age(trend["comparison_end_at"]),
            value=(row.get("values") or {}).get("market_value"),
        )
        if index < SAMPLE_LIMIT:
            candidates.append(card)
        if identity == selected:
            selected_card = card
    related = [row for row in candidates if row["related"]]
    return dict(
        need=need,
        reason=reason,
        sampled=len(sample),
        cards=(related or candidates)[:CARD_LIMIT],
        has_related=bool(related),
        selected_card=selected_card,
    )


def owned_market_rows(data, market, ownership, roster_id, league_id):
    """Read bounded exact-player summaries for the active member's roster."""
    account = current_account()
    membership = account.membership if account else None
    if (not membership or membership.league_id != league_id or membership.roster_id != roster_id
            or str((data.get('league') or {}).get('league_id') or '') != league_id
            or str(market.league_id) != league_id or not ownership.complete):
        return None

    rows = []
    owned = sorted(pid for pid, owners in ownership.owners.items()
                   if any(row['roster_id'] == roster_id for row in owners))
    if len(owned) > 250:
        return None  # Keep the existing Market trend read bound.
    unresolved = 0
    for pid in owned:
        if ownership.resolve(pid, roster_id)['state'] != 'OWNED_BY_ME':
            unresolved += 1
            continue
        asset_id = 'player:' + pid
        asset = market.by_id.get(asset_id)
        if asset:
            rows.append(dict(asset))
        else:
            player = ownership.players[pid]
            rows.append(dict(asset_id=asset_id, display_name=player.get('full_name') or player.get('name') or pid,
                             position=player.get('position'), values={}))
    rows.sort(key=lambda row: (str(row.get('display_name') or '').casefold(), row['asset_id']))
    return rows, unresolved
