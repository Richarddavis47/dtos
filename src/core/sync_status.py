"""Fixed synchronization status messages; cached exception text is never evidence."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from src.core.history_context.timestamps import canonical_utc_timestamp

SYNC_ATTEMPT_BASELINE = "_league_update_before_attempt"


@dataclass(frozen=True, slots=True)
class LeagueUpdate:
    league_name: str
    status: str
    has_data: bool
    updated_at: str | None
    previous_failure: bool


def league_update(state: Mapping[str, Any], league_id: str, *,
                  league_name: str = "Selected league", runtime=None) -> LeagueUpdate:
    """Describe the admitted league snapshot and its latest update separately."""
    data = state.get("data") or {}
    league = data.get("league") or {}
    if league and str(league.get("league_id") or "") != league_id:
        return LeagueUpdate(league_name, "unavailable", False, None, False)
    has_data = bool(league and data.get("teams"))
    synced_at = state.get("last_sync")
    prior = state.get(SYNC_ATTEMPT_BASELINE) if state.get("syncing") else None
    if prior is not None:
        # The working roster and its source clock can be installed partway
        # through sync. Keep the previous successful clock until it finishes.
        has_data, synced_at = prior
    updated_at = canonical_utc_timestamp(synced_at) if has_data else None
    lifecycle = getattr(runtime, "lifecycle", {})
    runtime_status = getattr(runtime, "status", None)
    preparation = state.get("preparation_state") or lifecycle.get("preparation_state")
    failed = bool(state.get("last_error")) or preparation == "failed"
    if state.get("syncing") or runtime_status == "hydrating":
        status = "refreshing"
    elif preparation == "waiting_for_capacity" or runtime_status == "deferred":
        status = "queued"
    elif failed or runtime_status == "failed" or lifecycle.get("refresh_state") == "failed":
        status = "failed"
    elif has_data:
        status = "saved" if preparation == "last_valid" else "available"
    else:
        status = "unavailable"
    return LeagueUpdate(str(league.get("name") or league_name), status, has_data, updated_at,
                        failed and status in {"queued", "refreshing"})


def synchronization_warning(state: Mapping[str, Any], *, transactions: bool = False) -> str:
    """Describe availability without reading or formatting an exception message.

    Callers decide whether a failure occurred. Existing last-valid data remains
    usable under its normal admission rules; this message never revalidates it.
    """
    subject = "Transactions" if transactions else "League data"
    if state.get("data"):
        return (f"{subject} could not be refreshed. Showing the last successfully loaded "
                "information; it may be out of date. Try again later.")
    return f"{subject} could not be refreshed. No saved league data is available. Try again or choose another connected league."


def safe_sync_state(state: Mapping[str, Any]) -> dict[str, Any]:
    """Shallow cache/status copy that also handles legacy raw error strings."""
    result = dict(state)
    result.pop(SYNC_ATTEMPT_BASELINE, None)
    for key, transactions in (("last_error", False), ("transactions_last_error", True)):
        if key in result:
            result[key] = synchronization_warning(state, transactions=transactions) if result[key] else None
    return result
