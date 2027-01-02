"""Manager-first Home and League presentation routes."""
from __future__ import annotations

from html import escape
from datetime import datetime, timedelta, timezone
import hmac
import json
from pathlib import Path
import sqlite3
import logging
from typing import Any, Awaitable, Callable, Hashable

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from services.team_headquarters import build_team_directory
from services.team_assessment_presentation import MODEL_NOTE
from services.transactions import normalize_transactions
from services.home_trade_news import recent_candidates, news_identity, build_news, capture_news_data
from src.ui.home_trade_opportunities import section as opportunity_section, CSS as OPPORTUNITY_CSS
from src.ui.home_trade_news import render_news, NEWS_CSS
from services.matchup_season import current_matchup_groups, season_week_view
from services.playoff_readiness import playoff_readiness
from services.season_performance import season_performance
from services.standings import standings_order
from src.ui.playoff_readiness import render_playoff_readiness
from src.ui.season_performance import season_panel
from src.ui.intelligence_presentation import league_is_preseason, record_evidence
from src.ui.badges import champion_badge, defending_champion, standing_badge, you_badge
from src.platform.account_context import current_account
from src.ui.render_cache import GenerationRenderCache
from src.ui.front_office_brief import CSS as BRIEF_CSS
from src.ui.customer_experience import readable_time
from src.ui.standings import render_standings
from src.ui import home_dashboard as hq
from src.ui.league_hub import league_heading, matchup_preview, matchup_week_control
from src.platform.league_context import current_league_context
from src.core.request_execution import run_manager_read
from src.platform.request_diagnostics import diagnosed, span

EnsureFresh = Callable[[], Awaitable[None]]
RequireData = Callable[[], dict[str, Any]]
PageRenderer = Callable[[str, str], HTMLResponse]
GenerationProvider = Callable[[], Hashable]


home_body_render_cache = GenerationRenderCache(
    "manager_home_body", max_entries=24, max_bytes=2_097_152,
)


trade_news_render_cache = GenerationRenderCache("home_trade_news", max_entries=24, max_bytes=2_097_152)

def _section(title: str, context: str, content: str) -> str:
    return f'<section class="ux-section"><div class="ux-section-head"><h2>{escape(title)}</h2><p>{escape(context)}</p></div>{content}</section>'


def _selected_team(data: dict[str, Any], roster_id: int | None) -> dict[str, Any] | None:
    teams = data.get("teams") or []
    if roster_id is not None:
        return next((team for team in teams if int(team.get("roster_id") or 0) == roster_id), None)
    return teams[0] if teams else None


def _team_selector(data: dict[str, Any], selected: dict[str, Any] | None) -> str:
    options = "".join(
        f'<option value="{int(team.get("roster_id") or 0)}" {"selected" if selected is team else ""}>{escape(str(team.get("team_name") or team.get("owner") or "Team"))}</option>'
        for team in data.get("teams") or []
    )
    if not options:
        return '<p class="muted">Your teams will appear when Sleeper roster data is ready.</p>'
    initial = int((selected or (data.get("teams") or [{}])[0]).get("roster_id") or 0)
    return f'''<details class="ds-home-detail"><summary>View another franchise</summary><form method="get" action="/teams/{initial}" class="card" onsubmit="this.action='/teams/'+this.elements.roster_id.value"><label for="front-office">Team to view</label><select id="front-office" name="roster_id">{options}</select><button class="btn" type="submit">View franchise</button></form><p class="muted">View another team without changing your Home or Trade workspace.</p><noscript><a href="/league">Open League to choose a franchise</a></noscript></details>'''


def create_home_router(
    *, ensure_fresh: EnsureFresh, require_data: RequireData, page: PageRenderer,
    generation_provider: GenerationProvider | None = None,
    review_store=None,
) -> APIRouter:
    """Create the manager briefing and league-wide hub."""
    router = APIRouter(tags=["manager-experience"])

    @router.get("/static/css/league_hub.css", include_in_schema=False)
    def league_styles() -> Response:
        css = Path(__file__).resolve().parents[1] / "static/css/league_hub.css"
        return Response(css.read_text(encoding="utf-8"), media_type="text/css", headers={"Cache-Control": "no-cache"})

    @router.get("/", response_class=HTMLResponse)
    async def home(front_office: int | None = Query(None)) -> HTMLResponse:
        with span('home_freshness'):
            await ensure_fresh()
        # Prepared evidence still performs synchronous reads, fingerprints and
        # single-flight cache waits. Keep those off the HTTP event loop while
        # propagating the authenticated account/league context to the worker.
        return await run_manager_read(lambda: render_home(front_office))

    def home_review(account, data, team, active, generation, now):
        from services import home_changes as review
        from services.attention_changes import instant
        from src.core.accounts import home_review as store
        from src.core.history_context.timestamps import canonical_utc_timestamp
        from src.core.intelligence.league_clock import saved_week

        scope = review.franchise_scope(data, account, team)
        if not scope or active is None or active.state.get('data') is not data:
            return None
        revision, prior = store.read(review_store(), account, scope)
        previous = prior['reviewed_at'] if prior else None
        observed = canonical_utc_timestamp(active.state.get('last_sync'))
        clock = instant(observed)
        in_season = (data.get('league') or {}).get('status') in {'in_season', 'post_season'}
        age_limit = timedelta(hours=36) if in_season else timedelta(days=7)
        preparation = active.state.get('preparation_state') or getattr(getattr(active, 'runtime', None), 'lifecycle', {}).get('preparation_state')
        if active.state.get('syncing') or preparation == 'waiting_for_capacity':
            return dict(previous=previous, message='Your league is updating. You can review changes after the update finishes.')
        if not clock or clock > now or now - clock > age_limit or active.state.get('last_error') or saved_week(data):
            return dict(previous=previous, message='Your league needs a fresh update before you can review changes. Your earlier review is still saved.')
        old = prior['evidence'] if prior else None
        watch, offers = review.preferences(review_store(), account)
        tracked = old.get('picks', ()) if old and old.get('season') == str((data.get('league') or {}).get('season')) else ()
        evidence = review.prepared_review(data, team, active.projection, observed, watch, offers, tracked, generation)
        items, limits = review.changes(data, team['roster_id'], old, evidence, evidence['targets'], account.franchise_goal, now)
        if limits == ['older']:
            return dict(previous=previous, message='This league update is older than your saved review. Update your league to compare again.')
        messages = {
            'first': 'Start with today’s league evidence. Future visits can compare changes against your saved review.',
            'season': 'Sleeper is showing a different season. Start a new comparison with this season’s evidence.',
        }
        message = messages.get(limits[0], None) if limits else None
        if not message and not items:
            message = 'No meaningful changes found in the evidence we could compare.'
        token = review.fingerprint([scope, revision, evidence, items, limits])
        form = {'league_id': account.membership.league_id, 'roster_id': str(team['roster_id']),
                'scope': scope, 'revision': revision, 'snapshot': token, 'csrf_token': account.csrf_token}
        return dict(previous=previous, items=items, message=message, form=form,
                    limitations=[] if limits in (['first'], ['season']) else limits,
                    evidence=review.reviewed_evidence(old, evidence) if old else evidence)

    @router.post('/api/home/review-changes')
    async def acknowledge_changes(request: Request) -> Response:
        from routes.accounts import _form, _safe_browser_post
        from src.core.accounts.home_review import ReviewConflict, save

        account = current_account()
        if not account or not account.membership or review_store is None:
            return Response(status_code=401, headers={'Cache-Control': 'no-store'})
        if not _safe_browser_post(request) or len(await request.body()) > 4096:
            return Response(status_code=422, headers={'Cache-Control': 'no-store'})
        posted = await _form(request)
        if not hmac.compare_digest(posted.get('csrf_token', '').encode(), account.csrf_token.encode()):
            return Response(status_code=403, headers={'Cache-Control': 'no-store'})
        if (posted.get('league_id'), posted.get('roster_id')) != (account.membership.league_id, str(account.membership.roster_id)):
            return Response(status_code=403, headers={'Cache-Control': 'no-store'})

        def acknowledge():
            data = require_data()
            team = _selected_team(data, account.membership.roster_id)
            generation = generation_provider() if generation_provider else id(data)
            now = datetime.now(timezone.utc)
            try:
                model = home_review(account, data, team, current_league_context(), generation, now)
                if not model or posted != model.get('form'):
                    raise ReviewConflict('Your league, evidence or earlier review changed. Open Home to see the current changes.')
                save(review_store(), account, posted['scope'], posted['revision'], model['evidence'], now=now)
            except (ReviewConflict, sqlite3.Error, PermissionError) as error:
                text = str(error) if isinstance(error, ReviewConflict) else 'Your review could not be saved. Your earlier comparison is still available.'
                response = page('Review not saved', f'<section class="card"><h2>Review not saved</h2><p>{escape(text)}</p><a href="/#home-what-changed">Return Home</a></section>')
                response.status_code = 409
                return response
            return RedirectResponse('/#home-what-changed', status_code=303, headers={'Cache-Control': 'no-store'})

        return await run_manager_read(acknowledge)

    @diagnosed('home_render')
    def render_home(front_office: int | None) -> HTMLResponse:
        data = require_data()
        retained_generation = (
            generation_provider() if generation_provider is not None
            else (str((data.get("league") or {}).get("league_id") or "default"), id(data))
        )
        generation = repr(retained_generation)
        directory = build_team_directory(data, prepared_only=True) if data.get('teams') else {}
        champion = defending_champion(data)
        account = current_account()
        viewer = account.membership.roster_id if account and account.membership else None
        front_office = front_office if front_office is not None else viewer
        owner_home = bool(viewer and front_office == viewer and account.membership
                          and str(account.membership.league_id) == str((data.get("league") or {}).get("league_id")))
        from src.core.intelligence.league_clock import saved_week

        stale = saved_week(data)
        marks = hq.team_marks(data) if owner_home else {}
        cache_key = (retained_generation, tuple(marks.items()), front_office, repr(directory), champion, viewer, owner_home, data.get("week"), stale)

        def render_body() -> bytes:
            return _home_body(data, front_office, directory, champion, marks, owner_home=owner_home, stale=stale).encode("utf-8")

        body = home_body_render_cache.get_or_build(
            cache_key, generation, render_body,
        ).decode("utf-8")
        selected = _selected_team(data, front_office)
        active = current_league_context()
        rid = selected.get('roster_id') if selected else None
        now = datetime.now(timezone.utc)
        # Keep live matchup state outside the cached Home body. The same
        # read-only two-team projection preview powers the League page.
        if owner_home and not stale and not league_is_preseason(data) and data.get('week'):
            from src.ui.club import matchup
            try:
                week = int(data['week'])
                from src.core.projection_intelligence import projection_service
                service = active.projection if active else projection_service
                preview = season_week_view(data, week, service, preview_roster_id=viewer)
                body = body.replace('<!--home-pair-->', matchup(preview, viewer, week, marks=marks), 1)
            except (KeyError, AttributeError, ValueError, TypeError):
                # Incomplete schedules leave the existing weekly links usable.
                logging.getLogger(__name__).debug("Home matchup is not prepared", exc_info=True)
        if owner_home and review_store is not None:
            from src.ui.home_changes import markup
            try:
                model = home_review(account, data, selected, active, retained_generation, now)
            except (sqlite3.Error, PermissionError):
                model = dict(message='Saved Home reviews are temporarily unavailable. You can still use your current league information.')
            if model:
                model.pop('evidence', None)
                body = body.replace('<!--home-what-changed-->', markup(**model, data=data, mark=marks.get(viewer, '')))
        if owner_home and active is not None:
            readiness = playoff_readiness(data, viewer, active.projection, now=now)
            body = body.replace('<!--home-playoff-readiness-->', render_playoff_readiness(readiness))
            if not stale and selected and (lead := hq.playoff_lead(readiness) or hq.recheck_lead(readiness)):
                start = body.index('<!--home-brief-start-->')
                end = body.index('<!--home-brief-end-->')
                body = body[:start] + lead + body[end:]
        news_data = capture_news_data(data)
        candidates, limitations = recent_candidates(news_data, now=now)
        news_key = (news_identity(news_data, candidates, now), viewer, tuple(limitations))
        news = trade_news_render_cache.get_or_build(news_key, str(retained_generation),
            lambda: json.dumps(build_news(news_data, candidates, limitations, now=now)).encode()).decode()
        opportunities = ('<p>Update your league to review current suggestions. '
                         '<a href="/front-offices">View Front Office history</a></p>' if stale
                         else opportunity_section(int(rid or 0)))
        body = body.replace('<!--home-opportunities-->', '<style>' + OPPORTUNITY_CSS + BRIEF_CSS + '</style>' + opportunities)
        model = json.loads(news)
        feed = render_news(model, viewer=viewer, compact=owner_home, marks=marks)
        if owner_home and selected:
            feed += hq.activity(normalize_transactions(data), marks, {card['id'] for card in model['cards']})
        body = body.replace('<!--home-trade-news-->', '<style>' + NEWS_CSS + '</style>' + feed)
        # Outside the body cache: optional analytics can fail or recover without
        # changing roster/Market facts. No generation is triggered by this read.
        if active is not None and active.fois_state in {'pending', 'unavailable', 'retained'}:
            state = active.runtime.lifecycle.get('fois_generation')
            wording = ('Manager grades are temporarily unavailable.' if state == 'failed' else
                       'Manager grades are being prepared.' if active.fois_state == 'pending' else
                       'Current manager grades are unavailable.')
            retained = ' You can still see the last calculated grades. Status: RETAINED / NOT REVALIDATED.' if active.fois_state == 'retained' else ''
            body += ('<details class="cx-evidence" data-fois-availability="' + active.fois_state + '"><summary>Manager-grade status</summary><p role="status">'
                     + wording + retained + ' Your roster, Market and Trade remain usable. '
                     '<a href="/fois">Review manager grades</a></p></details>')
        if owner_home:
            from config import METADATA_DATABASE_FILE
            from services.pick_watchlist import home_pick_movement
            movements = home_pick_movement(data, int(rid), METADATA_DATABASE_FILE, now=now)
            if movements:
                items = ''.join(f'<li><a href="/picks/{escape(row["identity"], quote=True)}">{escape(row["label"])}</a>'
                                f' · {escape(row["change"])} · Held by {escape(row["holder"])}</li>' for row in movements)
                body = body.replace('<!--home-pick-movement-->',
                    '<section class="card"><h2>Pick Watch</h2><ul>' + items + '</ul>'
                    '<p>Pick movement describes draft position. Market prices are separate.</p></section>')
            from src.core.intelligence.trade_window import discovery_restriction, trade_planning_notice
            league = data.get('league') or {}
            if restriction := discovery_restriction(league):
                body = body.replace('id="home-opportunities"', f'id="home-opportunities" data-closed-window="{escape(restriction, quote=True)}"', 1)
                body = body.replace('id="home-find-ideas"', 'id="home-find-ideas" disabled', 1)
            if planning := trade_planning_notice(league, data.get('week')):
                notice = f'<p role="status">{escape(planning)} <a href="/trades?front_office={int(rid)}">Open Trade Center</a></p>'
                body = body.replace('<!--home-trade-window-->', notice, 1)
        if rid:
            from services.trade_workspace_context import workspace_context
            context = escape(json.dumps(workspace_context(data, int(rid))), quote=True)
            body += f'<div id="trade-home-boundary" hidden data-workspace-context="{context}"></div><script src="/static/js/eastern-time.js" defer></script><script src="/static/js/trade_workspace.js" defer></script>'
        return page("Home", body)

    def _home_body(data: dict[str, Any], front_office: int | None, directory: dict, champion, marks, *, owner_home=False, stale=None) -> str:
        teams = data.get("teams") or []
        team = _selected_team(data, front_office)
        selector = _team_selector(data, team)
        if team is None:
            return selector + '<div class="ds-empty"><b>No franchise is available.</b>Sleeper roster data is not ready for this league.</div>'

        roster_id = int(team.get("roster_id") or 0)
        outlook = directory.get(roster_id, {})
        preseason = league_is_preseason(data)
        record = record_evidence(team.get("wins"), team.get("losses"), team.get("ties"), season_started=not preseason)
        ranking_label = "preseason outlook" if preseason else "current league outlook"
        competitive = f'#{outlook.get("rank", "—")} in the {ranking_label}' if outlook.get("rank") else MODEL_NOTE
        header = f'''<article class="ux-feature home-command"><p class="identity-kicker">Your team · {escape(str(team.get("owner") or "Unassigned"))}</p><h2>{escape(str(team.get("team_name") or "Franchise"))}{you_badge(data, roster_id)}</h2><div class="home-record">{standing_badge(standings_order(data)["ranks"].get(roster_id), derived=True)}{champion_badge(champion, roster_id)}<b>{escape("Preseason · official record not started" if preseason else "Official record: " + record)}</b></div><div class="ux-feature-actions"><a class="ux-primary-action" href="/teams/{roster_id}">Open My Team</a><a class="ux-secondary-action" href="/trades?front_office={roster_id}">Build a trade</a></div></article>'''
        space_link = '<a class="ds-action" href="/front-offices/roster-space">Plan roster space</a>' if owner_home else ''
        secondary = f'''<div class="home-secondary-controls">{selector}<details class="ds-home-detail"><summary>Team overview and shortcuts</summary><p>Team comparison: {escape(competitive)}. This is separate from official standings.</p><a class="ds-action" href="/teams/{roster_id}#full-roster">Roster · {len(team.get("players") or [])}</a> <a class="ds-action" href="/teams/{roster_id}#draft-capital">Future picks · {len(team.get("picks_owned") or [])}</a>{space_link}<a class="ds-action" href="/league">League overview</a></details></div>'''


        from services.weekly_report import weekly_facts
        report_week = data.get("week") or 1
        facts = weekly_facts(data, report_week)
        report_state = {"completed": "Final", "in_progress": "In progress", "preview": "Preview"}.get(facts["state"], "Unavailable")
        actions = [
            ("Review my assets", "See your current players, lineup and exact owned picks.", f"/teams/{roster_id}#full-roster"),
            ("Check this week's matchup", "See actual scores and this week’s projections.", "/matchups"),
            ("Explore a trade", "Review possible trades for your team.", f"/trades?front_office={roster_id}"),
        ]
        action_html = '<div class="card ux-action-list">' + "".join(
            f'<a class="ux-action" href="{href}"><span><b>{escape(title)}</b><p>{escape(reason)}</p></span><span aria-hidden="true">→</span></a>'
            for title, reason, href in actions[:2]
        ) + "</div>"

        rankings = sorted(
            ((int(team_row.get("roster_id") or 0), team_row, directory.get(int(team_row.get("roster_id") or 0), {})) for team_row in teams
             if directory.get(int(team_row.get("roster_id") or 0), {}).get("rank") is not None),
            key=lambda row: (int(row[2].get("rank") or 999), str(row[1].get("team_name") or "")),
        )[:5]
        rank_html = '<div class="podium-grid">' + "".join(
            f'<a class="podium-card" data-rank="{int(view["rank"])}" href="/teams/{rid}"><span class="podium-rank">#{escape(str(view["rank"]))}</span><h3>{escape(str(row.get("team_name") or "Team"))}</h3><p>{escape("Team assessment" if preseason else record_evidence(row.get("wins"), row.get("losses"), row.get("ties"), season_started=True))}</p></a>'
            for index, (rid, row, view) in enumerate(rankings[:3], start=1)
        ) + '</div>' if rankings else hq.comparisons(teams, directory, roster_id if owner_home else None, marks)
        if rankings and owner_home and any(view.get("weekly") for view in directory.values()):
            rank_html += '<h3>Projected lineup comparison</h3>' + hq.comparisons(teams, directory, roster_id, marks)
        rank_html += '<p><a class="hq-all" href="/teams/power#power">Open team assessments →</a></p>'

        matchups = []
        for matchup_id, sides in sorted(current_matchup_groups(data).items())[:5]:
            names = " vs ".join(str(side.get("team") or "Unassigned") for side in sides[:2])
            matchups.append(f'<a class="ux-action" href="/matchups/{escape(str(matchup_id))}"><span><b>{escape(names)}</b><p>Week {escape(str(data.get("week") or "—"))} matchup</p></span><span>→</span></a>')
        matchup_html = '<div class="card ux-action-list">' + ("".join(matchups) or '<p class="muted">No current matchup pairing is available.</p>') + "</div>"

        recent = [] if owner_home else normalize_transactions(data)[:5]
        activity_html = '<div class="card">' + ("".join(
            f'<p><b>{escape(str(item.get("type_label") or "League activity"))}</b><br><span class="muted">{escape(readable_time(item.get("timestamp")))}</span></p>'
            for item in recent
        ) or '<p class="muted">No recent league activity has been recorded here.</p>') + '<a href="/transactions">View league activity →</a></div>'

        assets = team.get("players") or []
        assets_html = f'<div class="card"><p><b>{len(assets)}</b> rostered players · <b>{len(team.get("picks_owned") or [])}</b> future picks</p><a href="/teams/{roster_id}#full-roster">Review my assets →</a></div>'
        deeper = (
            '<details class="ds-home-detail"><summary>Team comparisons</summary>' + _section("Team Assessment Rankings" if rankings else "Projected lineup comparison", "Team assessments, separate from official standings" if rankings else "This week’s best projected legal lineups, with coverage shown for each team", rank_html) + '</details>'
            + '<details class="ds-home-detail"><summary>All matchups this week</summary>' + _section("Matchups this week", "Scores and projections from Sleeper", matchup_html) + '</details>'
            + '<details class="ds-home-detail"><summary>Market and league activity</summary>' + _section("Market Movers", "Observed Market changes", '<div class="card"><p class="muted">See value changes supported by recorded Market observations.</p><a href="/market#market-movers">View Market movement →</a></div>')
            + ('' if owner_home else _section("League Activity", "Recent recorded transactions", activity_html))
            + _section("My Assets", "Roster and draft capital", assets_html) + '</details>'
        )
        if owner_home:
            order = standings_order(data)
            rank = order["ranks"].get(roster_id)
            season = season_performance(data, roster_id)
            average = season["average"]
            points = None if average is None else f"{average:.2f}"
            record_display = "Not started" if preseason else None if record == "Record unavailable" else record
            stats = (("Record", record_display), ("League rank", f"#{rank}" if rank else None), ("Points / week", points))
            if all(value is None for _, value in stats):
                stats_html = '<p class="home-stats-unavailable">Record, league rank and weekly scoring can’t be confirmed yet.</p>'
            else:
                incomplete = any(value is None for _, value in stats)
                described_by = ' aria-describedby="home-stats-context"' if incomplete else ''
                stats_html = f'<dl class="home-stats"{described_by}>' + ''.join(
                    f'<div><dt>{label}</dt><dd>{escape(value) if value is not None else "—"}</dd></div>'
                    for label, value in stats
                ) + '</dl>'
                if incomplete:
                    stats_html += '<p class="home-stats-context" id="home-stats-context">Dashes show figures we can’t confirm.</p>'
            coverage = f'{len(season["weeks"])}/{len(season["expected_weeks"])} regular-season weeks covered.'
            scoring_note = (f'{points} points per observed completed team week · {coverage}'
                            if average is not None else
                            ' '.join(filter(None, (coverage if season["expected_weeks"] else '', season["reason"]))))
            if season["retained"]:
                scoring_note += " Includes retained results after a failed refresh."
            matchup_href = next((f'/matchups/{matchup_id}' for matchup_id, sides in current_matchup_groups(data).items()
                                 if any(str(side.get("roster_id")) == str(roster_id) for side in sides)), "/matchups")
            destinations = (
                ("My Roster", f"/teams/{roster_id}#full-roster"),
                ("Trade Center", f"/trades?front_office={roster_id}"),
            )
            shortcuts = ''.join(f'<a href="{escape(href, quote=True)}">{label}<span aria-hidden="true">›</span></a>'
                                for label, href in destinations)
            header = f'''<header class="ux-feature home-command home-team" data-signed-home data-dtos-component="page-header">
              <div class="hq-identity">{marks.get(roster_id, '')}
                <h1>{escape(str(team.get("team_name") or "Your franchise"))}{you_badge(data, roster_id)}</h1>
                {champion_badge(champion, roster_id)}</div>
              <!--home-league-switch-->
              {stats_html}
            </header>'''
            priority = f'''<section class="home-first" aria-labelledby="home-first-heading">
              <h2 id="home-first-heading">Do this first</h2>
              <div id="home-priority" aria-live="polite">
                <!--home-brief-start--><h3>Checking your next step</h3><p>Checking lineup locks and team priorities…</p>
                <a class="ux-primary-action" data-dtos-action="primary" href="/teams/{roster_id}">Open My Team</a><!--home-brief-end-->
              </div>
            </section>'''
            if stale:
                priority = ('<section class="home-first" aria-labelledby="home-first-heading">'
                            '<h2 id="home-first-heading">Do this first</h2><!--home-saved-week--></section>')
            week_heading = f"Saved Week {stale.viewed}" if stale else "This Week"
            this_week = f'''<section class="home-week" aria-labelledby="home-week-title">
              <h2 id="home-week-title">{week_heading}</h2>
              <nav class="home-week-links" aria-label="This week’s lineup and matchup">
                <a href="{escape(matchup_href, quote=True)}">Week {report_week} matchup<span aria-hidden="true">›</span></a>
                <a href="/teams/{roster_id}#team-byes">Upcoming bye weeks<span aria-hidden="true">›</span></a>
                <a href="/front-offices/planning?view=plan">Offseason Plan<span aria-hidden="true">›</span></a>
              </nav>
              <details class="ds-home-detail"><summary>Week {report_week} report and season results</summary>
                <p>{escape(report_state)} · <a href="/reports/weekly?week={report_week}">Open weekly report</a></p>
                <div><h3>Season so far</h3><p>{escape(scoring_note)}</p>
                <a href="/teams/{roster_id}#season-so-far">Review season results</a></div>
              </details>
            </section>'''
            if stale:
                this_week = this_week.replace(
                    f'<a href="/teams/{roster_id}#team-byes">Upcoming bye weeks<span aria-hidden="true">›</span></a>', ''
                )
            if preseason and not stale:
                this_week = this_week.replace('This Week', 'Draft preparation').replace(
                    f'<a href="{escape(matchup_href, quote=True)}">Week {report_week} matchup',
                    f'<a href="/teams/{roster_id}#draft-capital">Draft capital'
                )
            return ('<style>' + hq.CSS + '</style><div class="franchise-home">' + header
                    + '<div class="club-home">' + priority + '<!--home-pair-->' + f'<nav class="home-shortcuts" aria-label="Team shortcuts">{shortcuts}</nav>'
                    + '</div><!--home-what-changed--><div class="hq-panels"><div>'
                    + this_week + '<!--home-playoff-readiness--><!--home-trade-window--><!--home-pick-movement-->'
                    + hq.value_panel(data, roster_id) + '</div><div><!--home-trade-news--></div></div>'
                    + '<details class="ds-home-detail" id="home-brief-details"><summary>Front Office Brief and trade tools</summary><!--home-opportunities--></details>'
                    + '<details class="ds-home-detail"><summary>League standings</summary>'
                    + _section('Standings', 'Records and scoring from Sleeper', render_standings(data, champion=champion, marks=marks))
                    + '</details>'
                    + '<details class="ds-home-detail" id="home-more-tools"><summary>More team and league tools</summary>'
                    + '<!--home-secondary-chrome-->' + secondary
                    + deeper
                    + '<a class="ds-action" href="/front-offices/planning?view=coaching">Weekly Coaching Report</a>'
                    + '<a class="ds-action" href="/fois">Manager grades</a></details><div class="hq-sync"><!--home-league-update--></div></div>')


        body = (
            header + '<!--home-opportunities-->' + secondary + season_panel(data, roster_id, compact=True) + '<!--home-trade-news-->' + '<details class="ds-home-detail"><summary>League standings</summary>' + _section('Standings', 'Records and scoring from Sleeper', render_standings(data, champion=champion)) + '</details>'
            + _section("Weekly Report", report_state + " · current week evidence", f'<div class="card ux-recap"><a href="/reports/weekly?week={report_week}">Open Week {report_week} report · {report_state} →</a></div>')
            + _section("Explore", "Your team, matchup and trade workspace", action_html)
            + deeper

        )
        return body

    @router.get("/league", response_class=HTMLResponse)
    async def league(request: Request, week: int | None = Query(default=None, ge=1, le=18)) -> HTMLResponse:
        await ensure_fresh()
        return await run_manager_read(lambda: render_league(request, week))

    def render_league(request: Request, week: int | None) -> HTMLResponse:
        data = require_data()
        teams = data.get("teams") or []
        preseason = league_is_preseason(data)
        league = data.get("league") or {}
        settings = league.get("settings") or {}
        current = int(data.get("week") or 1)
        selected = week if week is not None else current if 1 <= current <= 18 else 1
        account = current_account()
        membership = account.membership if account else None
        viewer = membership.roster_id if membership and str(membership.league_id) == str(league.get('league_id')) else None
        start = settings.get('playoff_week_start')
        playoff_href = f'/teams/{viewer}#season-so-far' if viewer else (
            f'/matchups?week={start}' if type(start) is int and 1 <= start <= 18 else None)
        from src.ui.league_board import reports_nav
        visual_standings = render_standings(data, league_hub=True, playoff_href=playoff_href)
        if viewer:
            visual_standings += '<a class="ds-action" href="/front-offices/planning?view=dynasty">Dynasty Value standings</a>'
            visual_standings += '<a class="ds-action" href="/front-offices/planning?view=window&amp;horizon=next#league-franchise-outlook">Compare franchise outlooks</a>'
        view = {}
        if viewer:
            from src.core.projection_intelligence import projection_service
            context = current_league_context()
            service = context.projection if context else projection_service
            view = season_week_view(data, selected, service, preview_roster_id=viewer)
        preseason_analysis = ''
        if preseason:
            directory = build_team_directory(data, prepared_only=True) if teams else {}
            ordered = sorted(teams, key=lambda t: directory.get(int(t['roster_id']), {}).get('rank') or 999)
            rows = ''.join(f'<li><a href="/teams/{int(t["roster_id"])}">{escape(str(t.get("team_name") or "Franchise"))}</a> · {escape("Team assessment #" + str(directory[int(t["roster_id"])]["rank"]) if directory.get(int(t["roster_id"]), {}).get("rank") is not None else directory.get(int(t["roster_id"]), {}).get("weekly_comparison") or "Weekly lineup comparison is not ready.")}</li>' for t in ordered)
            preseason_analysis = ('<details><summary>Preseason team comparisons</summary>'
                                  '<h2>Preseason League Briefing</h2>'
                                  '<p>Regular-season games have not started. Compare prepared roster and lineup evidence before Week 1.</p>'
                                  '<ul>' + rows + '</ul></details>')
        from src.core.intelligence.orchestrator import intelligence_orchestrator
        from src.ui.league_gm_diagnostics import league_observations
        active_id = int(viewer or 0) if account else int(teams[0]['roster_id']) if teams else 0
        observations_html = ''
        if active_id:
            from services.strategy_session import COOKIE, selected_strategy
            strategy = selected_strategy(request.cookies.get(COOKIE), str((data.get('league') or {}).get('league_id') or ''), active_id)
            intelligence = intelligence_orchestrator.analyze(data, active_id,
                user_preferences={'strategy': strategy}, include_trade_opportunities=False)
            observations_html = league_observations(intelligence, data, active_id)
        done = settings.get('last_scored_leg')
        recap = (f'<a class="card league-recap" href="/reports/weekly?week={done}">Week {done} recap <span aria-hidden="true">›</span></a>'
                 if type(done) is int and 1 <= done <= 18 and not preseason else
                 '<a class="card league-recap" href="/reports/weekly">Weekly report <span aria-hidden="true">›</span></a>')
        links = '<nav class="league-destinations" aria-label="Explore your league">' + ''.join(
            f'<a class="card" href="{href}">{label}</a>'
            for label, href in (("Transactions", "/transactions"), ("Draft Capital", "/picks"), ("History", "/history"))
        ) + '</nav>'
        control = matchup_week_control(data, selected)
        preview = matchup_preview(selected, view, viewer, "", teams) if not (preseason and week is None and not view.get("groups")) else ""
        body = ('<link rel="stylesheet" href="/static/css/league_hub.css"><div class="league-hub">'
                + league_heading(control) + preview + reports_nav() + visual_standings
                + recap + links + '<p><a class="ds-action" href="/front-offices#potential-partners">Trade partners &amp; tendencies</a></p>' + preseason_analysis + observations_html
                + '<details class="cx-evidence"><summary>Manager grades and specialist tools</summary>'
                + '<a class="ds-action" href="/fois">Manager grades (FOIS)</a><!--league-secondary-chrome--></details></div>')
        return page("League", body)

    return router
