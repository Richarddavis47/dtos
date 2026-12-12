"""Canonical user-facing franchise identity resolution."""
from __future__ import annotations

from typing import Any


def canonical_team_name(team: dict[str, Any] | None) -> str:
    """Return the best public franchise identity without numbered fallbacks."""
    row = team or {}
    for key in ("team_name", "owner", "display_name", "franchise_name"):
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


def prepared_membership_name(membership, data):
    if membership and str((data.get('league') or {}).get('league_id')) == str(membership.league_id):
        matches = [team for team in data.get('teams') or [] if team.get('roster_id') == membership.roster_id]
        if len(matches) == 1:
            team = matches[0]
            if (name := team.get('verified_franchise_name')) or (
                    (name := team.get('team_name')) and team.get('owner') and name != team['owner']):
                return name
    return membership.franchise_name if membership else None
