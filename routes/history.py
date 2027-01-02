"""Minimal, honest historical league and player views."""
from __future__ import annotations

import asyncio
from html import escape
from typing import Callable

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from src.ui.collection import record_heading, section_links, portrait, crest
from src.ui.customer_experience import readable_time
from src.ui.season_history import season_history_summary, season_draft_selections, season_postseason_results
from src.ui.intelligence_presentation import human_status, historical_availability

from services.history import (
    data_quality,
    history_records,
    import_completeness,
    import_status,
    player_career,
    provider_coverage,
    season_archive,
    season_archive_section,
    season_archive_summary,
    prepared_season_sections,
    season_index,
)

PageRenderer = Callable[[str, str], HTMLResponse]


def _player_season_card(season: str, summary: dict) -> str:
    from src.core.player_value_projection.sleeper_actuals import actual_display
    coverage = (f'{summary["scored_observation_count"]} of {summary["observation_count"]} '
                'retained observations with scores.')
    if summary.get('availability') == 'incompatible':
        production = '<p>The retained observations use different scoring rules or source leagues. The average and total are withheld.</p>'
    elif summary.get('season_total') is None:
        reason = ('The retained scoring rules could not be verified.'
                  if 'unavailable_or_incompatible' in summary.get('source_reasons', ()) else
                  'No verified individual Sleeper scores are recorded in this sample.')
        production = '<p>' + escape(reason) + '</p>'
    else:
        def metric(name):
            value = summary.get(name)
            return escape(str(value)) if value is not None else 'Not established from this sample'
        value = summary.get('points_per_observation')
        average = (f'{actual_display(value)} fantasy points per recorded score' if value is not None
                   else 'Average withheld because some observations have no verified score')
        production = (
            f'<p><b>{actual_display(summary["season_total"])}</b> observed points · {average}</p>'
            f'<p>Retained historical analysis: floor {metric("floor")} · ceiling {metric("ceiling")} · Consistency {metric("consistency_score")}. Score observations do not establish games played or complete season acquisition; historical grades are not revalidated here.</p>'
        )
    return (f'<article class="card"><h3>{escape(str(season))}</h3>{production}<p>{coverage} '
            'These scores use the retained season’s own rules. Missing weeks do not count toward the average. '
            'The sample subtotal does not establish a complete season total.</p></article>')


def create_history_router(
    *, league_id: str, page: PageRenderer,
    league_resolver: Callable[[], str] | None = None,
    require_data: Callable[[], dict] | None = None,
) -> APIRouter:
    router = APIRouter(tags=["history"])

    def selected_league() -> str:
        return league_resolver() if league_resolver else league_id

    def current_sections(selected, season):
        if require_data is None:
            return {}
        try:
            data = require_data()
        except HTTPException as exc:
            if exc.status_code != 503:
                raise
            return {}
        return prepared_season_sections(data, selected, season)

    def active_archive(selected, season):
        archive = season_archive(selected, season)
        current = current_sections(selected, season)
        if current:
            archive.update(season_status=current['season_status'], state='current', display_status='In progress')
            if current['league_name']:
                archive['league_name'] = current['league_name']
            if current['standings']:
                archive.update(current['standings'])
                archive['availability']['standings'] = True
                archive['counts']['standings'] = len(archive['standings'])
            if current['brackets']:
                archive['playoffs'].update(brackets=current['brackets'], rounds=current['rounds'],
                                          through_week=current['through_week'], names=current['names'])
        return archive

    def trade_context(identity):
        from services.asset_intelligence import validated_trade_origin
        from src.core.historical_memory.read_model import historical_graph
        from services.history import historical_store
        data = require_data() if require_data else {'league': {'league_id': selected_league()}}
        model = historical_graph(historical_store, selected_league(), data)
        return model, validated_trade_origin(model, identity)

    @router.get("/history", response_class=HTMLResponse)
    async def league_history_page() -> HTMLResponse:
        selected = selected_league()
        seasons = history_records(selected, "league_season", limit=20, allow_partial=True)
        standings = history_records(selected, "season_standing", limit=100, allow_partial=True)
        quality = data_quality(selected)
        status = import_status(selected)
        initial_import = import_completeness(selected)
        providers = provider_coverage()
        latest_job = status["jobs"][0] if status["jobs"] else {}
        progress = status["canonical_history_progress"]
        completed_seasons = ", ".join(map(str, progress["completed_seasons"])) or "None yet"
        pending_seasons = ", ".join(map(str, progress["pending_seasons"])) or "None"
        percentage = (
            f" ({progress['percentage']}%)"
            if progress["percentage"] is not None else ""
        )
        pending_detail = (
            f'<p><b>Historical import pending:</b> {escape(pending_seasons)} — '
            f'{escape(str(progress["pending_reason"]))}</p>'
            if progress["pending_seasons"] else ""
        )
        def archive_cards() -> str:
            cards = []
            for row in seasons["records"]:
                year = int(row["season"])
                summary = season_archive_summary(selected, year)
                current = current_sections(selected, year)
                if current.get('standings'):
                    summary.update(display_status='In progress',
                                   standings_week=current['standings']['standings_week'], prepared=True)
                coverage = []
                if summary["standings_week"]:
                    coverage.append(f'Standings through Week {summary["standings_week"]}')
                if summary["weeks"]:
                    coverage.append(f'{summary["matchups"]} recorded matchups across {summary["weeks"]} weeks')
                if summary["transactions"]:
                    coverage.append(f'{summary["transactions"]} recorded transactions')
                if not coverage:
                    coverage.append("Prepared records do not establish a standings week, results, or transaction totals" if summary["prepared"]
                                    else "No prepared standings, results or transactions")
                name = escape(str(row["payload"].get("league_name") or "Sleeper League"))
                cards.append(f'<a class="card season-card" href="/history/{year}"><span class="ds-eyebrow">Season archive</span>'
                             f'<h3>{year}</h3><p>{name}</p><p><b>{escape(summary["display_status"])}</b></p>'
                             f'<p class="muted">{escape(" · ".join(coverage))}</p><span class="season-action">Explore season →</span></a>')
            return "".join(cards)

        season_cards = await asyncio.to_thread(archive_cards)
        archive_summary = ('Season cards show prepared records. Missing weeks may still be awaiting evidence.'
                           if season_cards else historical_availability(progress) + '.')
        season_cards = season_cards or '<article class="card"><p class="muted">No season records are prepared.</p></article>'
        browse = section_links("Browse history", (
            ("Completed trades", "/transactions?scope=all_history&type=trade&status=complete"),
            ("Find an asset", "/search"), ("Decisions", "/front-offices/decisions")))
        body = f"""
<h2>League History</h2>{browse}
<p class="muted">Explore past seasons, completed moves and the story of each franchise.</p>
<div class="summary-grid"><article class="metric"><b>{seasons['count']}</b><span>Seasons</span></article><article class="metric"><b>{standings['count']}</b><span>Recorded team seasons</span></article><article class="metric"><b>{quality['blocking_count']}</b><span>Coverage gaps to review</span></article><article class="metric"><b>{escape(human_status(progress['status']))}</b><span>Archive preparation</span></article></div>
<p class="history-evidence-summary">{escape(archive_summary)}</p>
<h3>Choose a season</h3><div class="season-track">{season_cards}</div>
<details class="card technical-details"><summary>How much history is recorded?</summary><p><b>Archive status</b> · {escape(progress['display_status'])}</p><p>{progress['completed_steps']} of {progress['total_steps']} seasons checked{percentage}.</p><p><b>First archive import</b> · {escape(human_status(initial_import.get('status')))}</p><p><b>Completed seasons</b> · {escape(completed_seasons)}</p>{pending_detail}<p>Sources checked · {escape(', '.join(item['name'] for item in providers['providers'])) or 'No sources recorded yet'}.</p><p>Last recorded progress · {escape(readable_time(latest_job.get('last_progress_at')))}.</p></details>
<p><a class="btn" href="/search">Find a player or pick in history</a></p>
<details class="cx-evidence"><summary>Download historical evidence</summary><p><a class="btn" href="/api/crawl/history" download="dtos-league-history.json">Download league history</a> <a class="btn" href="/api/history/coverage" download="dtos-history-coverage.json">Download source coverage</a></p></details>
"""
        body = '<style>.history-page{min-width:0;overflow-wrap:anywhere}.history-page .card,.history-page .grid>*{min-width:0}.history-page code{white-space:normal;overflow-wrap:anywhere}.history-page .grid{grid-template-columns:repeat(auto-fit,minmax(min(260px,100%),1fr))}</style><div class="history-page">' + body + '</div>'
        return page("League History", body)

    @router.get("/api/history/seasons")
    async def history_season_index() -> dict:
        return season_index(selected_league())

    @router.get("/api/history/seasons/{season}")
    async def history_season_api(season: int) -> dict:
        archive = await asyncio.to_thread(active_archive, selected_league(), season)
        if (not archive["standings"] and not archive["weeks"] and not any(archive["availability"].values())
                and archive.get("season_status") not in {"in_season", "post_season", "complete"}):
            raise HTTPException(404, "No historical season evidence is available.")
        return archive

    @router.get("/api/history/seasons/{season}/standings")
    async def history_season_standings(season: int) -> dict:
        section = await asyncio.to_thread(
            season_archive_section, selected_league(), season, "standings",
        )
        current = await asyncio.to_thread(current_sections, selected_league(), season)
        return {"season": season, **(current.get("standings") or section)}

    @router.get("/api/history/seasons/{season}/playoffs")
    async def history_season_playoffs(season: int) -> dict:
        section = await asyncio.to_thread(
            season_archive_section, selected_league(), season, "playoffs",
        )
        current = await asyncio.to_thread(current_sections, selected_league(), season)
        playoffs = {"result": section["result"], "brackets": section["brackets"]}
        if current.get('brackets'):
            playoffs.update(brackets=current['brackets'], rounds=current['rounds'], through_week=current['through_week'])
        return {"season": season, "playoffs": playoffs}

    @router.get("/api/history/seasons/{season}/weeks")
    async def history_season_weeks(season: int) -> dict:
        section = await asyncio.to_thread(
            season_archive_section, selected_league(), season, "weeks",
        )
        return {"season": season, "weeks": section["weeks"]}

    @router.get("/api/history/seasons/{season}/transactions")
    async def history_season_transactions(season: int) -> dict:
        section = await asyncio.to_thread(
            season_archive_section, selected_league(), season, "transactions",
        )
        return {"season": season, "transactions": section["records"]}

    @router.get("/api/history/seasons/{season}/draft")
    async def history_season_draft(season: int) -> dict:
        section = await asyncio.to_thread(
            season_archive_section, selected_league(), season, "draft",
        )
        return {"season": season, "draft": {
            "drafts": section["drafts"], "picks": section["picks"],
        }}

    @router.get("/api/history/seasons/{season}/leaders")
    async def history_season_leaders(season: int) -> dict:
        section = await asyncio.to_thread(
            season_archive_section, selected_league(), season, "leaders",
        )
        return {"season": season, "leaders": section["leaders"]}

    @router.get("/history/{season:int}", response_class=HTMLResponse)
    async def history_season_page(season: int) -> HTMLResponse:
        archive = await history_season_api(season)
        def rank_text(row):
            if row.get("rank") is not None:
                return f'#{row["rank"]}'
            placement = row.get("placement")
            return f'Tied {placement[0]}–{placement[1]}' if placement else "Rank not recorded"

        def franchise_cell(row):
            name = escape(row['team_name'])
            identity = row.get('franchise_id')
            return f'<a href="/history/team/{escape(str(identity))}">{name}</a>' if identity else name

        def record_text(row):
            wins, losses, ties = (row.get(key) for key in ('wins', 'losses', 'ties'))
            if wins is None or losses is None:
                parts = [f'{number} {label}' for number, label in ((wins, 'wins'), (losses, 'losses'), (ties, 'ties'))
                         if number is not None]
                return ' · '.join([*parts, 'Incomplete record'] if parts else ['Record not saved'])
            return f'{wins}-{losses}' if ties is None else f'{wins}-{losses}-{ties}'

        standing_heading = "Recorded standings"
        if archive.get("standings_week"):
            prefix = "Final recorded standings" if archive.get("season_status") == "complete" else "Standings"
            standing_heading = f'{prefix} through Week {archive["standings_week"]}'
        elif archive.get("season_status") == "complete":
            standing_heading = "Final recorded standings"
        standing_gap = archive.get("standings_reason")
        provisional = '<p>Provisional standings · final placements are pending.</p>' if archive.get('standings_provisional') else ''
        standing_note = f'<p class="muted">{escape(standing_gap)}</p>' if standing_gap else ""
        standings = "".join(
            "<tr>"
            f'<td><span class="podium-rank">{rank_text(row)}</span></td>'
            f'<td>{franchise_cell(row)}</td>'
            f'<td>{escape(row["gm_name"])}</td>'
            f'<td>{escape(record_text(row))}</td>'
            f'<td>{row.get("points_for") if row.get("points_for") is not None else "Points not recorded"}</td>'
            f'<td>{row.get("points_against") if row.get("points_against") is not None else "Points not recorded"}</td>'
            f'<td>{escape(str(row.get("postseason_finish") or "Playoff finish not recorded"))}</td></tr>'
            for row in archive["standings"]
        )
        weeks = "".join(
            f'<details><summary>Week {week["week"]} — {len(week["matchups"])} matchups</summary>'
            + "".join(
                "<p>" + " vs ".join(
                    f'{escape(team["team_name"])} {team.get("score") if team.get("score") is not None else "Score not recorded"}'
                    for team in matchup["teams"]
                ) + "</p>"
                for matchup in week["matchups"]
            ) + "</details>"
            for week in archive["weeks"]
        ) or '<p class="muted">No completed matchup scores are saved for this season.</p>'
        leaders = "".join(
            f'<li><a href="/history/player/{escape(row["player_id"])}">{escape(row["player_name"])}</a> — {escape(str(row.get("position") or "Unknown"))} — {row["fantasy_points"]}</li>'
            for row in archive["leaders"][:12]
        ) or '<li>Historical player scoring is unavailable.</li>'
        champion = archive.get("champion") or {}
        runner_up = archive.get("runner_up") or {}
        status_detail = ", ".join(
            name.replace("_", " ").title()
            for name, available in archive["availability"].items() if available
        ) or "No supported historical segments are available."
        standings_table = ('<div class="ds-table-wrap" role="region" aria-label="Season standings" tabindex="0"><table>'
                           '<thead><tr><th>Rank</th><th>Team</th><th>GM</th><th>Record</th><th>PF</th><th>PA</th><th>Postseason</th></tr></thead>'
                           f'<tbody>{standings}</tbody></table></div>') if standings else '<p>No standings are available for this season yet.</p>'
        standings_section = f'<section id="archive-table" class="card"><h3>{escape(standing_heading)}</h3><small>Regular-season placement is separate from the postseason result.</small>{provisional}{standing_note}{standings_table}</section>'
        active = archive.get('state') == 'current'
        podium = f"""<div class="season-podium"><article class="season-champion"><span class="identity-kicker">{season} Champion</span><h3 class="{'status-trophy' if champion.get('team_name') else ''}">{escape(str(champion.get('team_name') or 'Pending / unavailable'))}</h3></article><article class="season-runner-up"><span>Runner-up</span><b>{escape(str(runner_up.get('team_name') or 'Pending / unavailable'))}</b></article></div>"""
        achievements = season_history_summary(archive)
        browse = section_links("Season sections", (("Standings", "#archive-table"),
                               ("Weeks", "#archive-weeks"), ("Leaders", "#archive-leaders"), ("Draft", "#archive-draft")))
        body = f"""
<a class="back" href="/history">← History Index</a><h2>{season} Season Archive</h2>{browse}
<p><b>Status:</b> {escape(archive['display_status'])}</p><p class="muted">{escape(status_detail)}</p>
{standings_section if active else podium + achievements}
<p class="season-counts"><b>{archive['counts']['matchups']}</b> Recorded matchups across {len(archive["weeks"])} weeks · <b>{archive['counts']['transactions']}</b> Transactions</p>
{"" if active else standings_section}
<section id="archive-weeks" class="card"><h3>Weekly Results</h3>{weeks}</section>
{podium + achievements if active else ""}
<section id="archive-leaders" class="card"><h3>Season Leaders</h3><ol>{leaders}</ol></section>
<div class="grid"><article id="archive-draft" class="card"><h3>Draft</h3><p>{archive['counts']['draft_picks']} recorded selections. Coverage reflects selections retained from Sleeper.</p><details><summary>View recorded draft selections</summary>{season_draft_selections(archive)}</details><details class="cx-evidence"><summary>Draft source data</summary><a class="ds-action" href="/api/history/seasons/{season}/draft">Draft evidence (JSON)</a></details></article><article class="card"><h3>Transactions</h3><p>{archive['counts']['transactions']} recorded moves. Open source coverage for checked and missing periods.</p><a class="ds-action" href="/transactions?scope=all_history&season={season}&type=trade&status=complete">Explore completed trades</a><details><summary>Source transaction evidence</summary><a class="ds-action" href="/api/history/seasons/{season}/transactions">Transaction evidence (JSON)</a></details></article><article class="card"><h3>Postseason</h3><p>{'Verified results available.' if archive['availability']['playoffs'] else 'Published Sleeper bracket · final placements pending.' if archive['playoffs'].get('brackets') else 'Published bracket unavailable.'}</p><details><summary>View recorded playoff results</summary>{season_postseason_results(archive)}</details><details class="cx-evidence"><summary>Postseason source data</summary><a class="ds-action" href="/api/history/seasons/{season}/playoffs">Postseason evidence (JSON)</a></details></article></div>
"""
        from src.ui.trade_timeline import render_source_coverage
        from components.decision_history import decision_link
        return page(f"{season} Season Archive", decision_link("Review draft decisions", league=selected_league(),
                    seasons=season, kind="draft selection") + body
                    + render_source_coverage({'seasons': archive.get('source_coverage', [])}))

    @router.get("/history/player/{player_id}", response_class=HTMLResponse)
    async def player_history_page(player_id: str, from_trade: str | None = Query(default=None, max_length=100)) -> HTMLResponse:
        career = player_career(selected_league(), player_id)
        from services.asset_intelligence import contextual_player_url
        from urllib.parse import quote
        model, origin = trade_context(from_trade)
        facts = require_data() if require_data else {}
        if not career["weekly_record_count"] and player_id not in (facts.get('players') or {}):
            raise HTTPException(404, "No historical player observations are available.")
        name = model.player_identity(player_id)['display_label']
        return_link = (f'<a class="back" href="/trades/history/{quote(origin["transaction_id"], safe="")}">← Back to original trade timeline</a>' if origin else '')
        player_url = contextual_player_url(player_id, from_trade=origin['transaction_id'] if origin else None)
        seasons = "".join(
            _player_season_card(season, summary)
            for season, summary in career["seasons"].items()
        )
        return page(
            f"{name} — Historical Performance",
            f'{return_link}<a class="back" href="{escape(player_url)}">← Back to connected Player Dossier</a>{record_heading(name, "Historical Performance", icon=portrait(player_id), note="Current player identity · recorded seasons below")}<p class="muted">Observed season production is not a trade-benefit total. Weekly gaps are not connected or converted to zero.</p><div class="grid">{seasons or "<p>Historical scoring unavailable; no production total is inferred.</p>"}</div><div class="card"><h3>Usage</h3><p>{escape(career["usage"]["reason"])}</p></div>',
        )

    @router.get("/history/team/{franchise_id:path}", response_class=HTMLResponse)
    async def team_history_page(franchise_id: str, events_page: int = Query(1, ge=1), season: int | None = Query(None, ge=0, le=9999)) -> HTMLResponse:
        selected = selected_league()
        prefix = str(selected) + ':franchise:'
        if not franchise_id.startswith(prefix) or not franchise_id[len(prefix):].isdigit():
            raise HTTPException(404, 'No historical franchise observations are available.')
        from src.core.history_context.recovery import HistoricalRecoveryUnavailable
        try:
            snapshots = history_records(selected, "team_intelligence_snapshot", franchise_id=franchise_id, limit=100)
        except HistoricalRecoveryUnavailable:
            # Optional intelligence is not a prerequisite for displaying
            # directly observed franchise and season roster evidence.
            snapshots = {"count": 0, "records": []}
        identities = history_records(selected, "franchise_identity", franchise_id=franchise_id, limit=100, allow_partial=True)
        from services.franchise_timeline import franchise_timeline
        from src.core.historical_memory.read_model import historical_graph
        from services.history import historical_store
        from src.ui.franchise_timeline import render_franchise_timeline
        facts = require_data() if require_data else {'league': {'league_id': selected}}
        model = historical_graph(historical_store, selected, facts)
        roster_id = franchise_id.rsplit(':', 1)[-1]
        timeline_view = franchise_timeline(model, roster_id, page=events_page, season=season or None)
        if not snapshots["count"] and not identities["count"] and not timeline_view['total'] and not timeline_view['attempts_total']:
            # A newly connected team can exist before the first history import.
            # Preserve the 404 for absent, foreign and historical identities.
            if (season is None and events_page == 1
                    and str((facts.get('league') or {}).get('league_id')) == str(selected)
                    and any(str(t.get('roster_id')) == roster_id for t in facts.get('teams') or [])):
                return page('Franchise History',
                            '<section class="card"><h1>Franchise History</h1>'
                            '<p>No history is recorded yet for this team. Its current roster is still available.</p>'
                            f'<a class="ds-action" href="/teams/{roster_id}">Open team</a> '
                            '<a class="ds-action" href="/history">League History</a></section>')
            raise HTTPException(404, "No historical franchise observations are available.")
        names = "".join(
            f'<li>{row["season"]}: {escape(str(row["payload"].get("dtos_display_name")))}</li>'
            for row in identities["records"]
        )
        trajectory = "".join(
            f'<article class="card"><h3>{row["season"]} Week {row["week"]}</h3><p>{escape(str(row["payload"].get("current_window")))}</p></article>'
            for row in snapshots["records"]
        ) or '<article class="card"><p class="muted">No Team Intelligence snapshots exist for this historical roster state.</p></article>'
        from src.core.team_identity import canonical_team_name

        current_league = facts.get("league") or {}
        current = [row for row in facts.get("teams") or () if str(row.get("roster_id")) == roster_id]
        current_name = None
        if (str(current_league.get("league_id")) == str(selected) and len(current) == 1
                and (not season or str(season) == str(current_league.get("season")))):
            current_name = canonical_team_name(current[0])
        if not current_name or current_name == "Unassigned Franchise":
            current_name = next((str(row["payload"]["dtos_display_name"]) for row in identities["records"]
                                 if row["payload"].get("dtos_display_name")
                                 and (not season or row["season"] == season)), "Franchise")
        try:
            rosters = history_records(selected, "roster_snapshot", franchise_id=franchise_id, limit=100)
        except HistoricalRecoveryUnavailable:
            rosters = {"count": 0, "records": []}
        roster_cards = ''.join(
            f'<article class="card"><h3>{row["season"]} observed roster</h3><p>{len(row["payload"].get("players") or [])} players in the source season snapshot.</p><p class="muted">This is not a roster for every historical week. Weekly roster evidence is separate and may be unavailable.</p></article>'
            for row in rosters["records"]
        ) or '<p class="muted">Season roster snapshot unavailable; no weekly holdings are inferred.</p>'
        roster_id = franchise_id.rsplit(':', 1)[-1]
        trades_link = f'<a class="ds-action" href="/transactions?scope=all_history&type=trade&status=complete&team={roster_id}">Explore this franchise’s completed trades</a>' if roster_id.isdigit() else ''
        from components.manager_seasons import season_panel
        from components.decision_history import decision_link
        decision = decision_link(league=selected, roster=roster_id, seasons=season or None)
        prior = season if season and str(season) != str((facts.get("league") or {}).get("season")) else None
        outcomes = (season_panel(facts, roster_id, prior)
                    if str((facts.get("league") or {}).get("league_id")) == str(selected) and events_page == 1 else "")
        timeline = render_franchise_timeline(timeline_view)
        return page(f"{current_name} — Franchise History", f'{record_heading(current_name, "Franchise History", icon=crest(current_name), note=f"Season {season}" if season else "Managers shown by observed season")}<nav class="section-links" aria-label="Franchise records">{decision}{trades_link}</nav>{outcomes}{timeline}<details class="cx-evidence"><summary>Past managers, roster snapshots and retained assessments</summary><p>Managers are season observations; exact takeover dates remain unavailable.</p><ul>{names}</ul><h3>Observed season roster snapshots</h3><div class="grid">{roster_cards}</div><h3>Competitive Direction Over Time</h3><p>These saved assessments reflect the evidence at the time.</p><div class="grid">{trajectory}</div></details>')

    return router
