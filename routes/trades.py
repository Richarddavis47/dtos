"""Trade Intelligence routes."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from html import escape
from services.trade_intelligence import validate_targeted_player_action
import logging
from pathlib import Path
from typing import Any, Awaitable, Callable

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse, Response

from components.trade_intelligence import manager_context_selection, trade_center, trade_workflow
from services.trade_intelligence import assist_trade_request, autocomplete_trade_assets, build_trade_center, build_trade_workflow_context, build_trade_workspace, compare_trade_requests, create_trade_alternatives, evaluate_trade_request, generate_trade_workflow
from src.core.intelligence.serialization import recommendation_contract
from src.core.request_execution import run_manager_read
from src.platform.trade_execution import (run_trade_operation, public_readiness,
    TradeSearchDeferred, TradeSearchTimedOut, trade_checkpoint)
from src.platform.account_context import current_account
from services.trade_workspace_context import workspace_context, authorize_workspace
from services.trade_intelligence import TradeInputError
from services import home_trade_opportunities as home_ideas
from services.strategy_session import selected_strategy, COOKIE
from src.ui.home_trade_opportunities import cards as opportunity_cards
from services.trade_calculator import calculate_trade_market, balance_trade_market, market_generation

from src.core.intelligence.league_clock import saved_week
from src.core.intelligence.trade_window import discovery_restriction, trade_planning_notice, trade_window_reason


def _closed_window(data):
    return trade_window_reason(data.get('league') or {}, data.get('week'))


def _discovery_limit(data):
    if stale := saved_week(data):
        return 'league_week_outdated', stale.message
    if reason := discovery_restriction(data.get('league') or {}):
        return 'trade_window_closed', reason
    return None


_STATIC_ROOT = Path(__file__).resolve().parents[1] / "static"
_CLOCK_JS = (_STATIC_ROOT / "js" / "eastern-time.js").read_text(encoding="utf-8")
_WORKSPACE_JS = (_STATIC_ROOT / "js" / "trade_workspace.js").read_text(encoding="utf-8")
_COMPARISON_JS = (_STATIC_ROOT / "js" / "trade_comparison.js").read_text(encoding="utf-8")
_WORKSPACE_CSS = (_STATIC_ROOT / "css" / "trade_workspace.css").read_text(encoding="utf-8")
_OPPORTUNITIES_JS = (_STATIC_ROOT / "js" / "home-opportunities.js").read_text(encoding="utf-8")
_STRATEGY_JS = (_STATIC_ROOT / "js" / "strategy_session.js").read_text(encoding="utf-8")


def _trade_failure(exc: Exception) -> HTTPException:
    from services.personal_rankings import PersonalRankingError
    if isinstance(exc, TradeSearchDeferred):
        return HTTPException(503, {"code": "trade_capacity_deferred", "message": str(exc), "retry": "explicit"})
    if isinstance(exc, TradeSearchTimedOut):
        return HTTPException(504, {"code": "trade_search_timed_out", "message": str(exc), "retry": "explicit"})
    if isinstance(exc, PersonalRankingError):
        detail = {"code": exc.code, "message": str(exc)}
        if exc.code in {'personal_evidence_unavailable', 'rankings_not_started'}:
            detail['recovery_url'] = '/account/my-dtos#personal-compatibility'
        return HTTPException(exc.status, detail)
    if isinstance(exc, TradeInputError):
        return HTTPException(422, {"code": exc.code, "message": str(exc), "assets": exc.assets})
    if isinstance(exc, ValueError):
        return HTTPException(422, {"code": str(exc) if str(exc).startswith(("unauthorized_", "workspace_")) else "invalid_proposal", "message": str(exc)})
    # Bounded type/location only: never log submitted proposals or credentials.
    import traceback
    frames = traceback.extract_tb(exc.__traceback__)
    location = frames[-1] if frames else None
    logging.getLogger(__name__).error("trade_engine_failure type=%s function=%s line=%s", type(exc).__name__, location.name if location else "unknown", location.lineno if location else 0)
    return HTTPException(503, {"code": "evaluation_unavailable", "message": "DTOS couldn't complete this evaluation. Your proposal is still intact."})

class PersonalTradeResponse(JSONResponse):
    """Publish a bounded trade result under its final intent/source identity.

    Heavy evaluation and JSON encoding finish before this guard. Ranking CAS
    writers use the same striped intent lock; source commits use the runtime
    lock. A busy intent writer yields a retryable response, never loop blocking.
    """
    def __init__(self, content, *, context, verify):
        super().__init__(content, headers={'Cache-Control': 'no-store'})
        self.personal_context = context
        self.verify = verify
        from src.platform.league_context import current_league_context
        league = current_league_context()
        self.runtime = league.runtime if league else None

    async def __call__(self, scope, receive, send):
        from contextlib import asynccontextmanager
        from services.personal_rankings import personal_publication

        @asynccontextmanager
        async def source_guard():
            if self.runtime is None:
                yield
            else:
                async with self.runtime.fois_publication_lock:
                    yield

        started = False
        async def tracked_send(message):
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
            await send(message)
        try:
            async with source_guard():
                from contextlib import nullcontext
                with (personal_publication(self.personal_context) if self.personal_context else nullcontext()):
                    self.verify()
                    await super().__call__(scope, receive, tracked_send)
        except Exception as exc:
            if started:
                raise
            failure = _trade_failure(exc)
            await JSONResponse({'detail': failure.detail}, status_code=failure.status_code,
                headers={'Cache-Control': 'no-store'})(scope, receive, send)


EnsureFresh = Callable[[], Awaitable[None]]
RequireData = Callable[[], dict[str, Any]]
PageRenderer = Callable[[str, str], HTMLResponse]


def create_trades_router(*, ensure_fresh: EnsureFresh, require_data: RequireData, page: PageRenderer,
                         personal_resolver=None, personal_validator=None, personal_bootstrap=None) -> APIRouter:
    router = APIRouter()

    async def personalize(payload):
        from src.core.intelligence.manager_evidence import consumer_identity as source_identity
        payload = {**payload, '_manager_source_identity': source_identity(require_data())}
        if any(str(key).startswith('_personal') for key in payload):
            raise TradeInputError('invalid_proposal', 'Personal valuation context is server owned.')
        explicit = any(key in payload for key in ('valuation_mode', 'personal_revision', 'personal_market_generation'))
        if not explicit:
            return payload
        if personal_resolver is None:
            if payload.get('valuation_mode') == 'custom':
                raise TradeInputError('personal_evidence_unavailable', 'Custom rankings are not available in this context.')
            return payload
        data = require_data()
        context = await run_manager_read(lambda: personal_resolver(data, payload))
        return {**payload, '_personal_context': context}

    def fence(payload):
        context = payload.get('_personal_context')
        if context and personal_validator is not None:
            personal_validator(require_data(), payload, context)
        expected = payload.get('_manager_source_identity')
        if expected:
            from src.core.intelligence.manager_evidence import consumer_identity as source_identity
            if source_identity(require_data()) != expected:
                raise TradeInputError('canonical_evidence_changed', 'Manager/source evidence changed. Retry the same proposal.')

    def private_response(result, payload):
        fence(payload)
        # Serialize under the Trade resource lease. PersonalTradeResponse repeats
        # the source/preference fence under publication locks at async handoff.
        encoded = jsonable_encoder(result)
        # The response clock describes the completed attempt. Keeping it
        # outside the evaluation preserves determinism across Trade workflows.
        clock = datetime.now(timezone.utc).isoformat()
        pending = [encoded]
        while pending:
            row = pending.pop()
            if not isinstance(row, dict):
                continue
            if isinstance(row.get('evaluation'), dict):
                row['evaluated_at'] = clock
            for key in ('results', 'near_misses', 'exploratory_results', 'other_trade_ideas',
                        'variants', 'markets', 'returns'):
                children = row.get(key)
                if isinstance(children, list):
                    pending.extend(children)
        context = payload.get('_personal_context')
        response = PersonalTradeResponse(encoded, context=context, verify=lambda: fence(payload))
        fence(payload)
        return response

    @router.get("/static/js/eastern-time.js", include_in_schema=False)
    async def clock_script() -> Response:
        return Response(_CLOCK_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @router.get("/static/js/strategy_session.js", include_in_schema=False)
    async def strategy_script() -> Response:
        return Response(_STRATEGY_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @router.get("/static/js/trade_workspace.js", include_in_schema=False)
    async def workspace_script() -> Response:
        return Response(_WORKSPACE_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @router.get("/static/js/trade_comparison.js", include_in_schema=False)
    async def comparison_script() -> Response:
        return Response(_COMPARISON_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @router.get("/static/css/trade_workspace.css", include_in_schema=False)
    async def workspace_styles() -> Response:
        return Response(_WORKSPACE_CSS, media_type="text/css", headers={"Cache-Control": "no-cache"})

    @router.get("/static/js/home-opportunities.js", include_in_schema=False)
    async def opportunity_script() -> Response:
        return Response(_OPPORTUNITIES_JS, media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    @router.get("/api/trades/home-opportunities", response_class=JSONResponse)
    async def home_opportunities(request: Request, front_office: int | None = None,
                                 protected: str = "[]", excluded: str = "[]", offer: str = "") -> JSONResponse:
        import json
        await ensure_fresh()
        data = require_data()
        account = current_account()
        rid = account.membership.roster_id if account and account.membership else front_office
        if not rid or (front_office is not None and front_office != rid):
            raise HTTPException(422, "unauthorized_franchise")
        context = workspace_context(data, rid)
        try:
            authorize_workspace(data, {'active_roster_id': rid, 'workspace_context': context})
        except ValueError as exc:
            raise _trade_failure(exc) from exc
        try:
            if len(protected) + len(excluded) > 8192:
                raise ValueError('invalid_exact_protections')
            locks, omissions = home_ideas.constraints(json.loads(protected), json.loads(excluded))
        except (ValueError, TypeError) as exc:
            raise HTTPException(422, "invalid_exact_protections") from exc
        if stale := saved_week(data):
            raise HTTPException(409, {"code": "league_week_outdated", "message": stale.message})
        strategy = selected_strategy(request.cookies.get(COOKIE), context['league_id'], rid)
        from services.trade_intelligence import _trade_projection_service
        from src.platform.league_context import current_league_context
        active = current_league_context()
        reader = _trade_projection_service(data)

        def publication():
            current = require_data()
            return (id(current), id(reader.snapshot()),
                    id(active.projection) if active else None,
                    active.runtime.fois_publication_revision if active else None,
                    tuple(sorted(active.runtime.source_generations.items())) if active else (),
                    id((current.get('market_data') or {}).get('providers')),
                    id((current.get('market_data') or {}).get('pick_quotes')),
                    (current.get('market_data') or {}).get('generation'),
                    (current.get('team_strength') or {}).get('semantic_generation'), current.get('week'))

        # Pin BEFORE yielding to either read worker. Capturing a newer head at
        # the end could otherwise make superseded facts pass the final fence.
        admitted_publication = publication()
        try:
            key = await run_manager_read(lambda: home_ideas.cache_key(data, rid, strategy, locks, omissions))
        except Exception as exc:
            raise _trade_failure(exc) from exc
        result = home_ideas.read(key)
        if offer:
            row = next((r for r in result['rows'] if r['home_offer'] == offer), None)
            if row is None:
                raise HTTPException(410, "This idea expired or its source, strategy or protections changed. Your draft is unchanged. Find current ideas again.")
            return JSONResponse(row, headers={"Cache-Control": "no-store"})
        from services.front_office_brief import prepared_evidence, prepared_first_action, select_insights
        from services.home_attention import attention_state
        from services.attention_changes import pick_changes
        from src.ui.front_office_brief import cards as brief_cards
        from config import METADATA_DATABASE_FILE

        def prepared_brief():
            facts = prepared_evidence(data, rid, strategy, market_compatible=key is not None)
            changes, coverage = pick_changes(data, rid, METADATA_DATABASE_FILE)
            attention = attention_state(data, rid, reader.snapshot(), change_rows=changes, change_coverage=coverage)
            items = select_insights(facts, attention['items'], result['rows'])
            priority = prepared_first_action(data, rid, facts.get('strength'), reader, items)
            rendered = brief_cards(items, names={str(t['roster_id']): t.get('team_name') for t in data.get('teams') or ()})
            if facts.get('outlook'):
                from html import escape
                outlook = facts['outlook']
                rendered += ('<section class="home-brief-insight" aria-label="Franchise outlook"><h3>Your franchise outlook</h3>'
                    + '<p>' + escape(outlook['brief']) + '</p><details><summary>Strength, depth and picks</summary>'
                    + ''.join('<p><b>' + label + ':</b> ' + escape(outlook[field]) + '</p>' for label, field in
                        [('Strength', 'strength'), ('Watch', 'concern'), ('Future flexibility', 'future')])
                    + '</details><a class="ds-action" href="/teams/' + str(rid) + '">Review My Team</a></section>')
            current = require_data()
            from services.front_office_brief import intelligence_orchestrator
            same_generation = intelligence_orchestrator.context(current, rid, {'strategy': strategy}).evidence_generation == facts['generation']
            if not same_generation or home_ideas.cache_key(current, rid, strategy, locks, omissions) != key:
                raise HTTPException(409, 'Prepared evidence changed. Reload Home to review current facts; your draft is unchanged.')
            return facts, items, rendered, priority

        facts, items, brief_html, priority = await run_manager_read(prepared_brief)
        # Publication may change while the off-loop prepared read is pending.
        # Do not let an obsolete response reintroduce an offer or roster claim.
        if stale := saved_week(require_data()):
            raise HTTPException(409, {"code": "league_week_outdated", "message": stale.message})
        if publication() != admitted_publication:
            raise HTTPException(409, 'Prepared evidence changed. Reload Home to review current facts; your draft is unchanged.')
        needs_preparation = any(item['family'] == 'preparation' for item in items)
        return JSONResponse({'workspace_context': context, 'csrf_token': account.csrf_token if account else '',
            'strategy': strategy, 'source_identity': key[1] if key else None, 'count': len(result['rows']),
            'brief_html': brief_html, 'brief_count': len(items), 'brief_generation': facts['generation'],
            'priority': priority,
            'priority_state': 'insufficient_evidence' if priority is None and (needs_preparation or facts['weekly_gap']) else 'ready',
            'priority_limit': facts['weekly_gap'],
            'state': result['state'], 'reason': result.get('reason'), 'html': opportunity_cards(result['rows'], rid),
            'retained': bool(result.get('source_identity'))}, headers={"Cache-Control": "no-store"})

    async def view(front_office: int | None) -> dict[str, Any]:
        try:
            return await run_manager_read(
                lambda: build_trade_center(require_data(), front_office),
            )
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc

    def workflow_view(front_office: int | None) -> dict[str, Any]:
        try:
            return build_trade_workflow_context(require_data(), front_office)
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc

    @router.get("/trades", response_class=HTMLResponse)
    async def trades_page(front_office: int | None = None) -> HTMLResponse:
        await ensure_fresh()
        if front_office is None:
            return page("Trade Center", manager_context_selection(list(require_data().get("teams") or [])))
        data = require_data()
        limit = _discovery_limit(data)
        center = await view(front_office)
        from src.ui.home_dashboard import team_marks
        center['marks'] = team_marks(data)
        center['planning_notice'] = limit[1] if limit else trade_planning_notice(data.get('league') or {}, data.get('week'))
        return page("Trade Center", trade_center(center, search_paused=bool(limit)))

    async def workflow_page(workflow: str, front_office: int | None, asset_id: str | None = None, owner_roster_id: int | None = None, team_need: str | None = None, *, partner: int | None = None, partner_league: str | None = None, partner_context: str | None = None, offseason: bool = False) -> HTMLResponse:
        await ensure_fresh()
        if front_office is None:
            data = require_data()
            window = trade_planning_notice(data.get("league") or {}, data.get("week"))
            notice = (f'<p role="status">{escape(window)} You can still analyze an offer in the Calculator.</p>' if window else '')
            return page("Trade Center", notice + manager_context_selection(list(data.get("teams") or []), workflow=workflow))
        try:
            context = workflow_view(front_office)
            search_workflow = workflow in {"shop", "trade-for", "recommended", "partners"}
            limit = _discovery_limit(require_data()) if search_workflow else None
            context["stale_search"] = limit[1] if limit and limit[0] == "league_week_outdated" else None
            league_data = require_data()
            context["planning_notice"] = trade_planning_notice(league_data.get('league') or {}, league_data.get('week'))
            context["search_blocked"] = bool(limit)
            context["offseason_search"] = offseason
            if workflow == 'recommended':
                from services.team_trade_need import prepared_need, supported_positions
                from services.team_assessment_presentation import prepared_comparison
                data = require_data()
                context['recommended_positions'] = supported_positions(data)
                if partner is not None or partner_league is not None or partner_context is not None:
                    from src.platform.account_context import current_account
                    from services.trade_workspace_context import workspace_binding
                    account = current_account()
                    membership = account.membership if account else None
                    active = int(context['active_team']['roster_id'])
                    league = str(context['manager_context'].league_id)
                    if (not membership or membership.roster_id != active or membership.league_id != league
                            or partner_league != league or partner_context != workspace_binding(league, active) or partner == active
                            or not any(int(team['roster_id']) == partner for team in context['teams'])):
                        raise HTTPException(404, 'That partner is unavailable in the selected league. Return to Front Office for a current link.')
                    context['recommendation_partner'] = partner
                if team_need:
                    need = prepared_need(data, int(context['active_team']['roster_id']), prepared_comparison(data))
                    context['team_need'] = need if (need and need['fingerprint'] == team_need
                        and front_office == int(context['active_team']['roster_id'])) else None
                    context['team_need_expired'] = not context['team_need']
            if workflow == 'trade-for' and team_need:
                from services.market_roster_relevance import admitted_handoff
                context['market_need'] = admitted_handoff(require_data(),
                    int(context['active_team']['roster_id']), asset_id, team_need)
                context['market_need_expired'] = not context['market_need']
                if context['market_need_expired']:
                    # Do not silently retarget a stale ownership/source handoff.
                    asset_id, owner_roster_id = None, None
            if asset_id and workflow in {"shop", "trade-for"}:
                ownership = validate_targeted_player_action(require_data(), asset_id, int(context["active_team"]["roster_id"]), workflow)
                if ownership:
                    owner_roster_id = ownership["owner"]["roster_id"]
            body = trade_workflow(
                context, workflow, asset_id, owner_roster_id,
            )
        except TradeInputError as exc:
            response = page("Trade Center", f'<section class="card"><h2>Player action unavailable</h2><p>{escape(str(exc))}</p><a class="ds-action" href="/market">View Market</a></section>')
            response.status_code = 422
            return response
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        return page("Trade Center", body)

    @router.get("/trades/create", response_class=HTMLResponse)
    async def create_trade_page(front_office: int | None = None) -> HTMLResponse:
        return await workflow_page("create", front_office)

    @router.get("/trades/calculator", response_class=HTMLResponse)
    async def calculator_page(front_office: int | None = None) -> HTMLResponse:
        return await workflow_page("calculator", front_office)

    @router.get("/trades/trade-for", response_class=HTMLResponse)
    async def trade_for_page(front_office: int | None = None, asset_id: str | None = None, owner_roster_id: int | None = None, team_need: str | None = None, offseason: bool = False) -> HTMLResponse:
        return await workflow_page("trade-for", front_office, asset_id, owner_roster_id, team_need, offseason=offseason)

    @router.get("/trades/shop", response_class=HTMLResponse)
    async def shop_asset_page(front_office: int | None = None, asset_id: str | None = None, owner_roster_id: int | None = None, offseason: bool = False) -> HTMLResponse:
        return await workflow_page("shop", front_office, asset_id, owner_roster_id, offseason=offseason)

    @router.get("/trades/recommended", response_class=HTMLResponse)
    async def recommended_trades_page(front_office: int | None = None, team_need: str | None = None,
                                      partner: int | None = None, partner_league: str | None = None, partner_context: str | None = None, offseason: bool = False) -> HTMLResponse:
        return await workflow_page("recommended", front_office, team_need=team_need,
                                   partner=partner, partner_league=partner_league, partner_context=partner_context, offseason=offseason)

    @router.get("/api/trades", response_class=JSONResponse)
    async def trades_api(front_office: int | None = None) -> JSONResponse:
        await ensure_fresh()
        if front_office is None:
            return JSONResponse({"status": "manager_context_required", "active_front_office": None, "count": 0, "opportunities": [], "reason": "Choose the franchise you control before using Trade Center."})
        result = await view(front_office)
        if result.get('search_state') == 'not_started':
            return JSONResponse({'active_front_office': int(result['active_team']['roster_id']),
                'count': 0, 'opportunities': [], 'canonical_bilateral_evaluations': [],
                'availability': 'not_started', 'decision_confidence': None,
                'reason': 'Run the authenticated Recommended Trades workflow to discover current opportunities.',
                'workflow_url': f'/trades/recommended?front_office={int(result["active_team"]["roster_id"])}'})
        payload = {
            "active_front_office": int(result["active_team"].get("roster_id") or 0),
            "count": len(result["dossiers"]),
            "opportunities": [asdict(item) for item in result["dossiers"]],
            "canonical_bilateral_evaluations": result["canonical_results"],
            **recommendation_contract(result["unified_recommendation"], result.get("brain_recommendation")),
        }
        return JSONResponse(jsonable_encoder(payload))

    @router.get("/api/trades/workspace", response_class=JSONResponse)
    async def trade_workspace(front_office: int | None = None, mode: str = "") -> JSONResponse:
        await ensure_fresh()
        data = require_data()
        try:
            workspace = await run_manager_read(
                lambda: build_trade_workspace(data, front_office, market_only=True) if mode == 'calculator'
                else build_trade_workspace(data, front_office),
            )
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        source_league = data.get('league') or {}
        league_name = (str(source_league.get('name') or '').strip()
                       if str(source_league.get('league_id') or '') == str(workspace['manager_context'].league_id)
                       else '')
        account = current_account()
        membership = account.membership if account else None
        if not league_name and membership and str(membership.league_id) == str(workspace['manager_context'].league_id):
            league_name = str(membership.league_name or '').strip()
        from src.core.intelligence.trade_window import planning_window
        from src.ui.home_dashboard import team_avatar_urls
        avatars = team_avatar_urls(data)
        payload = {
            "trade_timing": planning_window(data.get("league") or {}, data.get("week"))[1],
            "active_front_office": workspace["active_roster_id"],
            "league_name": league_name,
            "closed_trade_window": _closed_window(data),
            "discovery_restriction": (limit[1] if (limit := _discovery_limit(data)) else None),
            "planning_notice": trade_planning_notice(source_league, data.get('week')),
            "workflows": workspace["workflows"],
            "teams": [
                {
                    "roster_id": int(team.get("roster_id") or 0),
                    "team_name": str(team.get("team_name") or team.get("owner") or "Unassigned Franchise"),
                    "avatar_url": avatars.get(int(team['roster_id'])),
                    "assets": [
                        {
                            **asdict(asset),
                            "nfl_team": str(player.get("team") or ""),
                            "status": str(player.get("injury_status") or player.get("status") or ""),
                            "rookie": player.get("years_exp") in (0, "0") and player.get("years_exp") is not False,
                            "headshot_url": (
                                f"https://sleepercdn.com/content/nfl/players/{asset.asset_id}.jpg"
                                if asset.kind == "player" else None
                            ),
                            "raw_label": asset.label,
                            "label": (
                                f"{asset.position} · {asset.label} · {asset.positional_rank} · {asset.trade_value}"
                                if asset.kind == "player"
                                else f"{asset.label} · {asset.projected_range or 'UNKNOWN'} · {asset.projected_range_confidence or 'LOW'} · {asset.trade_value}"
                            ),
                            "display_label": (
                                f"{asset.position} · {asset.label} · {asset.positional_rank} · {asset.trade_value}"
                                if asset.kind == "player"
                                else f"{asset.label} · {asset.projected_range or 'UNKNOWN'} · {asset.projected_range_confidence or 'LOW'} · {asset.trade_value}"
                            ),
                        }
                        for asset in workspace["pools"][int(team.get("roster_id") or 0)]
                        for player in [((data.get("players") or {}).get(asset.asset_id) or {}) if asset.kind == "player" else {}]
                    ],
                }
                for team in workspace["teams"]
            ],
            "session_persistence": "temporary",
            "calculator_generation": market_generation(workspace),
            "projection_evidence": workspace['projection_evidence'],
            "bilateral_only": True,
            "workspace_context": workspace_context(require_data(), workspace["active_roster_id"]),
            "csrf_token": current_account().csrf_token if current_account() else "",
            "manager_context": {
                "league_id": workspace["manager_context"].league_id,
                "roster_id": workspace["manager_context"].roster_id,
                "manager_id": workspace["manager_context"].manager_id,
                "source": workspace["manager_context"].source,
            },
        }
        if personal_bootstrap is not None:
            payload['personalization'] = await run_manager_read(
                lambda: personal_bootstrap(require_data(), workspace['active_roster_id']))
        payload['search_readiness'] = await run_manager_read(public_readiness)
        from services.trade_intelligence import _trade_projection_service
        from src.core.intelligence.team_strength import compatible_profile
        profile = compatible_profile(data, _trade_projection_service(data).snapshot())
        payload['lineup_preparation'] = {
            'state': 'prepared' if profile is not None else 'incompatible_or_missing',
            'generation': profile.get('semantic_generation') if profile is not None else None,
            'message': ('A compatible lineup publication is prepared. Each offer still needs supported legal pre/post lineups.'
                if profile is not None else 'Team-impact analysis needs a compatible prepared league, week and scoring publication. Individual projections may still be visible; Neutral Market comparisons remain separate.')}
        return JSONResponse(jsonable_encoder(payload), headers={'Cache-Control': 'no-store'})

    @router.post("/api/trades/calculate", response_class=JSONResponse)
    async def calculate_trade(payload: dict[str, Any] = Body(...)) -> JSONResponse:
        await ensure_fresh()
        try:
            authorize_workspace(require_data(), payload)
            payload = await personalize(payload)
            result = await run_manager_read(lambda: calculate_trade_market(require_data(), payload))
            return private_response(result, payload)
        except Exception as exc:
            raise _trade_failure(exc) from exc

    @router.post("/api/trades/balance", response_class=JSONResponse)
    async def balance_trade(payload: dict[str, Any] = Body(...)) -> JSONResponse:
        await ensure_fresh()
        try:
            authorize_workspace(require_data(), payload)
            payload = await personalize(payload)
            result = await run_manager_read(lambda: balance_trade_market(require_data(), payload))
            return private_response(result, payload)
        except Exception as exc:
            raise _trade_failure(exc) from exc

    @router.post("/api/trades/evaluate", response_class=JSONResponse)
    async def evaluate_trade(request: Request, payload: dict[str, Any] = Body(...)) -> JSONResponse:
        await ensure_fresh()
        try:
            authorize_workspace(require_data(), payload)
            payload = await personalize(payload)
            def assess():
                # A successful HTTP response alone does not establish assessment
                # freshness. Bind it to the same semantic canonical publication
                # contract used by generated offers, not an evaluation ID/clock.
                data = require_data()
                before = home_ideas.source_identity(data)
                if not before:
                    raise TradeInputError('canonical_evidence_changed', 'League information is updating. Try evaluating again shortly.')
                result = evaluate_trade_request(data, payload)
                if home_ideas.source_identity(require_data()) != before:
                    raise TradeInputError('canonical_evidence_changed', 'League information changed during the evaluation. Evaluate again to use the latest information.')
                if isinstance(result.get('evaluation'), dict):
                    result['assessment_source_identity'] = before
                return result
            return await run_trade_operation(lambda: private_response(assess(), payload), request=request)
        except Exception as exc:
            raise _trade_failure(exc) from exc

    @router.post("/api/trades/generate", response_class=JSONResponse)
    async def generate_trades(request: Request, payload: dict[str, Any] = Body(...)) -> JSONResponse:
        await ensure_fresh()
        try:
            data = require_data()
            authorize_workspace(data, payload)
            if limit := _discovery_limit(data):
                raise TradeInputError(*limit)
            payload = await personalize(payload)
            def discover():
                if limit := _discovery_limit(require_data()):
                    raise TradeInputError(*limit)
                if str(payload.get('workflow') or 'recommended') != 'recommended':
                    return generate_trade_workflow(data, payload)
                from src.core.valuation.normalization import capture_market_publication
                market, coherent = capture_market_publication(data.get('market_data') or {})
                if not coherent:
                    raise TradeInputError('canonical_evidence_changed', 'Market publication changed. Try again.')
                prepared_data = {**data, 'market_data': market}
                key = home_ideas.cache_key(prepared_data, int(payload.get('active_roster_id') or 0), payload.get('strategy'),
                    payload.get('protected_assets') or [], payload.get('excluded_assets') or [])
                if payload.get('home_source_identity') and (key is None or payload['home_source_identity'] != key[1]):
                    raise TradeInputError('canonical_evidence_changed', 'Prepared evidence changed. Refresh Home and try again.')
                result = generate_trade_workflow(prepared_data, payload)
                if home_ideas.cache_key(data, int(payload.get('active_roster_id') or 0), payload.get('strategy'),
                    payload.get('protected_assets') or [], payload.get('excluded_assets') or []) != key:
                    raise TradeInputError('canonical_evidence_changed', 'Prepared evidence changed. Try the same search again.')
                trade_checkpoint()
                if not any(payload.get(key) for key in ('_personal_context', 'recommendation_position', 'recommendation_partner')):
                    home_ideas.publish(key, result, payload)
                return result
            def bounded_discover():
                if payload.get('home_source_identity'):
                    with home_ideas.search_slot(payload['workspace_context']['binding']):
                        return discover()
                return discover()
            return await run_trade_operation(lambda: private_response(bounded_discover(), payload), request=request)
        except Exception as exc:
            raise _trade_failure(exc) from exc

    @router.post("/api/trades/assist", response_class=JSONResponse)
    async def assist_trade(request: Request, payload: dict[str, Any] = Body(...)) -> JSONResponse:
        await ensure_fresh()
        try:
            authorize_workspace(require_data(), payload)
            payload = await personalize(payload)
            return await run_trade_operation(
                lambda: private_response(assist_trade_request(require_data(), payload), payload), request=request,
            )
        except Exception as exc:
            raise _trade_failure(exc) from exc

    @router.post("/api/trades/alternatives", response_class=JSONResponse)
    async def trade_alternatives(request: Request, payload: dict[str, Any] = Body(...)) -> JSONResponse:
        await ensure_fresh()
        try:
            authorize_workspace(require_data(), payload)
            payload = await personalize(payload)
            return await run_trade_operation(
                lambda: private_response(create_trade_alternatives(require_data(), payload), payload), request=request,
            )
        except Exception as exc:
            raise _trade_failure(exc) from exc

    @router.get("/api/trades/assets", response_class=JSONResponse)
    async def trade_assets(q: str = "", front_office: int | None = None, limit: int = 20) -> JSONResponse:
        await ensure_fresh()
        try:
            result = await run_manager_read(
                lambda: autocomplete_trade_assets(
                    require_data(), q, front_office, max(1, min(limit, 50)),
                ),
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return JSONResponse(jsonable_encoder(result), headers={"Cache-Control": "no-store"})

    @router.post("/api/trades/compare", response_class=JSONResponse)
    async def compare_trades(request: Request, payload: dict[str, Any] = Body(...)) -> JSONResponse:
        await ensure_fresh()
        try:
            for proposal in payload.get("proposals") or ():
                authorize_workspace(require_data(), {**proposal, "workspace_context": payload.get("workspace_context")})
            payload = await personalize(payload)
            proposals = [{**row, '_personal_context': payload.get('_personal_context')} for row in payload.get('proposals') or ()]
            return await run_trade_operation(
                lambda: private_response(compare_trade_requests(require_data(), proposals), payload), request=request,
            )
        except Exception as exc:
            raise _trade_failure(exc) from exc

    return router
