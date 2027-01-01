"""DTOS Transactions Center routes and presentation."""
from __future__ import annotations

from src.core.sync_status import synchronization_warning

import asyncio
from html import escape
from src.ui.customer_experience import readable_time
from pathlib import Path
from typing import Any, Awaitable, Callable
from urllib.parse import parse_qsl, quote, urlencode

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from src.ui.intelligence_presentation import available, human_status

from components.asset_intelligence import player_dossier
from src.core.player_ownership import PlayerOwnershipIndex
from config import LEAGUE_ID
from services.asset_intelligence import build_player_dossier, validated_trade_origin
from services.transactions import transaction_center
from services.historical_archive import archive_view
from src.core.data_platform import data_platform
from src.core.historical_memory.read_model import historical_graph
from src.core.history_context import canonical_history_store
from src.core.projection_intelligence import projection_service
from src.platform.league_context import current_league_context
from services.player_projection_view import player_projection_view
from src.ui.player_projections import player_projection_panel
from src.ui.market_facts import market_fact_html


EnsureFresh = Callable[[], Awaitable[None]]
RefreshTransactions = Callable[[], Awaitable[bool]]
RequireData = Callable[[], dict[str, Any]]
PageRenderer = Callable[[str, str], HTMLResponse]

TRANSACTIONS_CSS = """
<style>
.tx-active-filters{display:flex;flex-wrap:wrap;gap:6px;padding:0;list-style:none}
.tx-active-filters li{padding:4px 9px;border:1px solid var(--line);border-radius:12px;overflow-wrap:anywhere}
.tx-disclosure{margin-top:12px}.tx-disclosure summary{min-height:44px;align-content:center;cursor:pointer;font-weight:700}
.tx-disclosure form{margin-top:8px}.tx-stat{min-width:0;overflow-wrap:anywhere}
.tx-hero{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;margin-bottom:14px;flex-wrap:wrap}
.tx-hero h2{margin:0 0 5px}.tx-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.tx-actions form{margin:0}
.tx-refresh{border:0;border-radius:10px;padding:11px 15px;background:var(--accent);color:#062018;font-weight:850;cursor:pointer}
.tx-refresh-meta{font-size:11px;color:var(--muted);max-width:250px;text-align:right}.tx-alert{padding:11px 13px;border-radius:10px;margin:10px 0 14px;border:1px solid var(--line)}
.tx-alert.good{background:rgba(110,231,183,.08);border-color:rgba(110,231,183,.42)}.tx-alert.bad{background:rgba(248,113,113,.08);border-color:rgba(248,113,113,.42)}
.tx-stats{display:grid;grid-template-columns:repeat(6,minmax(130px,1fr));gap:10px;margin-bottom:14px}.tx-stat{background:linear-gradient(180deg,#14263d,#0b1727);border:1px solid var(--line);border-radius:13px;padding:13px}
.tx-stat b{display:block;font-size:23px;line-height:1.15}.tx-stat span{display:block;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.07em;margin-bottom:6px}.tx-stat small{color:var(--muted)}
.tx-filters{display:grid;grid-template-columns:repeat(4,minmax(150px,1fr));gap:10px}.tx-field label{display:block;color:var(--muted);font-size:10px;font-weight:850;text-transform:uppercase;letter-spacing:.07em;margin:0 0 5px}
.tx-field input,.tx-field select{width:100%;border:1px solid var(--line);border-radius:9px;background:#0b1727;color:var(--text);padding:10px}.tx-filter-actions{display:flex;align-items:end;gap:8px}
.tx-filter-actions button,.tx-reset{display:inline-block;border:1px solid var(--line);border-radius:9px;padding:10px 13px;background:#182a40;color:var(--text);font-weight:800;cursor:pointer}.tx-reset{color:var(--muted)}
.tx-table-wrap{overflow-x:auto;margin-top:14px;border:1px solid var(--line);border-radius:14px;background:#101d2d}.tx-table{min-width:980px}.tx-table th{white-space:nowrap;background:#0b1727}.tx-table th a{color:var(--muted)}
.tx-table td{padding:13px 10px}.tx-time{white-space:nowrap}.tx-type{display:inline-block;padding:4px 8px;border-radius:999px;border:1px solid var(--line);font-size:10px;font-weight:900;text-transform:uppercase;letter-spacing:.06em}.tx-type.trade{color:var(--gold);border-color:rgba(245,196,81,.5)}.tx-type.waiver{color:#93c5fd;border-color:rgba(96,165,250,.5)}
.tx-teams,.tx-assets{display:grid;gap:6px}.tx-team{display:flex;gap:6px;align-items:baseline;flex-wrap:wrap}.tx-team a{color:var(--accent);font-weight:800}.tx-team small{color:var(--muted)}
.tx-asset{border-left:2px solid var(--line);padding-left:8px}.tx-asset-main{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.tx-asset a{font-weight:800}.tx-movement{font-size:10px;color:var(--muted)}
.position-badge{display:inline-block;min-width:34px;text-align:center;border:1px solid var(--line);border-radius:999px;padding:2px 5px;font-size:9px;color:var(--accent);font-weight:900}.tx-id{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:10px;word-break:break-all;color:var(--muted)}
.tx-raw summary{cursor:pointer;color:var(--muted);font-size:10px;margin-top:7px}.tx-raw pre{max-width:440px;max-height:220px;overflow:auto;font-size:10px;background:#07111f;padding:8px;border-radius:8px}
.tx-empty{text-align:center;padding:34px;color:var(--muted)}.tx-pagination{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:12px;flex-wrap:wrap}.tx-pages{display:flex;gap:6px;flex-wrap:wrap}.tx-pages a,.tx-pages span{border:1px solid var(--line);border-radius:8px;padding:7px 10px}.tx-pages .current{background:var(--accent);color:#062018;font-weight:900}
.player-hero{display:grid;grid-template-columns:auto 1fr;gap:14px;align-items:center}.player-monogram{width:58px;height:58px;border-radius:16px;background:#182a40;border:1px solid var(--line);display:grid;place-items:center;font-size:20px;font-weight:950;color:var(--accent)}
@media(max-width:1000px){.tx-stats{grid-template-columns:repeat(3,1fr)}.tx-filters{grid-template-columns:repeat(2,1fr)}}
@media(max-width:600px){.tx-stats{grid-template-columns:repeat(2,1fr)}.tx-filters{grid-template-columns:1fr}.tx-refresh-meta{text-align:left}.tx-hero{display:block}.tx-actions{margin-top:10px}.tx-stat b{font-size:19px}
.tx-archive-table{min-width:0}
.tx-archive-table thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.tx-archive-table tbody,.tx-archive-table tr,.tx-archive-table td{display:block}
.tx-archive-table tr{padding:12px;border-bottom:1px solid var(--line)}
.tx-archive-table td{padding:4px 0;border:0;overflow-wrap:anywhere}
.tx-archive-table td p{margin:2px 0}
.tx-table{min-width:0;display:block}.tx-table thead{display:block}.tx-table thead tr{display:flex;flex-wrap:wrap}.tx-table thead th{border:0;padding:10px;font-size:12px}
.tx-table tbody{display:grid;gap:12px;padding:12px}.tx-table tbody tr{display:grid;grid-template-columns:minmax(0,1fr) auto;border:1px solid var(--line);border-radius:12px;background:var(--surface);padding:12px}
.tx-table tbody td{display:block;border:0;padding:4px 0;min-width:0}.tx-table tbody td:nth-child(n+3){grid-column:1/-1;padding-top:12px}.tx-time{white-space:normal;font-size:12px}.tx-asset{padding:8px;border-left:2px solid var(--line);background:var(--surface-elevated);border-radius:6px}.tx-table-wrap{background:transparent;border:0}}
</style>
"""


def _filters(**values: Any) -> dict[str, Any]:
    return {
        "team": values["team"],
        "owner": values["owner"],
        "type": values["transaction_type"],
        "player": values["player"],
        "draft_pick": values["draft_pick"],
        "date_from": values["date_from"],
        "date_to": values["date_to"],
        "q": values["search"],
        "sort": values["sort"],
        "direction": values["direction"],
        "page": values["page_number"],
        "per_page": values["per_page"],
    }


def _query(filters: dict[str, Any], **changes: Any) -> str:
    values = {**filters, **changes}
    return urlencode(
        {key: value for key, value in values.items() if value not in (None, "")}
    )


def _option(value: str, label: str, selected: Any) -> str:
    marker = " selected" if str(selected) == value else ""
    return f'<option value="{escape(value)}"{marker}>{escape(label)}</option>'


def _team_link(roster_id: str | None, label: str | None) -> str:
    if not roster_id or not label:
        return "—"
    return f'<a href="/teams/{quote(str(roster_id))}">{escape(str(label))}</a>'


def _asset_html(asset: dict[str, Any]) -> str:
    if asset["kind"] == "player":
        label = (
            f'<a href="/players/{quote(str(asset["player_id"]))}">'
            f'{escape(str(asset["label"]))}</a>'
        )
    else:
        label = f'<a href="/picks/{quote(str(asset["canonical_pick_id"]))}">{escape(str(asset["label"]))}</a>' if asset.get('canonical_pick_id') else f'<b>{escape(str(asset["label"]))}</b>'
    from src.ui.club import portrait
    visual = portrait(asset['player_id']) if asset['kind'] == 'player' else ''
    movement_parts = []
    if asset.get("source_id"):
        movement_parts.append(
            "From " + _team_link(asset["source_id"], asset.get("source"))
        )
    if asset.get("destination_id"):
        movement_parts.append(
            "To " + _team_link(asset["destination_id"], asset.get("destination"))
        )
    if asset.get("original"):
        movement_parts.append(f'Originally {escape(str(asset["original"]))}')
    movement = " · ".join(movement_parts) or escape(str(asset["action"]))
    return (
        '<div class="tx-asset"><div class="tx-asset-main">'
        f'{visual}<span class="position-badge">{escape(str(asset["position"]))}</span>'
        f"{label}</div><div class=\"tx-movement\">{movement}</div></div>"
    )


def _sort_heading(
    label: str, field: str, filters: dict[str, Any], current_sort: str, direction: str
) -> str:
    next_direction = "asc" if field != current_sort or direction == "desc" else "desc"
    arrow = " ↓" if field == current_sort and direction == "desc" else " ↑" if field == current_sort else ""
    href = "/transactions?" + _query(
        filters, sort=field, direction=next_direction, page=1
    )
    return f'<a href="{escape(href)}">{escape(label + arrow)}</a>'


def _format_refresh_time(value: Any) -> str:
    if not value:
        return "Not yet refreshed"
    return readable_time(value)


def _historical_archive_row(row: dict[str, Any]) -> str:
    detail = (
        f'<a href="{escape(row["trade_dossier_url"])}">Review completed trade</a>'
        if row["trade_dossier_url"]
        else '<details><summary>Source event</summary>' + escape(row["sleeper_transaction_id"]) + '</details>'
    )
    asset_count = len(set(row["adds"]) | set(row["drops"])) + len(row["draft_picks"])
    consideration = ('Consideration unavailable or malformed' if row.get('malformed_consideration') else f'{asset_count} assets recorded')
    faab = f" · {len(row.get('waiver_budget') or [])} FAAB movement(s)" if row.get('waiver_budget') else ''
    return (
        f'<tr><td>{escape(str(row["season"]))} Week {escape(str(row["week"] if row["week"] is not None else "?"))}</td>'
        f'<td>{escape(readable_time(row["occurred_at"]))}</td>'
        f'<td>{escape(row["type"].replace("_", " ").title())}<p>{escape(row.get("franchise_summary") or "Franchise identities unavailable")}</p></td>'
        f'<td>{escape(str(row["status"]))}</td><td>{consideration}{faab}'
        + (' · No completed movement established' if row.get('malformed_consideration') or str(row['status']).casefold() not in {'complete', 'completed'} else '')
        + (' · Exact draft-pick identity incomplete' if row.get('incomplete_pick_identity') else '')
        + f'</td><td>{detail}</td></tr>'
    )


def _archive_period_note(coverage: dict, season: int | None, week: int | None) -> str:
    if season is None or week is None:
        return ''
    periods = next((row.get('transactions') or {} for row in coverage.get('seasons', [])
                    if row['season'] == season), {})
    if week in periods.get('observed', []):
        return ''
    if week in periods.get('observed_empty', []):
        message = f'Sleeper returned no transactions for Week {week}.'
    elif week in periods.get('unacquired', []):
        message = f'DTOS has not retrieved transactions for Week {week}.'
    elif week in periods.get('unavailable', []) or week in periods.get('malformed', []):
        message = f'DTOS could not verify the transaction records for Week {week}.'
    else:
        message = f'DTOS cannot confirm whether Week {week} was retrieved.'
    return f'<p class="muted">{escape(message)}</p>'


def _transactions_table(view: dict[str, Any], filters: dict[str, Any]) -> str:
    rows = []
    for transaction in view["transactions"]:
        teams = "".join(
            '<div class="tx-team">'
            f'<a href="/teams/{quote(str(team["roster_id"]))}">{escape(team["team_name"])}</a>'
            f'<small>{escape(team["owner"])}</small></div>'
            for team in transaction["teams"]
        ) or "—"
        assets = "".join(_asset_html(asset) for asset in transaction["assets"]) or "—"
        trade_detail = (f'<br><a class="timeline-link" href="/trades/history/{quote(str(transaction["id"]), safe="")}">View completed trade trail</a>'
                        if transaction['type'] == 'trade' and transaction['status'] in {'complete', 'completed'} else '')
        rows.append(
            "<tr>"
            f'<td class="tx-time"><b>{readable_time(transaction["timestamp"])}</b></td>'
            f'<td><span class="tx-type {escape(transaction["type"])}">{escape(transaction["type_label"])}</span><br><small class="muted">{escape(transaction["status"])}</small>{trade_detail}</td>'
            f'<td><div class="tx-teams">{teams}</div></td>'
            f'<td><div class="tx-assets">{assets}</div></td>'
            "</tr>"
        )
    if not rows:
        rows.append('<tr><td colspan="4" class="tx-empty"><b>No transactions match these filters.</b><br>Reset the filters or refresh transactions to check for new league activity.</td></tr>')

    sort = str(filters["sort"])
    direction = str(filters["direction"])
    headings = "".join(
        f"<th>{_sort_heading(label, field, filters, sort, direction)}</th>"
        for label, field in (
            ("Date", "date"),
            ("Type", "type"),
            ("Teams involved", "teams"),
            ("Assets exchanged", "assets"),
        )
    )
    return f'<div class="tx-table-wrap"><table class="tx-table"><thead><tr>{headings}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def _pagination(view: dict[str, Any], filters: dict[str, Any]) -> str:
    page = view["page"]
    page_count = view["page_count"]
    start = max(1, page - 2)
    end = min(page_count, page + 2)
    links = []
    if page > 1:
        links.append(f'<a href="/transactions?{escape(_query(filters, page=page - 1))}">Previous</a>')
    for number in range(start, end + 1):
        if number == page:
            links.append(f'<span class="current">{number}</span>')
        else:
            links.append(f'<a href="/transactions?{escape(_query(filters, page=number))}">{number}</a>')
    if page < page_count:
        links.append(f'<a href="/transactions?{escape(_query(filters, page=page + 1))}">Next</a>')
    return (
        '<div class="tx-pagination">'
        f'<span class="muted">Showing {len(view["transactions"])} of {view["total_filtered"]} filtered transactions</span>'
        f'<div class="tx-pages">{"".join(links)}</div></div>'
    )


def create_transactions_router(
    *,
    ensure_fresh: EnsureFresh,
    refresh_transactions: RefreshTransactions,
    require_data: RequireData,
    state: dict[str, Any],
    page: PageRenderer,
    store=None,
    market_reader=None,
) -> APIRouter:
    """Create the Transactions Center router using shared app dependencies."""
    router = APIRouter()

    @router.get("/static/js/player-projections.js", include_in_schema=False)
    async def player_projection_script() -> Response:
        source = Path(__file__).resolve().parents[1] / "static/js/player-projections.js"
        return Response(source.read_text(encoding="utf-8"), media_type="text/javascript", headers={"Cache-Control": "no-cache"})


    @router.get("/transactions", response_class=HTMLResponse)
    async def transactions_page(
        team: str = "",
        owner: str = "",
        transaction_type: str = Query("", alias="type"),
        player: str = "",
        draft_pick: str = "",
        date_from: str = "",
        date_to: str = "",
        search: str = Query("", alias="q"),
        scope: str = "current_activity",
        season: str | None = None,
        week: str | None = None,
        status: str = "",
        sort: str = "date",
        direction: str = "desc",
        page_number: int = Query(1, alias="page", ge=1),
        per_page: int = Query(25),
        refresh: str = "",
    ) -> HTMLResponse:
        await ensure_fresh()
        data = require_data()
        def optional_number(value, field, minimum, maximum=None):
            if value is None or not value.strip():
                return None
            if not value.isdigit() or int(value) < minimum or (maximum is not None and int(value) > maximum):
                raise HTTPException(422, f'Invalid {field} filter')
            return int(value)
        season = optional_number(season, 'season', 1900)
        week = optional_number(week, 'week', 0, 18)
        filters = _filters(**locals())
        filters.update({"scope": scope, "season": season, "week": week, "status": status})
        view = transaction_center(data, filters)
        filters["page"] = view["page"] if scope == 'current_activity' else page_number
        filters["per_page"] = view["per_page"]
        summary = view["summary"]

        team_options = _option("", "All teams", team) + "".join(
            _option(str(item["roster_id"]), str(item["team_name"]), team)
            for item in view["teams"]
        )
        owner_options = _option("", "All owners", owner) + "".join(
            _option(value, value, owner) for value in view["owners"]
        )
        type_options = _option("", "All transaction types", transaction_type) + "".join(
            _option(value, value.replace("_", " ").title(), transaction_type)
            for value in sorted(set(view["transaction_types"]) | {'trade', 'waiver', 'free_agent', 'commissioner'})
        )
        pick_options = "".join(
            _option(value, label, draft_pick)
            for value, label in (("", "Any draft-pick state"), ("yes", "Includes a draft pick"), ("no", "No draft picks"))
        )
        page_options = "".join(
            _option(str(value), f"{value} per page", view["per_page"])
            for value in (10, 25, 50)
        )
        scope_options = "".join(
            _option(value, label, scope) for value, label in (
                ("current_activity", "Current activity"),
                ("current_season", "Current season"),
                ("all_history", "All league history"),
            )
        )
        refresh_query = _query(filters)
        refresh_alert = ""
        if refresh == "success":
            refresh_alert = '<div class="tx-alert good">Transactions refreshed successfully.</div>'
        elif refresh == "error":
            message = synchronization_warning(state, transactions=True)
            refresh_alert = f'<div class="tx-alert bad"><b>Refresh failed:</b> {escape(str(message))}</div>'

        stats = "".join(
            f'<div class="tx-stat"><span>{escape(label)}</span><b>{escape(str(value))}</b>{f"<small>{escape(note)}</small>" if note else ""}</div>'
            for label, value, note in (
                ("Completed Trades", summary["trades"], ""),
                ("Completed Waiver Claims", summary["waivers"], "Failed, pending, cancelled and unknown attempts are separate"),
                ("Completed Adds", summary["adds"], ""),
                ("Completed Drops", summary["drops"], ""),
                ("Waiver Attempts", sum(summary.get("waiver_attempts", {}).values()),
                    ' · '.join(f'{status}: {count}' for status, count in summary.get('waiver_attempts', {}).items())),
                ("Unqualified Records", summary.get("unqualified_records", 0),
                    f'{summary.get("conflicting_identities", 0)} conflicting transaction identities withheld'),
                ("Most Active Team", summary["most_active_team"], f'{summary["most_active_count"]} transactions'),
                ("Most Recent Transaction", summary["most_recent"], ""),
            )
        )
        selected_league = str((data.get("league") or {}).get("league_id") or LEAGUE_ID)
        model = historical_graph(canonical_history_store, selected_league, data)
        archive = archive_view(model, data, filters)
        if scope != 'current_activity':
            owner_options = _option('', 'All season-observed managers', owner) + ''.join(
                _option(value, value, owner) for value in archive['owners'])
        archive_rows = "".join(_historical_archive_row(row) for row in archive['rows'])
        archive_table_body = archive_rows or '<tr><td colspan="6">No archived transactions match these filters.</td></tr>'
        from src.ui.trade_timeline import render_source_coverage
        coverage = canonical_history_store.source_coverage(selected_league) if scope != 'current_activity' and hasattr(canonical_history_store, 'source_coverage') else {}
        selected_season = season
        if selected_season is None and scope == 'current_season':
            active_season = str((data.get('league') or {}).get('season') or '')
            selected_season = int(active_season) if active_season.isdecimal() else None
        period_note = _archive_period_note(coverage, selected_season, week)
        archive_panel = (f'<section class="card"><h2>Historical Archive</h2><p>{archive["total_filtered"]} archived transactions match this scope. Source: retained Sleeper observations.</p>{period_note}<p>{escape(archive["qualification"])}</p><p>Archive page {archive["page"]} of {archive["page_count"]} · {len(archive["rows"])} shown · {archive["per_page"]} per page. Only acquired source periods are included.</p><div class="ds-table-wrap" tabindex="0" role="region" aria-label="Historical transactions"><table class="tx-archive-table"><thead><tr><th>Season</th><th>Timestamp</th><th>Type</th><th>Status</th><th>Consideration</th><th>Details</th></tr></thead><tbody>{archive_table_body}</tbody></table></div>{_pagination({**archive, "transactions": archive["rows"]}, filters)}{render_source_coverage(coverage)}</section>') if scope != 'current_activity' else ''
        activity = _transactions_table(view, filters) + _pagination(view, filters) if scope == 'current_activity' else ''
        scopes = {"all_history": "All league history", "current_season": "Current season",
                  "current_activity": "Current-week activity"}
        selected_team_name = next((row["team_name"] for row in view["teams"]
                                   if str(row["roster_id"]) == str(team)), team)
        active_filters = [scopes.get(scope, scope)]
        for label, value in (("Type", transaction_type.replace("_", " ").title()), ("Status", "Completed" if status == "complete" else status),
                             ("Team", selected_team_name), ("Manager", owner), ("Player", player),
                             ("Draft pick", draft_pick), ("From", date_from), ("To", date_to),
                             ("Search", search), ("Season", season), ("Week", week)):
            if value not in (None, ""):
                active_filters.append(f"{label}: {value}")
        from src.ui.collection import section_links
        quick = section_links("Activity periods", [(label, "/transactions?" + _query(filters, scope=value, page=1))
                                                  for value, label in scopes.items()])
        summary_html = "".join(f"<li>{escape(item)}</li>" for item in active_filters)
        body = f"""
{TRANSACTIONS_CSS}
{quick}
{refresh_alert}
<ul class="tx-active-filters" aria-label="Active transaction filters">{summary_html}</ul>
<details class="card tx-disclosure"><summary>Search and filters</summary>
<form method="get" action="/transactions">
  <div class="tx-filters">
    <div class="tx-field"><label for="team">Team</label><select id="team" name="team">{team_options}</select></div>
    <div class="tx-field"><label for="owner">Owner</label><select id="owner" name="owner">{owner_options}</select></div>
    <div class="tx-field"><label for="type">Transaction type</label><select id="type" name="type">{type_options}</select></div>
    <div class="tx-field"><label for="player">Player</label><input id="player" name="player" value="{escape(player)}" placeholder="Player name"></div>
    <div class="tx-field"><label for="draft_pick">Draft pick</label><select id="draft_pick" name="draft_pick">{pick_options}</select></div>
    <div class="tx-field"><label for="date_from">From date</label><input id="date_from" type="date" name="date_from" value="{escape(date_from)}"></div>
    <div class="tx-field"><label for="date_to">To date</label><input id="date_to" type="date" name="date_to" value="{escape(date_to)}"></div>
    <div class="tx-field"><label for="q">Search</label><input id="q" name="q" value="{escape(search)}" placeholder="Team, owner, player, or draft pick"></div>
    <div class="tx-field"><label for="per_page">Page size</label><select id="per_page" name="per_page">{page_options}</select></div>
    <div class="tx-field"><label for="scope">History scope</label><select id="scope" name="scope">{scope_options}</select></div>
    <div class="tx-field"><label for="season">Season</label><input id="season" type="number" name="season" value="{escape(str(season or ""))}" min="2021"></div>
    <div class="tx-field"><label for="week">Week</label><input id="week" type="number" name="week" value="{escape(str(week if week is not None else ""))}" min="0" max="18"><small>Week 0 includes offseason transactions.</small></div>
    <div class="tx-field"><label for="status">Status</label><select id="status" name="status">{_option("", "All statuses", status)}{_option("complete", "Completed", status)}{_option("failed", "Failed", status)}{_option("pending", "Pending", status)}</select></div>
    <input type="hidden" name="sort" value="{escape(sort)}"><input type="hidden" name="direction" value="{escape(direction)}">
    <div class="tx-filter-actions"><button type="submit">Apply filters</button><a class="tx-reset" href="/transactions">Reset</a></div>
  </div>
</form></details>
{activity}
{archive_panel}
<details class="card tx-disclosure"><summary>Current-week activity counts</summary>
<p>Counts from the current cached activity window. Historical results above have their own scope and counts.</p>
<section class="tx-stats">{stats}</section>
<div class="tx-actions">
  <form method="post" action="/transactions/refresh{f'?{escape(refresh_query)}' if refresh_query else ''}"><button class="tx-refresh" type="submit">Refresh Transactions</button></form>
  <div class="tx-refresh-meta">Last successful refresh<br><b>{escape(_format_refresh_time(state.get('transactions_last_sync')))}</b></div>
</div></details>
"""
        return page("Transactions Center", body)

    @router.post("/transactions/refresh")
    async def transactions_refresh(request: Request) -> RedirectResponse:
        await ensure_fresh()
        success = await refresh_transactions()
        parameters = [
            (key, value)
            for key, value in parse_qsl(request.url.query, keep_blank_values=False)
            if key != "refresh"
        ]
        parameters.append(("refresh", "success" if success else "error"))
        return RedirectResponse(
            url="/transactions?" + urlencode(parameters), status_code=303
        )

    def team_origin(data, from_team, from_section):
        if from_team is None or not any(t.get('roster_id') == from_team for t in data.get('teams') or []):
            return {}
        return {'from_team': from_team, 'from_section': from_section if from_section in {'full-roster', 'my-team-advanced', 'my-team-submitted'} else 'full-roster'}

    @router.get("/players/{player_id}/projections", response_class=HTMLResponse)
    async def player_week_projection(player_id: str, front_office: int | None = None,
                                     week: int | None = Query(default=None, ge=1, le=18),
                                     from_team: int | None = Query(default=None, ge=1),
                                     from_section: str = Query(default='full-roster', max_length=40)) -> HTMLResponse:
        await ensure_fresh()
        data = require_data()
        if player_id not in (data.get('players') or {}):
            raise HTTPException(404, 'Player not found')
        active = current_league_context()
        view = await asyncio.to_thread(player_projection_view, data, player_id,
            active.projection if active else projection_service, week)
        view['navigation_context'] = team_origin(data, from_team, from_section)
        return HTMLResponse(player_projection_panel(view, front_office))

    @router.get("/players/{player_id}", response_class=HTMLResponse)
    async def player_page(request: Request, player_id: str, front_office: int | None = None,
                          week: int | None = Query(default=None, ge=1, le=18),
                          matchup: str | None = Query(default=None, max_length=80),
                          from_team: int | None = Query(default=None, ge=1),
                          from_section: str = Query(default='full-roster', max_length=40),
                          from_trade: str | None = Query(default=None, max_length=100),
                          from_market: str | None = Query(default=None, max_length=1600),
                          from_decisions: str | None = Query(default=None, max_length=460),
                          market_league: str | None = Query(default=None, max_length=100),
                          comparison_league: str = Query(default='', max_length=100),
                          compare: str = Query(default='', max_length=80),
                          find: str = Query(default='', max_length=80)) -> HTMLResponse:
        await ensure_fresh()
        data = require_data()
        player = (data.get("players") or {}).get(player_id)
        if not player:
            raise HTTPException(404, "Player not found")
        active = current_league_context()
        from services.player_comparison import player_matches, player_views
        from services.player_projection_view import player_projection_views
        from src.ui import player_studio
        origin = {key: value for key, value in request.query_params.items()
                  if key in {'front_office', 'from_team', 'from_section', 'from_market', 'from_trade',
                             'from_decisions', 'market_league', 'week', 'matchup'}}
        league_id = str(data["league"].get("league_id") or "")
        if comparison_league and comparison_league != league_id:
            raise HTTPException(409, "The league changed. Reopen this player in the current league.")
        origin['comparison_league'] = league_id
        other = compare if compare and compare != player_id and compare in data["players"] else None
        if compare and not other:
            matches = await asyncio.to_thread(player_matches, data, player_id, find)
            name = player.get("full_name") or " ".join(
                value for value in (player.get("first_name"), player.get("last_name")) if value
            ) or player_id
            return page("Compare players", player_studio.selector(player_id, name, origin, find, matches))
        ids = [player_id, other] if other else [player_id]
        projections = await asyncio.to_thread(player_projection_views, data, ids,
            active.projection if active else projection_service, week)
        projection_view = projections[player_id]
        projection_view['navigation_context'] = team_origin(data, from_team, from_section)
        weekly_panel = player_projection_panel(projection_view, front_office)
        try:
            report, selected_team, teams = build_player_dossier(data, player_id, front_office)
            reports = {player_id: report}
            if other:
                reports[other] = build_player_dossier(data, other, selected_team.get("roster_id"))[0]
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        studio = await asyncio.to_thread(player_views, data, reports, projections, store, market_reader)
        if compare:
            origin['week'] = projection_view['week']
            return page("Compare players", player_studio.comparison(studio, origin))
        ownership = PlayerOwnershipIndex(data).resolve(player_id, int(selected_team.get("roster_id") or 0))
        view = transaction_center(
            data,
            {
                "player": player_id,
                "sort": "date",
                "direction": "desc",
                "page": 1,
                "per_page": 50,
            },
        )
        name = player.get("full_name") or " ".join(
            value for value in (player.get("first_name"), player.get("last_name")) if value
        ) or player_id
        live = data_platform.player_report(player_id, data, market_fact=report.market_fact,
            projection_service=active.projection if active else projection_service)
        # Reuse the same selected-week/scoring/generation as the numeric panel.
        projection_availability = (
            f"Available · Sleeper week {projection_view['week']} · {projection_view['display']} points"
            if projection_view['value'] is not None else projection_view['reason']
        )
        selected_league = str((data.get("league") or {}).get("league_id") or LEAGUE_ID)
        history_graph = historical_graph(canonical_history_store, selected_league, data)
        history = history_graph.player_dossier(player_id)
        from components.decision_history import decision_link, decision_return
        decision = decision_link("Review decisions involving this player", league=selected_league, asset=player_id)
        decision_origin = decision_return(from_decisions, selected_league)
        decision_back = (f'<a class="back" href="{escape(decision_origin)}">← Back to Decision History</a>'
                         if decision_origin else '')
        history_league_name = escape(str((data.get("league") or {}).get("name") or "Active League"))
        consensus = live["consensus"]
        from services.asset_explanations import player_profile_explanation
        from src.ui.explanations import explanation_panel
        provider_values = "".join(
            f'<tr><td>{escape(str(row["provider"]))}</td><td>{escape(str(row["value"] if row["value"] is not None else row["availability"]))}</td><td>{escape(str(row["freshness"]))}</td><td>{escape(str(row["confidence"]))}%</td><td>{escape(str((live["provider_availability"].get(row["provider"]) or {}).get("reason", "Available")))}</td></tr>'
            for row in live["provider_values"]
        )
        normalized = live["normalized_player"]
        context = live["player_context"]
        metadata = context["metadata"]
        league_context = context["league"]
        from src.ui.player_dossier_text import availability_text
        reasons = {key: availability_text(key, value) for key, value in context["availability"].items()}
        from dataclasses import asdict
        from src.core.player_value_projection.canonical_production import prepared_production_context
        from src.ui.canonical_production import production_panel, production_summary
        from services.history import previous_season_player_scores
        previous = previous_season_player_scores(data, history_graph, player_id)
        profile_explanation = explanation_panel(player_profile_explanation(report, league_id=selected_league, previous=previous))
        canonical = data.get('canonical_player_production')
        production = (asdict(prepared_production_context(canonical, league_id=selected_league, player_id=player_id, data=data, previous=previous))
                      if canonical else None)
        if production_summary(production):
            reasons['production'] = production_summary(production)
        canonical_panel = production_panel(production, refresh_failed=bool(state.get('last_error')), previous=previous)
        from services.global_evidence import player_usage_evidence
        from src.ui.recent_workload import workload_panel
        usage = await asyncio.to_thread(player_usage_evidence, player_id, data, expected_league_id=selected_league)
        workload_html = workload_panel(usage)
        trends = []
        for label, field in (('adds', 'trending_adds'), ('drops', 'trending_drops')):
            count = league_context[field]
            trends.append(f'{count} {label}' if count is not None else f'{label.capitalize()} count not reported')
        trending_text = ' · '.join(trends)
        from src.ui.trading_ease import loaded_player_moves
        transaction_text = loaded_player_moves(league_context['transaction_feed'])
        if usage.get('games'):
            reasons['usage'] = 'See Recent workload for the saved game-by-game carries and targets.'
        from routes.player_opportunities import player_outlook
        from services.strategy_session import COOKIE
        opportunity = await asyncio.to_thread(player_outlook, data, player_id, request.cookies.get(COOKIE), store)
        fantasycalc = live["provider_details"].get("FantasyCalc") or {}
        trend_value = fantasycalc.get("trend_30_day")
        trend_label = f"{trend_value:+}" if isinstance(trend_value, (int, float)) else "No historical provider trend is available."
        consensus_value = consensus["value"] if consensus["value"] is not None else "No matching price recorded"
        attribution = " · ".join(
            f'<a href="{escape(str(item["url"]))}" target="_blank" rel="noopener">{escape(str(item["label"]))}</a>'
            for item in live["attribution"].values()
        ) or "No external provider data was used."
        depth_role = metadata.get("depth_chart_role") if metadata.get("depth_chart_role") is not None else reasons["depth_chart_role"]
        bye_week = metadata.get("bye_week") if metadata.get("bye_week") is not None else reasons["bye_week"]
        live_panel = f'''<details class="card cx-evidence"><summary>Market and player sources</summary><h2>Live Data &amp; Market</h2>
<div class="grid"><div><div class="muted">{escape(consensus["evidence_state"])} · 0–1000</div><div class="stat">{escape(str(consensus_value))}</div><p>Evidence confidence {consensus["confidence"]}/100 · Agreement {str(consensus["agreement"]) + "/100" if consensus["agreement"] is not None else "Not enough comparable sources to check agreement"}</p>{market_fact_html(live["market_fact"])}<p>FantasyCalc raw-price 30-day change (provider units): {escape(str(trend_label))}</p><p><a href="/market?{escape(urlencode({'selected': 'player:' + player_id}))}">Observed Market history</a> · Dated comparisons; separate from the provider's raw-price change.</p></div>
<div><div class="muted">Player Context</div><p><b>{escape(str(normalized["position"]))}</b> · {escape(str(normalized["nfl_team"]))} · {escape(human_status(normalized["status"]))}</p><p>Age: {escape(available(metadata.get("age"), reason="Age is not supplied by the current source."))}</p><p>Depth chart: {escape(str(depth_role))} · Bye: {escape(str(bye_week))}</p></div></div>
<div class="ds-table-wrap" tabindex="0" role="region" aria-label="Provider value evidence"><table><thead><tr><th>Provider</th><th>Raw provider value / State</th><th>Freshness</th><th>Confidence</th><th>Availability reason</th></tr></thead><tbody>{provider_values}</tbody></table></div>
<h3>League Context</h3><div class="grid"><div><b>Trending</b><p>{escape(trending_text)} (Sleeper, last saved trending list)</p></div><div><b>Ownership</b><p class="player-ownership-label">{escape(ownership["label"])}</p></div><div><b>Loaded transactions</b><p>{escape(transaction_text)}</p></div></div>
<h3>Data Availability</h3><ul><li><b>ADP:</b> {escape(str(reasons["adp"]))}</li><li><b>Current projections:</b> {escape(str(projection_availability))}</li><li><b>Production:</b> {escape(str(reasons["production"]))}</li><li><b>Usage:</b> {escape(str(reasons["usage"]))}</li></ul>
<p class="muted">Sources: {attribution} · Sleeper player, league, transaction, and trending metadata.</p></details>'''
        cards = "".join(
            '<div class="card">'
            f'<div class="muted">{readable_time(transaction["timestamp"])}</div>'
            f'<h3>{escape(transaction["type_label"])}</h3>'
            f'<div class="tx-assets">{"".join(_asset_html(asset) for asset in transaction["assets"] if asset.get("player_id") == player_id)}</div>'
            "</div>"
            for transaction in view["transactions"]
        ) or '<div class="card muted">No moves for this player in the weeks available here. Other weeks may be missing.</div>'
        season_history = "".join(
            f'<tr><td>{row["season"]}</td><td>{escape(human_status(row["status"]))}</td><td>{escape(str(row["games_observed"]))}</td><td>{escape(str(row["starts"]))}</td><td>{escape(str(row["bench_appearances"]))}</td><td>{row.get("unknown_role_appearances", 0)}</td><td>{escape(available(row["fantasy_points"], reason="No verified production"))}</td><td>{escape(available(row["overall_rank"], reason="Not ranked"))}</td><td>{escape(available(row["positional_rank"], reason="Not ranked"))}</td><td>{escape(str(row["completeness_percentage"]))}%</td></tr>'
            for row in history["season_summaries"]
        ) or '<tr><td colspan="10">No supported annual observations are available.</td></tr>'
        from src.ui.trade_timeline import render_ownership_events
        original = validated_trade_origin(history_graph, from_trade)
        origin_query = '?from_trade=' + quote(original['transaction_id'], safe='') if original else ''
        ownership_history = render_ownership_events(history['ownership_timeline'], graph=history_graph, from_trade=original['transaction_id'] if original else None) or f'<li>No verified {history_league_name} ownership event is available.</li>'
        origin = history["league_origin"]
        origin_label = ('Draft selection not confirmed in saved history'
                        if origin.get('event_type') == 'waiver_or_free_agency_or_unavailable'
                        else human_status(origin.get('event_type'), fallback='League origin not recorded'))
        current_observation = history.get('current_owner_observation') or {}
        observed_at = current_observation.get('as_of')
        observed_date = escape(readable_time(observed_at))
        if observed_at:
            observed_date = f'<time datetime="{escape(str(observed_at))}">{observed_date}</time>'
        current_observation_html = ('<p class="historical-current-owner" style="overflow-wrap:anywhere;min-width:0">Current owner observed: '
            + escape(str(current_observation.get('current_observed_owner_name') or 'Franchise name not recorded')) + ' · as of '
            + observed_date
            + ' · DTOS Sleeper retrieval/sync observation, not acquisition or ownership-change time. Missing intervals do not establish uninterrupted ownership.</p>')
        historical_panel = f'''<details class="card cx-evidence" id="player-career-history"><summary>{history_league_name} Career History</summary><h2>Recorded seasons and ownership</h2><p><b>League origin:</b> {escape(origin_label)}</p><p><a href="/history/player/{escape(player_id)}{origin_query}">Open observed historical performance</a></p><p>Weeks with no recorded points are marked separately from a score of zero. An unknown lineup role does not establish that the player was on the bench.</p>
<h3>Annual League History</h3><div class="ds-table-wrap" tabindex="0" role="region" aria-label="Observed season production"><table><thead><tr><th>Season</th><th>Status</th><th>Scored observations</th><th>Known starts</th><th>Explicit bench</th><th>Unknown role</th><th>Observed points</th><th>Sample overall rank</th><th>Sample position rank</th><th>Scored-week coverage</th></tr></thead><tbody>{season_history}</tbody></table></div>
<h3>Ownership Timeline</h3>{decision}{current_observation_html}<ul>{ownership_history}</ul><p class="muted">Failed transactions remain behavioral evidence and never modify ownership. Missing weeks are not converted to zero. Current values are never backdated.</p></details>'''
        trade_return = f'<a class="back" href="/trades/history/{quote(original["transaction_id"], safe="")}">← Back to original trade timeline</a>' if original else ''
        matchup_return = ''
        section = from_section if from_section in {'full-roster', 'my-team-advanced', 'my-team-submitted'} else 'full-roster'
        team_return = (f'<a class="back" href="/teams/{from_team}#{section}">← Back to My Team {"intelligence" if section == "my-team-advanced" else "lineup" if section == "my-team-submitted" else "roster"}</a>'
                       if from_team is not None and any(t.get('roster_id') == from_team for t in data.get('teams') or []) else '')
        if week is not None and matchup and (matchup.isdecimal() or (matchup.startswith('unassigned-') and matchup[11:].isdecimal())):
            matchup_return = f'<link rel="stylesheet" href="/static/css/matchups.css"><a class="back matchup-return" href="/matchups/{escape(matchup)}?week={week}">← Back to Week {week} matchup</a>'
        from services.market_navigation import market_return
        market_origin = market_return(from_market, market_league, (data.get("league") or {}).get("league_id"))
        market_back = f'<a class="back" href="{escape(market_origin)}">← Back to Market results</a>' if market_origin else ''
        sections = [("Projections", "#player-weekly-projections")]
        if canonical_panel:
            sections.append(("Results", "#player-results"))
        if workload_html:
            sections.append(("Workload", "#recent-workload-title"))
        sections.extend((("History", "#player-career-history"), ("Evidence", "#player-value-evidence")))
        from src.platform.account_context import current_account

        viewer = current_account()
        space_link = ''
        if viewer and viewer.membership and viewer.membership.league_id == selected_league:
            if ownership.get('state') == 'FREE_AGENT':
                space_link = ('<a class="btn" href="/front-offices/roster-space?' +
                              escape(urlencode({'add_player': player_id})) + '">Preview adding this player</a>')
            elif (ownership.get('owner') or {}).get('roster_id') == viewer.membership.roster_id:
                space_link = '<a class="btn" href="/front-offices/roster-space">Plan roster space</a>'
        shortcuts = '<nav class="ds-actions player-section-links" aria-label="Player sections">' + ''.join(
            f'<a class="ds-action" href="{href}">{label}</a>' for label, href in sections) + '</nav>'
        body = f"""
{TRANSACTIONS_CSS}
{decision_back or market_back or team_return or matchup_return or trade_return or '<a class="back" href="/transactions">← Back to Transactions Center</a>'}
{player_dossier(report, selected_team, teams, studio=studio[0], origin=origin, weekly_projection_html=weekly_panel, ownership=ownership, market_position=context.get('rostered_market_position'), global_market_rank=context.get('global_market_rank'), previous=previous, has_outlook=bool(opportunity), history=history)}
<p class="player-reported-status">Sleeper reported status: {escape(human_status(player.get("injury_status") or player.get("status"), fallback="Sleeper did not report a status"))}</p>
{shortcuts}{space_link}
{opportunity}
{f'<div id="player-results">{canonical_panel}</div>' if canonical_panel else ''}
{workload_html}
<details class="cx-evidence"><summary>Player assessment explanation</summary>{profile_explanation}</details>
{live_panel}
{historical_panel}
<details class="cx-evidence"><summary>Recent Transactions</summary><div class="grid">{cards}</div></details>
"""
        return page(f"{name} — Player Intelligence", body)

    return router
