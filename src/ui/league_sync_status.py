"""Shared customer copy for league updates and action-specific evidence."""
from html import escape

from src.core.sync_status import LeagueUpdate
from src.ui.customer_experience import readable_time

SYNC_STATUS_URL = "/settings?view=sync#sync-status"
TRADE_STATUS = "Trade search checks availability when you start."
LEAGUE_SYNC_STATUS_CSS = """
.league-sync-summary{margin:.65rem 0;color:var(--muted,var(--text-secondary));overflow-wrap:anywhere}
.league-sync-summary p{margin:.2rem 0}
.league-sync-summary b{color:var(--text,var(--text-primary))}
.league-sync-summary a{display:inline-flex;align-items:center;min-height:44px;margin-inline-start:.4rem;text-decoration:underline;color:var(--accent,var(--accent-primary))}
"""
STATUS_LABELS = {
    "available": "League data is available.",
    "saved": "Using your last league update.",
    "queued": "League update is waiting for capacity.",
    "refreshing": "League update in progress.",
    "failed": "The latest league update failed.",
    "unavailable": "No usable league data yet.",
}


def league_status_summary(update: LeagueUpdate, *, details: bool = False) -> str:
    label = STATUS_LABELS[update.status]
    if update.status in {"queued", "refreshing", "failed"}:
        label += " Using your last league update." if update.has_data else " No usable league data yet."
    if update.updated_at:
        stamp = f'<time datetime="{escape(update.updated_at)}">{escape(readable_time(update.updated_at))}</time>'
    else:
        stamp = "Time not recorded" if update.has_data else "None recorded"
    # Explicitly qualify individual actions. Being able to view a saved roster
    # makes no claim about current prices or admission for a new Trade search.
    note = TRADE_STATUS if update.has_data else "League views need a successful update."
    link = "" if details else f' <a id="league-sync-status-link" href="{SYNC_STATUS_URL}">Review Sync Status</a>'
    return (f'<div class="league-sync-summary" data-league-update="{update.status}" '
            f'role="group" aria-label="League update for {escape(update.league_name, quote=True)}">'
            f'<p><b>{label}</b> {note}</p><p>Last successful league update · {stamp}{link}</p></div>')


def market_status_details(snapshot: dict | None) -> str:
    """Use the existing compatible Market publication's independent status."""
    if not snapshot:
        return "Market status has not been checked here. Open Market to see available prices."
    state = snapshot.get("state")
    messages = {
        "ready": "Compatible Market prices are available.",
        "waiting": "Market is waiting for compatible prepared prices.",
        "preparing": "Market prices are being prepared.",
        "incompatible": "The saved prices do not match the current league evidence.",
        "empty": "The prepared Market contains no assets.",
        "failed": "The latest Market preparation failed.",
        "source_failed": "A source update failed and compatible Market prices are not ready.",
        "stale": "The last compatible Market prices are available.",
    }
    message = messages.get(state, "Market price status is unknown.")
    if state == "stale" and snapshot.get("stale_cause") == "market":
        message += " A Market source could not update."
    return message
