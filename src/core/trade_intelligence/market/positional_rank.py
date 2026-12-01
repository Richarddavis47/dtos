"""Generation-local neutral-market positional ranks for Trade Intelligence."""
from __future__ import annotations

from dataclasses import replace

from src.core.trade_intelligence.models import TradeAsset

TRADE_POSITIONS = ("QB", "RB", "WR", "TE")


def _ordered_prices(rows):
    return sorted((row for row in rows if row[2] is not None),
                  key=lambda row: (-row[2], row[1].casefold(), row[0]))


def apply_positional_ranks(
    pools: dict[int, tuple[TradeAsset, ...]],
) -> dict[int, tuple[TradeAsset, ...]]:
    """Apply one deterministic league-wide rank contract without persistence."""
    players = [asset for pool in pools.values() for asset in pool if asset.kind == "player"]
    ranked: dict[str, str] = {}
    for position in TRADE_POSITIONS:
        rows = _ordered_prices((asset.asset_id, asset.label, asset.trade_value)
                               for asset in players if asset.position == position)
        ranked.update({player_id: f"{position}{index}" for index, (player_id, _, _) in enumerate(rows, 1)})
    return {
        roster_id: tuple(replace(asset, positional_rank=ranked.get(asset.asset_id)) for asset in pool)
        for roster_id, pool in pools.items()
    }


def rostered_market_position(data: dict, player_id: str, fact) -> dict:
    """Read the Trade picker’s Neutral cohort without constructing or evaluating offers."""
    from src.core.asset_intelligence.players.player_profile import build_player_profile
    from src.core.trade_intelligence.market.trade_market import eligible_market_players
    from src.core.valuation.calibration import cached_market_results

    profiles = [build_player_profile(row) for team in data.get('teams') or ()
                for row in eligible_market_players(data, team)]
    target = [row for row in profiles if row.player_id == player_id]
    if not target:
        return {'reason': 'This player is outside this league’s rostered Trade ranking.'}
    if len(target) != 1:
        return {'reason': 'This player’s rostered Trade identity appears more than once.'}
    if fact.value is None:
        return {'reason': fact.unavailability_reason or 'No compatible Neutral Market price for this player.'}
    position = target[0].position
    peers = [row for row in profiles if row.position == position]
    prices = cached_market_results(data.get('market_data') or {}, (row.player_id for row in peers))
    if len(prices) != len(peers) or prices[player_id].market_consensus != fact.value:
        return {'reason': 'The rostered Trade prices could not be matched to one compatible Market snapshot.'}
    ordered = _ordered_prices((row.player_id, row.name, prices[row.player_id].market_consensus) for row in peers)
    rank = next(index for index, (key, _, _) in enumerate(ordered, 1) if key == player_id)
    return {'rank': f'{position}{rank}', 'priced': len(ordered), 'eligible': len(peers)}
