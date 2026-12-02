"""DTOS league settings routes."""
from __future__ import annotations

from html import escape
from typing import Any, Awaitable, Callable

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from app_metadata import BUILD_NUMBER, PRODUCT_VERSION, repository_metadata
from src.core.history_context.coverage import list_state
from src.core.history_context.transaction_periods import admitted_metadata, compatible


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
        return f'DTOS has not prepared transaction coverage for Week {week}.'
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
        return f'DTOS could not verify the prepared transaction list for Week {week}.'
    if evidence == 'observed_empty':
        return (f'Sleeper returned no transactions for Week {week}.' if period.get('state') == 'observed_empty'
                else f'The retained Week {week} transaction list is empty. Its check date is not recorded.')
    if evidence == 'observed':
        return f'{len(rows)} transaction records are available for Week {week}.'
    return f'DTOS has not prepared transaction coverage for Week {week}.'


def _price_source_status(row: dict[str, Any]) -> str:
    if row.get('status') == 'failed':
        return ('The latest refresh failed. Last checked evidence remains available.'
                if row.get('refresh_result') == 'cached_fallback' else
                'The latest refresh failed. No earlier values are available from this source.')
    count = row.get('records_retrieved')
    if row.get('status') == 'healthy' and type(count) is int and count >= 0:
        return f'{count} records matched the last successful check.'
    return 'DTOS has not prepared coverage from this source yet.'


def create_settings_router(
    *,
    ensure_fresh: EnsureFresh,
    require_data: RequireData,
    page: PageRenderer,
) -> APIRouter:
    """Create the League Settings router using shared app dependencies."""
    router = APIRouter()

    @router.get("/settings", response_class=HTMLResponse)
    async def settings_page() -> HTMLResponse:
        await ensure_fresh()
        data = require_data()
        branch, commit = repository_metadata()
        scoring_labels = {"pass_yd": "Passing yard", "pass_td": "Passing touchdown", "pass_int": "Interception thrown", "rush_yd": "Rushing yard", "rush_td": "Rushing touchdown", "rec": "Reception", "rec_yd": "Receiving yard", "rec_td": "Receiving touchdown", "bonus_rec_te": "Additional points per TE reception", "fum_lost": "Fumble lost"}
        scoring_rows = "".join(
            f"<tr><td>{escape(scoring_labels.get(key, str(key).replace("_", " ").title()))}<details><summary>Source key</summary><code>{escape(str(key))}</code></details></td><td>{escape(str(value))}</td></tr>"
            for key, value in sorted(data["scoring_settings"].items())
        )
        setting_rows = "".join(
            f"<tr><td>{escape(str(key))}</td><td>{escape(str(value))}</td></tr>"
            for key, value in sorted(data["league_settings"].items())
        )
        positions = " ".join(
            f'<span class="pill">{escape(str(position))}</span>'
            for position in data["roster_positions"]
        )
        provider_status = (data.get('market_data') or {}).get('provider_status') or {}
        prepared_status = [('Sleeper transactions', _transaction_source_status(data))]
        prepared_status.extend((name, _price_source_status(provider_status.get(name) or {}))
                               for name in ('DynastyProcess', 'FantasyCalc'))
        provider_rows = "".join(
            f"<tr><th scope='row'>{escape(name)}</th><td>{escape(status)}</td></tr>"
            for name, status in prepared_status
        )
        body = f"""
<h2>Your league rules</h2>
<section class="card"><h3>Lineup and roster spots</h3><p>{positions}</p><p class="muted">Rules below belong to the active league.</p></section>
<div class="grid">
  <div class="card ds-table-wrap"><h3>Scoring Settings</h3><table><tbody>{scoring_rows}</tbody></table></div>
  <details class="card ds-table-wrap"><summary>Additional league settings</summary><h3>League Settings</h3><table><tbody>{setting_rows}</tbody></table></details>
</div>
<details class="card" id="sync-status"><summary>Application &amp; source status</summary>
  <div class="ds-table-wrap">
    <h3>Application version</h3>
    <table><tbody>
      <tr><td>DTOS version</td><td>{escape(PRODUCT_VERSION)}</td></tr>
      <tr><td>Build</td><td>{BUILD_NUMBER}</td></tr>
      <tr><td>Git branch</td><td>{escape(branch)}</td></tr>
      <tr><td>Latest commit</td><td>{escape(commit)}</td></tr>
    </tbody></table>
  </div>
<div class="ds-table-wrap"><h3>Data sources</h3><p class="muted">Shows the source records prepared for the selected league. Check My Team or Market for the evidence available for a specific player or pick.</p><table><thead><tr><th>Source</th><th>Prepared evidence</th></tr></thead><tbody>{provider_rows}</tbody></table></div></details>
"""
        return page("League Settings", body)

    return router
