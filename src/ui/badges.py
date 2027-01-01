"""Evidence-gated league badges. Presentation only; no inferred standings."""

from html import escape

from src.platform.account_context import current_account


def explained_badge(label: str, explanation: str, kind: str) -> str:
    return (
        f'<details class="ds-badge-detail" data-badge="{escape(kind)}">'
        f"<summary>{escape(label)}</summary><p>{escape(explanation)}</p></details>"
    )


def you_badge(data: dict, roster_id: int) -> str:
    account = current_account()
    membership = account.membership if account else None
    league_id = str((data.get("league") or {}).get("league_id") or "")
    if (
        not membership
        or membership.league_id != league_id
        or membership.roster_id != roster_id
    ):
        return ""
    return '<span class="ds-badge ds-you">You</span>'


def position_chip(position: str | None) -> str:
    if position not in {"QB", "RB", "WR", "TE"}:
        return ""
    return f'<span class="ds-position" data-position="{position}">{position}</span>'


def official_ranks(data: dict) -> dict[int, int]:
    """Accept only a complete, unique Sleeper-reported rank set, never sort records."""
    from src.ui.intelligence_presentation import league_is_preseason

    teams = data.get("teams") or []
    if not teams or league_is_preseason(data):
        return {}
    ranks = [team.get("official_standing_rank") for team in teams]
    if any(type(rank) is not int for rank in ranks) or set(ranks) != set(
        range(1, len(teams) + 1)
    ):
        return {}
    return {int(team["roster_id"]): rank for team, rank in zip(teams, ranks)}


def standing_badge(rank: int | None, *, derived: bool = False) -> str:
    if rank is None:
        return ""
    medal = {1: "Gold", 2: "Silver", 3: "Bronze"}.get(rank)
    return explained_badge(
        f"{ {1: '🥇', 2: '🥈', 3: '🥉'}.get(rank, '')} #{rank}",
        (f"DTOS-organized standings: place {rank}, by Sleeper record then Points For. " if derived
         else f"Official Sleeper league standings: place {rank}. ")
        + (f"{medal} marks this {'statistical' if derived else 'official'} placement." if medal else ""),
        f"standing-{rank}",
    )


def movement_badge(
    current: int | None, previous: int | None, period: str | None, *, derived: bool = False
) -> str:
    if (
        not period
        or type(current) is not int
        or type(previous) is not int
        or min(current, previous) < 1
    ):
        return ""
    change = previous - current
    if not change:
        return ""
    return explained_badge(
        ("↑" if change > 0 else "↓") + str(abs(change)),
        f"{'DTOS-derived' if derived else 'Official'} standings movement over {period}: #{previous} to #{current}. Not a win/loss streak.",
        "movement",
    )


def streak_badge(results: list[str], period: str | None) -> str:
    """Only an explicitly completed, ordered result sequence supports a streak."""
    if (
        not period
        or not results
        or results[-1] not in {"W", "L"}
        or any(row not in {"W", "L", "T"} for row in results)
    ):
        return ""
    last, count = results[-1], 0
    for row in reversed(results):
        if row != last:
            break
        count += 1
    return explained_badge(
        f"{last}{count}",
        f"{count} consecutive {('win' if last == 'W' else 'loss') if count == 1 else ('wins' if last == 'W' else 'losses')} in {period}. Head-to-head results, not rank movement.",
        "streak",
    )


def defending_champion(data: dict) -> tuple[int, int] | None:
    """Consume the canonical historical result, never re-score raw UI brackets.

    Historical roster membership and source identity are independent of the
    active roster list. The latter only determines where an admitted badge fits.
    """
    from services.history import season_archive_section
    from src.core.history_context.playoffs import roster_identity

    league = data.get("league") or {}
    league_id = str(league.get("league_id") or "")
    try:
        season = int(league["season"]) - 1
        if not league_id:
            return None
        evidence = season_archive_section(league_id, season, "playoffs")
        historical = evidence.get("season_context") or {}
        source = str(historical.get("sleeper_season_league_id") or "")
        predecessor = str(league.get("previous_league_id") or "")
        if (
            historical.get("status") != "complete"
            or str(historical.get("season")) != str(season)
            or str(historical.get("sleeper_season")) != str(season)
            or not source
            or source != (predecessor or league_id)
        ):
            return None
        result = evidence.get("result") or {}
        champion = roster_identity(result.get("champion_roster_id"))
        finalist = roster_identity(result.get("runner_up_roster_id"))
        participants = [roster_identity(value) for value in result.get("championship_roster_ids") or []]
        historical_rosters = set(evidence.get("historical_roster_ids") or [])
        if (
            champion is None or finalist is None or champion == finalist
            or len(participants) != 2 or set(participants) != {champion, finalist}
            or not {champion, finalist} <= historical_rosters
        ):
            return None
        if champion not in {roster_identity(team.get("roster_id")) for team in data.get("teams") or []}:
            return None
        return season, champion
    except (OSError, ValueError, KeyError, TypeError):
        # Unavailable/corrupt history never becomes a guessed achievement.
        return None


def champion_badge(champion: tuple[int, int] | None, roster_id: int) -> str:
    if champion is None or champion[1] != roster_id:
        return ""
    return explained_badge(
        "🏆",
        f"{champion[0]} defending champion. Basis: the completed season’s Sleeper winners-bracket championship result for this league.",
        "champion",
    )


def franchise_season_result(data, season, roster_id, rank):
    """A season record belongs to the franchise seat, independently of its manager."""
    place = '#' + escape(str(rank))
    if type(rank) is int and rank > 0:
        suffix = 'th' if 11 <= rank % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(rank % 10, 'th')
        place = f'{rank}{suffix}'
    year = escape(str(season))
    text = f'<b>{year} regular season · {place}</b>'
    if defending_champion(data) == (int(season), roster_id):
        text += f'<br><b>🏆 {year} postseason · League champion</b>'
    return f'<p>{text}<br><small>Franchise record · Ownership and league rules may have changed.</small></p>'
