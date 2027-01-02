"""Read-only Player views. Never start a Market refresh or persist a ranking."""

import re
import unicodedata
from heapq import nsmallest
from services.personal_rankings import build_universe, personal_values, PersonalRankingError
from services.player_statistics import game_samples, scoring_ranks, season_ranks
from src.core.accounts.personal_store import load_personal
from src.core.intelligence_memory import intelligence_checkpoint_store
from src.core.market_trends import MarketTrendService
from src.core.market_trends.current import current_comparison
from src.platform.account_context import current_account


def _key(name):
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub("[^a-z0-9]", "", ascii_name.casefold())


def player_matches(data, omit, query):
    """Bound results, keep duplicate names separate and exact IDs in every link."""
    term = _key(query)
    catalog = data.get("players") or {}
    if not term:
        return []

    def matches():
        for pid, player in catalog.items():
            if pid == omit:
                continue
            name = player.get("full_name") or " ".join(
                player.get(k) or "" for k in ("first_name", "last_name")).strip()
            label = _key(name)
            if label and (term in label or query == pid):
                yield (label != term, not label.startswith(term), not player.get("team"),
                       name, str(pid), player.get("position") or "", player.get("team") or "FA")
    return [item[3:] for item in nsmallest(16, matches())]


def _custom(data, store, market):
    viewer = current_account()
    member = viewer and viewer.membership
    if (not store or not market or not member or not member.roster_id
            or str(data["league"].get("league_id")) != member.league_id):
        return {}
    saved = load_personal(store(), viewer.account_id, member.league_id, member.roster_id)
    if not saved or not saved.get("order"):
        return {}
    try:
        universe = build_universe(data, market, requested_ids=saved["order"])
        return personal_values(saved, universe)["values"]
    except PersonalRankingError:
        return {}


def player_views(data, reports, projections, store, market_reader):
    samples = game_samples(data)
    ranks = season_ranks(data, samples)
    market = market_reader() if market_reader else None
    if market and str((market.data.get("league") or {}).get("league_id")) != str(data["league"]["league_id"]):
        market = None
    custom = _custom(data, store, market)
    trends = MarketTrendService(intelligence_checkpoint_store) if market else None
    result = []
    for pid, report in reports.items():
        asset = "player:" + pid
        price = report.core_values.market.score
        movement = {}
        if trends:
            movement = trends.trend_for_asset(
                asset, price, league_id=str(data["league"]["league_id"]),
                generation=market.semantic_generation,
                current_semantics=current_comparison(market.data, asset, price),
                include_comparison_values=True)
        player = data["players"][pid]
        status = player.get("injury_status") or player.get("status") or "Status unknown"
        result.append(dict(pid=pid, profile=report.profile, sample=samples.get(pid),
                           season_rank=ranks.get(pid), ranks=scoring_ranks(data, samples, pid), status=status,
                           projection=projections[pid], price=price, custom=custom.get(asset),
                           trend=movement, season=data["league"].get("season")))
    return result
