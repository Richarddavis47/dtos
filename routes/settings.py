"""DTOS league settings routes."""
from __future__ import annotations

from html import escape
from typing import Any, Awaitable, Callable

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app_metadata import BUILD_NUMBER, PRODUCT_VERSION
from config import SYNC_MINUTES
from src.core.history_context.coverage import list_state
from src.core.history_context.transaction_periods import admitted_metadata, compatible
from src.core.sync_status import league_update
from src.platform.league_context import current_league_context
from src.ui.collection import section_links
from src.ui.customer_experience import readable_time
from src.ui.intelligence_presentation import human_status, lineup_slot_label
from src.ui.league_sync_status import league_status_summary, market_status_details


EnsureFresh = Callable[[], Awaitable[None]]
RequireData = Callable[[], dict[str, Any]]
PageRenderer = Callable[[str, str], HTMLResponse]


def _transaction_source_status(data: dict[str, Any]) -> str:
    week = data.get('week')
    if type(week) is not int or not 0 <= week <= 18:
        return 'The league week is not confirmed yet.'
    league = data.get('league') or {}
    league_id, season = league.get('league_id'), league.get('season')
    if not league_id or not season or not compatible(data, league_id, season):
        return f'Week {week} transactions haven’t been checked yet.'
    period = (admitted_metadata(data, league_id, season).get('periods') or {}).get(str(week), {})
    buckets = data.get('season_transactions')
    buckets = buckets if isinstance(buckets, dict) else {}
    rows = buckets.get(str(week), buckets.get(week))
    evidence = list_state(rows, supplied=str(week) in buckets or week in buckets)
    if period.get('state') == 'failed':
        suffix = ' Last checked evidence remains available.' if period.get('retained_last_valid') and evidence in {'observed', 'observed_empty'} else ''
        return f'The latest Week {week} transaction check failed.' + suffix
    if period.get('state') in {'unavailable', 'malformed'} or evidence in {'unavailable', 'malformed'}:
        return f'Sleeper did not return a usable transaction list for Week {week}.'
    if period.get('state') in {'observed', 'observed_empty'} and period['state'] != evidence:
        return f'The saved transaction list for Week {week} could not be verified.'
    if evidence == 'observed_empty':
        return (f'Sleeper returned no transactions for Week {week}.' if period.get('state') == 'observed_empty'
                else f'The saved list for Week {week} is empty. Its check date was not recorded.')
    if evidence == 'observed':
        count = len(rows)
        return f'{count} {"transaction" if count == 1 else "transactions"} recorded for Week {week}.'
    return f'Week {week} transactions haven’t been checked yet.'


def _price_source_status(row: dict[str, Any]) -> str:
    if row.get('status') == 'failed':
        return ('The latest refresh failed. Last checked evidence remains available.'
                if row.get('refresh_result') == 'cached_fallback' else
                'The latest refresh failed. No earlier values are available from this source.')
    count = row.get('records_retrieved')
    if row.get('status') == 'healthy' and type(count) is int and count >= 0:
        return f'{count} records matched the last successful check.'
    return 'DTOS has yet to verify any prices from this source.'


def _setting_value(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (list, dict)):
        return "See the detailed setting in Sleeper"
    return human_status(value, fallback="Sleeper did not supply a setting") if not isinstance(value, (int, float)) else str(value)


def create_settings_router(
    *,
    ensure_fresh: EnsureFresh,
    require_data: RequireData,
    page: PageRenderer,
    observe_status=None,
) -> APIRouter:
    """Create the League Settings router using shared app dependencies."""
    router = APIRouter()

    @router.get("/settings", response_class=HTMLResponse)
    async def settings_page(view: str = "") -> HTMLResponse:
        focus_status = view == "sync"
        if not focus_status:
            await ensure_fresh()
        if observe_status is not None:
            data, update, prices = observe_status()
        else:
            data = {} if focus_status else require_data()
            context = current_league_context()
            league_id = str((data.get("league") or {}).get("league_id") or "")
            update = league_update(context.state if context else {"data": data}, league_id,
                                   runtime=context.runtime if context else None)
            prices = None
        scoring_labels = {"pass_yd": "Passing yard", "pass_td": "Passing touchdown", "pass_int": "Interception thrown", "rush_yd": "Rushing yard", "rush_td": "Rushing touchdown", "rec": "Reception", "rec_yd": "Receiving yard", "rec_td": "Receiving touchdown", "bonus_rec_te": "Additional points per TE reception", "fum_lost": "Fumble lost"}
        scoring_labels.update({
            "pass_td_40p": "Passing touchdown of 40+ yards",
            "rush_td_40p": "Rushing touchdown of 40+ yards",
            "rec_td_40p": "Receiving touchdown of 40+ yards",
            "pts_allow_35p": "Defense allows 35+ points",
            "safe": "Safety",
            "def_st_ff": "Forced fumble by team special teams",
            "def_st_fum_rec": "Fumble recovery by team special teams",
            "def_st_td": "Team special teams touchdown",
            "st_ff": "Special teams forced fumble by a player",
            "st_fum_rec": "Special teams fumble recovery by a player",
            "st_td": "Special teams touchdown by a player",
            "def_td": "Defensive touchdown", "fum_rec": "Fumble recovery",
            "ff": "Forced fumble", "int": "Defensive interception",
            "blk_kick": "Blocked kick", "xpm": "Extra point made", "xpmiss": "Extra point missed",
            "fgm": "Field goal made", "fgmiss": "Field goal missed",
            "pass_2pt": "Two-point pass", "rec_2pt": "Two-point reception",
            "rush_2pt": "Two-point rush", "sack": "Sack", "def_pass_def": "Pass defended",
        })
        for distance, label in (("0_19","0–19"), ("20_29","20–29"), ("30_39","30–39"),
                                ("40_49","40–49"), ("50p","50+")):
            scoring_labels["fgm_" + distance] = "Field goal made · " + label + " yards"
            scoring_labels["fgmiss_" + distance] = "Field goal missed · " + label + " yards"
        scoring_rows = "".join(
            f"<tr><td>{escape(scoring_labels.get(key, str(key).replace("_", " ").title()))}</td><td>{escape(str(value))}</td></tr>"
            for key, value in sorted((data.get("scoring_settings") or {}).items())
        )
        setting_rows = "".join(
            f"<tr><td>{escape(human_status(key))}</td><td>{escape(_setting_value(value))}</td></tr>"
            for key, value in sorted((data.get("league_settings") or {}).items())
        )
        from collections import Counter
        ordered = [escape(lineup_slot_label(slot)) for slot in data.get("roster_positions") or ()]
        positions = " ".join(
            f'<span class="pill">{name if count == 1 else f"{count} {name} spots"}</span>'
            for name, count in Counter(ordered).items()
        ) or "Sleeper lineup rules haven’t been loaded for this league."
        order = ("<details><summary>See every slot in order</summary><p>"
                 + " · ".join(ordered) + "</p></details>") if ordered else ""
        provider_status = (data.get('market_data') or {}).get('provider_status') or {}
        prepared_status = [('Sleeper transactions', _transaction_source_status(data))]
        prepared_status.extend((name, _price_source_status(provider_status.get(name) or {}))
                               for name in ('DynastyProcess', 'FantasyCalc'))
        provider_rows = "".join(
            f"<tr><th scope='row'>{escape(name)}</th><td>{escape(status)}</td></tr>"
            for name, status in prepared_status
        )
        league_rules = f"""
<h2>Your league rules</h2>
<section class="card"><h3>Lineup and roster spots</h3><p>{positions}</p>{order}<p class="muted">Rules below belong to the active league.</p></section>
<div class="grid">
  <details class="card ds-table-wrap"><summary>Scoring Settings</summary><table><tbody>{scoring_rows}</tbody></table></details>
  <details class="card ds-table-wrap"><summary>Additional league settings</summary><h3>League Settings</h3><table><tbody>{setting_rows}</tbody></table></details>
</div>
""" if data else '<p>League rules will appear after a usable league update is available.</p>'
        previous = '<p>The previous league update failed.</p>' if update.previous_failure else ''
        market_date = (
            f' Last compatible Market preparation · {escape(readable_time(prices["updated_at"]))}.'
            if prices and prices.get("updated_at") else ""
        )
        shortcuts = section_links("League and personal settings", (
            ("Account", "/account"), ("Your leagues", "/account/leagues"),
            ("Custom Rankings", "/account/my-dtos"), ("Strategy", "/front-offices")))
        body = f"""
<section class="member-rules">
{shortcuts}
{league_status_summary(update, details=True)}{previous}
<details class="card" id="sync-status"{' open' if focus_status else ''}><summary>Sync Status</summary>
  <h2>{escape(update.league_name)}</h2>
  <p>Automatic league updates run every {SYNC_MINUTES} minutes while the service is active. Check prices and projections for their own update times.</p>
  <h3>What you can use</h3>
  <ul>
    <li><b>League views.</b> {'You can review saved rosters, lineups and results where evidence is available.' if update.has_data else 'DTOS needs a usable league update to show rosters, lineups and results.'}</li>
    <li><b>Market prices.</b> {escape(market_status_details(prices))}{market_date} Individual prices have their own source dates.</li>
    <li><b>Trade search.</b> DTOS checks league evidence and capacity when you start a search.</li>
  </ul>
  <div class="ds-table-wrap">
    <h3>Application version</h3>
    <table><tbody>
      <tr><td>DTOS version</td><td>{escape(PRODUCT_VERSION)}</td></tr>
      <tr><td>Build</td><td>{BUILD_NUMBER}</td></tr>
    </tbody></table>
  </div>
<div class="ds-table-wrap"><h3>Data sources</h3><p class="muted">Shows the source records prepared for the selected league. Check My Team or Market for the evidence available for a specific player or pick.</p><table><thead><tr><th>Source</th><th>Prepared evidence</th></tr></thead><tbody>{provider_rows}</tbody></table></div></details>
{league_rules}</section>
"""
        return page("League Settings", body)

    return router
