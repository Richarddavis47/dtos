"""Canonical user-facing franchise identity resolution."""
from __future__ import annotations

from typing import Any


def canonical_team_name(team: dict[str, Any] | None) -> str:
    """Return the best public franchise identity without numbered fallbacks."""
    row = team or {}
    for key in ("verified_franchise_name", "team_name", "owner", "display_name", "franchise_name"):
        value = str(row.get(key) or "").strip()
        if value:
            return value
    return "Unassigned Franchise"


def team_name_map(data: dict[str, Any]) -> dict[int, str]:
    return {
        int(team.get("roster_id") or 0): canonical_team_name(team)
        for team in data.get("teams") or ()
        if int(team.get("roster_id") or 0)
    }


def team_name_for(data: dict[str, Any], roster_id: int | str | None) -> str:
    try:
        key = int(roster_id or 0)
    except (TypeError, ValueError):
        key = 0
    return team_name_map(data).get(key, "Unassigned Franchise")


def sleeper_franchise_name(roster, owner):
    """Team names in the Sleeper league users list are scoped to that league."""
    for metadata in (roster.get('metadata'), owner.get('metadata')):
        name = (metadata or {}).get('team_name')
        if isinstance(name, str) and name.strip():
            return name.strip()
    return None


def prepared_membership_name(membership, data, *, manager_names=()):
    if membership is None or membership.roster_id is None:
        return None
    league = data.get('league') or {}
    season = getattr(membership, 'season', None)
    aliases = {str(value).strip().casefold() for value in manager_names if value}
    aliases.update({'franchise', 'unassigned franchise', 'team found on sleeper'})
    if (str(league.get('league_id')) == str(membership.league_id)
            and (season is None or not league.get('season') or str(league['season']) == str(season))):
        teams = [team for team in data.get('teams') or () if team.get('roster_id') == membership.roster_id]
        if len(teams) > 1:
            return None
        if teams:
            team = teams[0]
            member = getattr(membership, 'sleeper_user_id', None)
            owners = {str(team.get('owner_id') or ''), *map(str, team.get('co_owners') or ())}
            if member and team.get('owner_id') and 'co_owners' in team and str(member) not in owners:
                return None
            owner = str(team.get('owner') or '').strip()
            if owner:
                aliases.add(owner.casefold())
            if 'verified_franchise_name' in team:
                name = team['verified_franchise_name']
                # A compatible current roster can explicitly lack a name.
                # A saved name helps when this current evidence is absent.
                return name.strip() if isinstance(name, str) and name.strip() else None
            # Older publications had only the display name. Reuse it when
            # a separate manager identity establishes that it is a team name.
            if owner:
                name = str(team.get('team_name') or '').strip()
                if name and name.casefold() not in aliases:
                    return name
    saved = (membership.franchise_name or '').strip()
    return saved if saved and saved.casefold() not in aliases else None


def membership_state(membership, runtime_manager):
    """Only reuse an already resident snapshot for this league and season."""
    resident = getattr(runtime_manager, "resident", None)
    runtime = resident(membership.league_id) if membership and resident else None
    state = runtime.state if runtime else {}
    league = ((state.get("data") or {}).get("league") or {})
    season = getattr(membership, "season", None)
    if (not membership or str(league.get("league_id")) != str(membership.league_id)
            or (season and league.get("season") and str(league["season"]) != str(season))):
        return {}
    return state


def account_franchise_name(account, membership, runtime_manager, *, prepared=None):
    """Use only the account's membership and already prepared league data."""
    if not membership or membership.account_id != account.account_id:
        return None
    if not (prepared or {}).get("teams") or str((prepared.get('league') or {}).get('league_id')) != str(membership.league_id):
        prepared = membership_state(membership, runtime_manager).get("data")
    return prepared_membership_name(membership, prepared or {}, manager_names=(
        account.sleeper_username, account.display_name,
    ))
