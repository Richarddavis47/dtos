"""Asset Market and Dynasty Exchange read-only routes."""
from __future__ import annotations
from src.ui import customer_experience as cx

from src.ui.market_facts import market_fact_html
from src.ui.trading_ease import trading_ease
from src.ui.market_directory import POSITIONS, mode_links, result_row, row_evidence
from src.ui.customer_experience import plain_reason, readable_time

import re
import json
from math import isfinite
from pathlib import Path
from datetime import datetime
from html import escape
from typing import Any, Callable
from types import SimpleNamespace
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, Response
from starlette.concurrency import run_in_threadpool

from app_metadata import BUILD_NUMBER, VERSION
from src.core.asset_market import AssetMarketCache, MarketWarmingError, asset_market_cache, availability_conditions
from src.core.intelligence_memory import intelligence_checkpoint_store
from src.core.market_trends import MarketTrendService, TREND_METHOD_VERSION
from src.core.market_trends.current import current_comparison
from src.core.history_context import canonical_history_store
from services.history import (
    history_progress_contracts,
    retained_history_progress_contracts,
)
from src.ui.intelligence_presentation import available
from src.ui.render_cache import GenerationRenderCache
from src.ui import player_summary
from src.core.player_ownership import PlayerOwnershipIndex
from src.ui.player_actions import player_actions_html
from src.platform.account_context import current_account
from src.core.projection_intelligence import projection_service
from services.player_projection_view import player_projection_view, player_projection_views

RequireData = Callable[[], dict[str, Any]]
PageRenderer = Callable[..., HTMLResponse]

# Compatibility injection point for isolated route tests. Canonical production
# binds this name to the Sleeper-backed context store, never HistoricalStore.
historical_store = canonical_history_store
home_render_cache = GenerationRenderCache("home", max_entries=8)
market_render_cache = GenerationRenderCache("market", max_entries=24)
home_body_render_cache = GenerationRenderCache("home_body", max_entries=8)
market_body_render_cache = GenerationRenderCache("market_body", max_entries=24)


def _market_query(**values: Any) -> str:
    """Serialize market navigation without invalid empty optional context."""
    return urlencode({key: value for key, value in values.items() if value is not None})


def _value(
    row: dict[str, Any], name: str,
    layers: dict[str, Any] | None = None,
) -> str:
    value = row["values"].get(name)
    if value is not None:
        return f"{value:,.0f}"
    layer = (layers or {}).get(name) or {}
    return str(layer.get("reason") or "Insufficient DTOS evidence")


def _market_guidance(recommendation: dict[str, Any], historical_availability: str) -> str:
    reason = recommendation["primary_reason"]
    if reason == "Canonical Brain evidence is available for review; DTOS does not execute transactions.":
        reason = "Review these details before deciding. DTOS never makes trades or roster moves for you."
    confidence = recommendation.get("confidence")
    explanation = (
        f"DTOS rates its confidence in this advice {escape(str(confidence))}/100. "
        "This reflects factors such as data coverage, agreement between sources when available and league context. "
        "It doesn’t predict whether a trade will succeed."
        if confidence is not None
        else "DTOS has no confidence rating for this advice."
    )
    # This flag can come from a Sleeper ID alone. It does not count events.
    history_note = (
        "Linked for history lookup. Records may be incomplete."
        if historical_availability == "available"
        else "A history link couldn’t be verified for this asset."
    )
    gaps = ", ".join(recommendation["missing_evidence"])
    limit = f"<p>Other gaps affecting this advice: {escape(gaps)}</p>" if gaps else ""
    return f"<p><b>DTOS view:</b> {escape(reason)}</p><p>{explanation}</p><p>{history_note}</p>{limit}"


def _trend_boundary_notice(trend: dict[str, Any]) -> str:
    reasons = trend.get("comparison_reasons") or ()
    if not reasons:
        return ""
    if "TIME_ORDER_UNAVAILABLE" in reasons or "CONFLICTING_SOURCE_GENERATION" in reasons:
        return ('<p class="evidence-unavailable"><b>Conflicting Market observations.</b> '
                'The prices or their source records disagree. DTOS cannot establish a reliable change.</p>')
    label = ("Methodology / semantic boundary" if "METHODOLOGY_VERSION_CHANGED" in reasons
             else "Comparable Market history unavailable")
    return (
        f'<p class="evidence-unavailable"><b>{label}.</b> '
        'The saved prices use different methods, formats or dates that cannot be compared safely. '
        'This does not show a change in the player’s value.</p>'
    )


def _trend_observation_summary(trend: dict[str, Any]) -> str:
    """Only comparable evidence gets numerical movement presentation."""
    from src.ui.market_movement import price_comparison_period

    count = trend.get('checkpoint_count', 0)
    checkpoint_word = 'saved price' if count == 1 else 'saved prices'
    if (not trend.get('comparison_reasons') and trend.get('magnitude') is None
            and trend.get('direction') in ('rising', 'falling', 'stable', 'volatile')
            and trend.get('observed_low') is not None and trend.get('observed_high') is not None):
        # Preserve the available range on older prepared summary DTOs without
        # inventing an endpoint difference from that range.
        return (f'{count} retained {checkpoint_word} · observed range '
                f'{escape(available(trend["observed_low"]))}–{escape(available(trend["observed_high"]))}')
    if trend.get('comparison_reasons') or trend.get('magnitude') is None:
        provenance = trend.get('provenance') or {}
        excluded = provenance.get('excluded_evidence_count')
        record_word = 'record' if excluded == 1 else 'records'
        qualification = (f' {excluded} retained {record_word} could not be used as eligible dated prices in this comparison.'
                         if isinstance(excluded, int) and excluded > 0 else '')
        timing = (' These prices were recorded at the same time.'
                  if count > 1 and provenance.get('distinct_observation_times') == 1 else '')
        reasons = set(trend.get('comparison_reasons') or ())
        if reasons & {'TIME_ORDER_UNAVAILABLE', 'CONFLICTING_SOURCE_GENERATION'}:
            lead = 'Recorded prices or their source details disagree.'
        elif reasons & {'METHODOLOGY_VERSION_CHANGED', 'INCOMPATIBLE_OBSERVATION_BOUNDARY'}:
            lead = 'Earlier prices use a different Market method or format.'
        else:
            lead = 'An earlier comparable Market price is missing.'
        current_qualification = trend.get('current_qualification')
        current_gap = (f' {escape(current_qualification)}'
                       if count and not timing and current_qualification
                       else '')
        return (f'{lead}{timing}{current_gap} {count} dated {checkpoint_word} available to this comparison. '
                'There is not enough compatible dated evidence to show a numerical change; '
                'missing history does not mean the value stayed the same.' + qualification)
    scope = ('Saved price to latest update' if trend.get('comparison_scope') == 'historical_to_current'
             else 'Saved prices')
    magnitude = trend.get('magnitude')
    units = 'Market points' if trend.get('comparison_units') == '0-1000' else str(trend.get('comparison_units') or 'observed units')
    movement = 'Price unchanged · +0.00 ' + escape(units) if magnitude == 0 else f'{magnitude:+,.2f} {escape(units)}'
    providers = ', '.join(trend.get('comparison_providers') or ())
    source = f'Comparison source: {escape(providers)}. ' if providers else ''
    comparison_count = (trend.get('provenance') or {}).get('comparison_checkpoint_count', count)
    sample = (f'{comparison_count} of {count} {checkpoint_word}' if comparison_count != count
              else f'{count} {checkpoint_word}')
    period = (price_comparison_period(trend) if trend.get('comparison_start_at') and trend.get('comparison_end_at')
              else 'Comparison dates were not recorded')
    return (f'{scope} · {movement} · {sample}. {period}. '
            f'{source}{escape(str(trend.get("current_qualification") or ""))}')



def _owned_movement_panel(rows, unresolved, query):
    cards = []
    for row in rows:
        trend = row.get('market_trend') or {}
        value = (row.get('values') or {}).get('market_value')
        price = f'{value:g} Market points' if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) else 'Current Market price unavailable'
        comparison = _trend_observation_summary(trend)
        detail = '/market?' + _market_query(**query, selected=row['asset_id'], movement='roster') + '#selected-asset'
        cards.append(
            f'<article class="market-roster-card" data-roster-market-asset="{escape(row["asset_id"])}">'
            f'<h3>{escape(str(row.get("display_name") or row["asset_id"]))}</h3>'
            f'<p>{escape(price)}</p><p>{comparison}</p><a class="ds-action" href="{escape(detail)}">Review asset evidence</a></article>'
        )
    gap = f'<p>Ownership or player identity could not be confirmed for {unresolved} roster entries.</p>' if unresolved else ''
    return ('<section class="card" id="owned-market-movement" style="min-width:0;overflow-wrap:anywhere">'
            '<h3>My roster price history</h3><p>Neutral prices and dated comparisons for your current league roster.</p>'
            + gap + (''.join(cards) or '<p>No verified roster players are available for this view.</p>') + '</section>')

def _trend_checkpoint_details(trend: dict[str, Any]) -> str:
    """Render already-admitted sparse evidence; never calculate another trend."""
    points = trend.get('checkpoints') or ()
    if not points:
        return ('<p>No eligible checkpoint details are available for this comparison.</p>'
                if not trend.get('checkpoint_count') else
                '<p>Individual checkpoint details are not included in this prepared comparison.</p>')
    # Keep the start and most recent evidence without an unbounded HTML table.
    preview = points if len(points) <= 12 else (points[0], *points[-11:])
    canonical_units = not trend.get('comparison_reasons') and trend.get('comparison_units') == '0-1000'
    rows = []
    boundary = set((trend.get('provenance') or {}).get('earlier_segment_boundary') or ())
    earlier_reason = ('A conflicting price separates these observations' if boundary &
                      {'TIME_ORDER_UNAVAILABLE', 'CONFLICTING_SOURCE_GENERATION'}
                      else 'The latest prices use a different verified basis')
    for point in preview:
        value = point.get('value')
        status = point.get('comparison_status', 'used' if canonical_units else 'withheld')
        used = status == 'used'
        scope = ('Used in this comparison' if used else
                 f'Outside the latest comparison · {earlier_reason}'
                 if status == 'outside_latest_segment' else 'Not compared across this evidence boundary')
        price = 'No recorded price'
        if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value):
            scale = point.get('value_scale') or ('0-1000' if used and canonical_units else None)
            units = 'Market points' if scale == '0-1000' else scale or 'scale unverified'
            price = f'{value:,.2f} · {escape(units)}'
        observed_at = point.get('observed_at')
        stamp = escape(str(observed_at or ''), quote=True)
        shown = readable_time(observed_at)
        when = '<br>'.join(escape(part) for part in shown.split(' · ', 1))
        providers = ', '.join(point.get('providers') or ())
        provider_count = point.get('provider_count')
        source = providers or ('Unknown' if provider_count is None else f'{provider_count} recorded')
        rows.append(f'<tr data-observation-id="{escape(str(point.get("observation_id") or ""), quote=True)}">'
                    f'<td><time datetime="{stamp}">{when}</time><br><small class="market-trend-provider">{escape(source)}</small></td>'
                    f'<td>{price}<br><small>{scope}</small></td></tr>')
    omitted = (f'<p>Showing the first and latest {len(preview)-1} of {len(points)} retained checkpoints. '
               'Intermediate checkpoints are omitted from this preview; the latest comparison uses all compatible observations in its date range.</p>'
               if len(points) > len(preview) else '')
    current = trend.get('current_value')
    endpoint = ''
    if (canonical_units and (trend.get('provenance') or {}).get('current_endpoint_comparable')
            and isinstance(current, (int, float)) and not isinstance(current, bool)
            and isfinite(current) and 0 <= current <= 1000):
        endpoint = (f'<p>Current published endpoint: <b>{current:,.2f} Market points</b> · observed '
                    f'{cx.exact_time(trend.get("comparison_end_at"))}. This is separate from the retained checkpoint count.</p>')
    return ('<section class="market-trend-checkpoints" style="min-width:0;overflow-wrap:anywhere">'
            '<h4>Retained Market observations</h4>'
            '<p>These are sparse checkpoints, not daily prices. Gaps are not filled. '
            'Observation times are separate from provider publication and retrieval times. '
            'A price change alone is not a buy recommendation, a forecast or a grade of a past decision.</p>'
            + omitted + '<div class="ds-table-wrap" tabindex="0" role="region" '
            'aria-label="Retained Market observations"><table><caption>Recorded sparse comparison evidence</caption>'
            '<thead><tr><th>Date and source</th><th>Recorded price</th></tr></thead>'
            '<tbody>' + ''.join(rows) + '</tbody></table></div>' + endpoint + '</section>')


def create_market_router(
    *, require_data: RequireData, state: dict[str, Any], league_id: str,
    page: PageRenderer,
    context_resolver: Callable[[], Any | None] | None = None,
) -> APIRouter:
    router = APIRouter(tags=["asset-market"])
    trend_service = MarketTrendService(intelligence_checkpoint_store)

    @router.get("/static/css/market_directory.css", include_in_schema=False)
    async def directory_stylesheet():
        source = Path(__file__).resolve().parents[1] / "static/css/market_directory.css"
        return Response(source.read_text(encoding="utf-8"), media_type="text/css",
                        headers={"Cache-Control": "no-cache"})

    def current_trend_evidence(market: Any, assets: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        return {str(asset["asset_id"]): current_comparison(
            market.data, str(asset["asset_id"]), (asset.get("values") or {}).get("market_value"),
        ) for asset in assets[:250]}

    def add_trends(
        market: Any, assets: list[dict[str, Any]], selected_league: str, *, compact: bool = True,
    ) -> None:
        if not assets:
            return
        summaries = trend_service.summaries(
            assets, league_id=selected_league, as_of=None,
            generation=market.semantic_generation,
            current_comparisons=current_trend_evidence(market, assets), compact=compact,
        )
        for asset in assets:
            asset["market_trend"] = summaries.get(str(asset.get("asset_id")))

    def dependencies() -> tuple[dict[str, Any], str, AssetMarketCache]:
        context = context_resolver() if context_resolver is not None else None
        if context is None:
            return state, league_id, asset_market_cache
        return context.state, context.league_id, context.market

    def model():
        selected_state, selected_league, cache = dependencies()
        try:
            return cache.get(
                require_data(), selected_state, historical_store,
                selected_league, background=True,
            )
        except MarketWarmingError as exc:
            metrics = cache.metrics()
            headers = {
                "Retry-After": "5",
                "X-DTOS-Market-Refresh": str(metrics.get("refresh_state") or "warming"),
            }
            if metrics.get("last_valid_model"):
                headers["X-DTOS-Last-Valid-Generation"] = str(
                    metrics.get("market_generation") or "retained"
                )
            raise HTTPException(
                status_code=503, detail=str(exc), headers=headers,
            ) from exc

    @router.get("/api/market")
    async def market_index() -> Any:
        """Return retained lifecycle metadata without requiring a market model."""
        _selected_state, selected_league, cache = dependencies()
        health = cache.health()
        return {
            **health,
            "historical_progress": retained_history_progress_contracts(selected_league),
            "endpoints": [
            "/api/market/assets", "/api/market/assets/{asset_id}",
            "/api/market/search", "/api/market/trending", "/api/market/health",
            ],
        }

    @router.get("/api/market/health")
    async def market_health() -> Any:
        selected_state, selected_league, cache = dependencies()
        cache.reconcile(
            selected_state.get("data") or {}, selected_state,
            historical_store, selected_league,
        )
        health = cache.health()
        return {
            "application_version": VERSION, **health,
            "render_caches": {
                "home": home_render_cache.health(),
                "market": market_render_cache.health(),
                "home_body": home_body_render_cache.health(),
                "market_body": market_body_render_cache.health(),
            },
            "reason": (
                None if health["status"] == "ready"
                else "Awaiting a safe Asset Market snapshot."
            ),
        }

    def ownership_index():
        return PlayerOwnershipIndex(require_data())

    def ownership_row(row, index, front_office=None):
        # Current league context remains independent of a retained price artifact.
        asset_id = str(row.get('asset_id') or '')
        if asset_id.startswith(('player:', 'DTOS-P-')):
            account = current_account()
            active = front_office if front_office is not None else (account.membership.roster_id if account and account.membership else None)
            row = dict(row)
            player_id = asset_id.removeprefix('player:').removeprefix('DTOS-P-')
            row["ownership"] = index.resolve(player_id, active)
            row["owner"] = row["ownership"]["owner"]
            if row["ownership"]["state"] == "UNKNOWN":
                row["availability"] = "ownership_unavailable"
            elif row.get("availability") != "retired":
                row["availability"] = ("taxi" if str((row["owner"] or {}).get("roster_slot") or "").casefold() == "taxi" else "rostered") if row["owner"] else "day_traders_free_agent"
        return row

    def availability_ids(index, availability, q=""):
        # Count and page use the same current ownership as labels/actions,
        # including during a bounded last-valid Market publication fallback.
        conditions = availability_conditions(q, availability)
        if len(set(conditions)) > 1:
            return ()
        kind = next(iter(conditions), "")
        if kind not in {"rostered", "taxi", "day_traders_free_agent", "ownership_unavailable"}:
            return None
        rows = []
        for pid, metadata in index.players.items():
            ownership = index.resolve(str(pid))
            owner = ownership.get("owner") or {}
            if ownership["state"] == "UNKNOWN":
                observed = "ownership_unavailable"
            elif ownership["state"] == "FREE_AGENT":
                observed = "day_traders_free_agent"
            else:
                observed = "taxi" if str(owner.get("roster_slot") or "").casefold() == "taxi" else "rostered"
            retired = isinstance(metadata, dict) and str(metadata.get("status") or "").casefold() == "retired"
            if observed == kind and not retired:
                rows.append("player:" + str(pid))
        return tuple(rows)

    @router.get("/api/market/assets")
    async def market_assets(
        offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=250),
        sort: str = "market", direction: str = "desc",
        asset_type: str | None = None, position: str | None = None,
        availability: str | None = None, owner: int | None = None,
        minimum: float | None = Query(None, alias="min_value"),
        maximum: float | None = Query(None, alias="max_value"),
        age_min: float | None = None, age_max: float | None = None,
        year: int | None = None,
        round_number: int | None = Query(None, alias="round"),
    ) -> Any:
        market = model()
        index = ownership_index()
        result = market.directory(
            offset=offset, limit=limit, sort=sort, direction=direction,
            asset_type=asset_type, position=position, availability=availability,
            owner=owner, minimum=minimum, maximum=maximum,
            age_min=age_min, age_max=age_max, year=year,
            round_number=round_number,
            availability_asset_ids=availability_ids(index, availability),
        )
        result["assets"] = [ownership_row(row, index) for row in result["assets"]]
        if availability:
            result["ownership_filter_coverage"] = {"available": index.complete, "generation": index.generation,
                "reason": None if index.complete else "Current league roster evidence is incomplete; no complete ownership-filter count is established."}
        selected_league = dependencies()[1]
        await run_in_threadpool(add_trends, market, result["assets"], selected_league)
        result["historical_progress"] = history_progress_contracts(selected_league)
        return jsonable_encoder(result)

    @router.get("/api/market/assets/{asset_id:path}")
    async def market_asset(
        asset_id: str, front_office: int | None = None, as_of: datetime | None = None,
    ) -> Any:
        market = model()
        result = market.detail(asset_id, front_office)
        if result is None:
            raise HTTPException(404, "Canonical market asset not found.")
        selected_league = dependencies()[1]
        result = dict(result)
        asset = result["asset"] = ownership_row(result["asset"], ownership_index(), front_office)
        boundary = as_of.isoformat() if as_of else None
        current = (
            (asset.get("values") or {}).get("market_value")
            if as_of is None else None
        )
        result["market_trend"] = await run_in_threadpool(
            trend_service.trend_for_asset, str(asset["asset_id"]), current,
            league_id=selected_league, as_of=boundary,
            generation=market.semantic_generation,
            current_semantics=current_trend_evidence(market, [asset]).get(str(asset["asset_id"])),
        )
        result["historical_progress"] = history_progress_contracts(selected_league)
        return jsonable_encoder(result)

    @router.get("/api/market/search")
    async def market_search(q: str = "", limit: int = Query(50, ge=1, le=100),
                            offset: int = Query(0, ge=0), position: str = "",
                            availability: str = "", sort: str = "market",
                            direction: str = "desc") -> Any:
        index = ownership_index()
        result = model().search(q, limit, offset=offset, position=position or None,
                                availability=availability or None, sort=sort, direction=direction,
                                availability_asset_ids=availability_ids(index, availability, q))
        for key in ("assets", "results"):
            if key in result:
                result[key] = [ownership_row(row, index) for row in result[key]]
        if availability or re.search(r'\b(?:free[ -]+agents?|taxi)\b', q, re.I):
            result["ownership_filter_coverage"] = {"available": index.complete, "generation": index.generation,
                "reason": None if index.complete else "Current league roster evidence is incomplete; no complete ownership-filter count is established."}
        return jsonable_encoder(result)

    @router.get("/api/market/trending")
    async def market_trending(
        limit: int = Query(10, ge=1, le=50), as_of: datetime | None = None,
    ) -> Any:
        market = model()
        selected_league = dependencies()[1]
        candidates = market.directory(limit=min(250, max(limit * 8, 50)))["assets"]
        if as_of is None:
            await run_in_threadpool(add_trends, market, candidates, selected_league)
        else:
            evidence = await run_in_threadpool(
                intelligence_checkpoint_store.market_trend_evidence,
                asset_ids=tuple(str(row["asset_id"]) for row in candidates),
                league_id=selected_league, as_of=as_of.isoformat(),
            )
            for row in candidates:
                asset_id = str(row["asset_id"])
                row["market_trend"] = trend_service.trend_for_asset(
                    asset_id, None, league_id=selected_league, as_of=as_of.isoformat(),
                    generation=market.semantic_generation, compact=True,
                    evidence=evidence.get(asset_id),
                )
        comparable = [row for row in candidates if (row.get("market_trend") or {}).get("direction") in {"rising", "falling", "stable", "volatile"}]
        risers = sorted(
            (row for row in comparable if row["market_trend"]["direction"] == "rising"),
            key=lambda row: (row["market_trend"].get("magnitude") or 0, str(row["asset_id"])), reverse=True,
        )[:limit]
        fallers = sorted(
            (row for row in comparable if row["market_trend"]["direction"] == "falling"),
            key=lambda row: (row["market_trend"].get("magnitude") or 0, str(row["asset_id"])),
        )[:limit]
        observed_comparison = any(
            (row.get('market_trend') or {}).get('magnitude') is not None
            and not (row.get('market_trend') or {}).get('comparison_reasons')
            for row in candidates
        )
        return jsonable_encoder({
            **market.identity(), "method_version": TREND_METHOD_VERSION,
            "historical_source": "step_2_global_market_memory",
            "biggest_risers": risers, "biggest_fallers": fallers,
            "most_stable": [row for row in comparable if row["market_trend"]["direction"] == "stable"][:limit],
            "most_volatile": [row for row in comparable if row["market_trend"]["direction"] == "volatile"][:limit],
            "availability": "available" if comparable else "unavailable",
            "unavailable_reason": (None if comparable else
                "Dated price comparisons are available, but the retained sample is too limited to classify a trend. Review an asset's observations; no daily history is invented."
                if observed_comparison else
                "At least two compatible dated prices are required; missing history is not unchanged value."),
            "provider_calls": 0, "raw_history_scans": 0,
        })

    def bye_pickups_page(bye_week, market_league, season, from_team, compare_pickup, compare_drop):
        from src.core.intelligence.bye_pickups import compare_pickup_drop
        from src.core.intelligence.league_clock import saved_week
        from src.core.intelligence.lineup_review import lineup_format
        from src.core.intelligence.team_strength import compatible_profile
        from src.core.intelligence.upcoming_byes import read_upcoming_byes
        from src.core.intelligence import pickup_ir_evidence, pickup_roster_space
        from src.ui.upcoming_byes import bye_pickup_panel

        selected_state, selected_league, market_cache = dependencies()
        membership = getattr(current_account(), 'membership', None)
        team_url = '/teams'
        if membership and str(membership.league_id) == str(selected_league) and membership.roster_id:
            team_url = f'/teams/{membership.roster_id}#bye-week-{bye_week}'
        back = f'<p><a class="back ds-action" href="{escape(team_url)}">Back to My Team</a></p>'
        reason = 'This link does not match a confirmed upcoming bye gap for your selected team.'
        data = selected_state.get('data') or {}
        league = data.get('league') or {}
        if (not saved_week(data) and membership and from_team == membership.roster_id
                and str(membership.league_id) == str(selected_league) == market_league == str(league.get('league_id'))
                and str(season) == str(league.get('season'))):
            team = next((t for t in data.get('teams') or [] if t['roster_id'] == from_team), None)
            context = context_resolver() if context_resolver is not None else None
            reader = getattr(context, 'projection', None) or projection_service
            profile = compatible_profile(data, reader.snapshot())
            if team and profile:
                weeks = read_upcoming_byes(profile, league, team, players_fetched_at=data.get('players_fetched_at')) or ()
                row = next((w for w in weeks if w['week'] == bye_week and w['state'] == 'shortfall'), None)
                if row:
                    ownership = PlayerOwnershipIndex(data)
                    if not ownership.complete:
                        reason = 'League ownership is incomplete, so no player can be confirmed unrostered.'
                    elif (row.get('pickups') or {}).get('ownership_generation') != ownership.generation:
                        reason = 'Pickup results are unavailable for this prepared roster snapshot.'
                    elif not row.get('pickup_slots'):
                        reason = 'The gap is confirmed, but the prepared roster cannot establish a legal fit for a pickup.'
                    else:
                        origin = '/market?' + _market_query(bye_week=bye_week, market_league=market_league,
                            season=season, from_team=from_team, availability='day_traders_free_agent')
                        space = pickup_roster_space(league, team)
                        ir = pickup_ir_evidence(
                            league, team, ownership, roster_checked_at=selected_state.get('last_sync'),
                            players_fetched_at=data.get('players_fetched_at'))
                        comparison = {}
                        if 'capacity' in space and space['active'] + len(ir['blockers']) >= space['capacity']:
                            comparison['enabled'] = True
                            pickup = next((item for item in row['pickups']['candidates']
                                           if item['player_id'] == compare_pickup
                                           and ownership.resolve(compare_pickup)['state'] == 'FREE_AGENT'), None)
                            if pickup:
                                comparison['pickup'] = compare_pickup
                                comparison['drop'] = compare_drop
                                active = {str(p['id']): str(p.get('name') or p['id']) for p in team['players']
                                          if p['roster_slot'] in {'Starter', 'Bench'}}
                                basis = row['pickups'].get('drop_basis')
                                if not basis or set(basis['active_ids']) != active.keys():
                                    comparison['note'] = 'A matching target-week roster plan is unavailable. Recheck after league preparation.'
                                else:
                                    choices = {pid: name for pid, name in active.items()
                                               if ownership.resolve(pid, from_team)['state'] == 'OWNED_BY_ME'}
                                    comparison['choices'] = choices
                                    if compare_drop and compare_drop not in choices:
                                        comparison['note'] = 'Choose a confirmed player from an active roster spot.'
                                    elif compare_drop:
                                        comparison['result'] = compare_pickup_drop(row, pickup, compare_drop)
                                        market = market_cache.current()
                                        price = None
                                        if (market is not None and str(market.league_id) == market_league
                                                and market.compatible_prepared_inputs(data) is True):
                                            asset = market.by_id.get(f'player:{compare_drop}') or {}
                                            price = (asset.get('values') or {}).get('market_value')
                                        if (isinstance(price, (int, float)) and not isinstance(price, bool)
                                                and isfinite(price) and 0 <= price <= 1000):
                                            comparison['market_value'] = price
                            elif compare_pickup or compare_drop:
                                comparison['note'] = 'This pickup is unavailable in the current shortlist.'
                        return page('Asset Market', back + bye_pickup_panel(
                            row, ownership, origin=origin, league_id=market_league, roster_id=from_team,
                            roster_space=space, ir_evidence=ir, comparison=comparison, format_=lineup_format(league)))
        return page('Asset Market', back + f'<section class="ux-section"><h2>Week {bye_week} bye cover</h2>'
                    f'<p class="evidence-unavailable">{escape(reason)}</p></section>')

    def market_page(
        request: Request,
        q: str = "", position: str = "", availability: str = "",
        sort: str = "market", direction: str = "desc",
        front_office: int | None = None, selected: str = "",
        offset: int = Query(0, ge=0), limit: int = Query(10, ge=10, le=100),
        bye_week: int | None = Query(None, ge=1, le=18), market_league: str = "",
        season: int | None = None, from_team: int | None = None,
        compare_pickup: str = Query('', max_length=128), compare_drop: str = Query('', max_length=128),
        movement: str = '',
    ) -> HTMLResponse:
        if bye_week is not None:
            return bye_pickups_page(bye_week, market_league, season, from_team, compare_pickup, compare_drop)
        try:
            market = model()
        except HTTPException as exc:
            if not (exc.headers or {}).get('X-DTOS-Market-Refresh') or 'text/html' not in request.headers.get('accept', ''):
                raise
            from src.platform.market_warming import warming_page
            from src.core.sync_status import league_update
            selected_state, selected_league, cache = dependencies()
            snapshot = cache.preparation_status(
                selected_state.get('data') or {}, selected_state, historical_store, selected_league,
            ) if hasattr(cache, 'preparation_status') else None
            context = context_resolver() if context_resolver is not None else None
            return warming_page(request.url.query, headers=exc.headers, snapshot=snapshot,
                                update=league_update(selected_state, selected_league,
                                                     runtime=getattr(context, 'runtime', None)))
        selected_state, selected_league, _cache = dependencies()
        data = selected_state.get("data") or {}
        account = current_account()
        membership = account.membership if account else None
        if front_office is None and membership and membership.league_id == selected_league:
            front_office = membership.roster_id
        ownership = PlayerOwnershipIndex(data)
        league_name = str((data.get("league") or {}).get("name") or "Sleeper League")
        generation = str(market.semantic_generation)
        projection_context = context_resolver() if context_resolver is not None else None
        projection_reader = getattr(projection_context, 'projection', None) or projection_service
        pinned_projection = projection_reader.snapshot()
        pinned_reader = SimpleNamespace(snapshot=lambda: pinned_projection, week_snapshot=projection_reader.week_snapshot)
        projection_key = ((pinned_projection or {}).get('horizon_generation'), data.get('week'),
                          repr(data.get('scoring_settings') or (data.get('league') or {}).get('scoring_settings') or {}))
        trend_revision = trend_service.render_revision()
        route_variant = "market"
        key = (
            route_variant, selected_league, generation, market.dataset_version,
            VERSION, BUILD_NUMBER, league_name, selected_state.get("last_sync"),
            selected_state.get("last_error"), q, position, availability, sort,
            direction, front_office, selected, offset, limit, projection_key, ownership.generation, trend_revision, bool(selected_state.get("last_error")),
        )
        render_cache = home_render_cache if route_variant == "home" else market_render_cache
        body_cache = (
            home_body_render_cache
            if route_variant == "home" else market_body_render_cache
        )
        body_key = (
            route_variant, selected_league, generation, market.dataset_version,
            VERSION, BUILD_NUMBER, q, position, availability, sort,
            direction, front_office, selected, offset, limit, projection_key, ownership.generation, trend_revision, bool(selected_state.get("last_error")),
        )

        def render_body() -> bytes:
            directory_limit = limit
            result = market.search(q, limit, offset=offset, sort=sort, direction=direction,
                                   position=position or None, availability=availability or None,
                                   availability_asset_ids=availability_ids(ownership, availability, q)) if q else market.directory(
                offset=offset, limit=directory_limit, sort=sort, direction=direction,
                position=position or None, availability=availability or None,
                availability_asset_ids=availability_ids(ownership, availability),
            )
            rows = [ownership_row(row, ownership, front_office) for row in (result.get("assets") or result.get("results") or [])]
            add_trends(market, rows, selected_league, compact=False)
            card_projections = player_projection_views(data,
                [str(row.get('asset_id', '')).split(':', 1)[1] for row in rows
                 if str(row.get('asset_id', '')).startswith('player:')], pinned_reader)
            table_rows = []
            market_cards = []
            filters = dict(q=q, position=position, availability=availability,
                           sort=sort, direction=direction, front_office=front_office,
                           selected=None, offset=offset, limit=limit)
            for index, row in enumerate(rows, start=offset + 1):
                values = row.get("values") or {}
                owner = row.get("owner") or {}
                asset_id = str(row["asset_id"])
                active = selected == asset_id
                query = _market_query(**{**filters, "selected": None if active else asset_id})
                detail_query = _market_query(**{**filters, "selected": asset_id})
                owner_label = str((row.get("ownership") or {}).get("label")
                                  or owner.get("team_name") or owner.get("owner") or "Ownership unavailable")
                def shown(name: str) -> str:
                    value = values.get(name)
                    fallback = row.get(name)
                    return available(value if value is not None else fallback)
                display_name = str(row.get("display_name") or "Asset name could not be verified")
                asset_label = (
                    player_summary(
                        player_id=asset_id.removeprefix("player:"),
                        name=display_name,
                        position=str(row.get("position") or ""),
                        nfl_team=str(row.get("nfl_team") or "Free Agent"),
                        context=f'Result #{row.get("result_position") or index}',
                        projection=card_projections.get(asset_id.split(':', 1)[1]),
                    )
                    if asset_id.startswith("player:") else
                    f'<b>{escape(display_name)}</b>'
                )
                table_rows.append(
                    f'''<tr><td>{row.get("result_position") or index}</td><td><a href="/market?{escape(detail_query)}#selected-asset">{asset_label}</a></td><td>{escape(owner_label)}</td><td>{escape(shown("market_value"))}</td><td>{escape(shown("intrinsic_dtos_value"))}</td><td>{escape(shown("contender_value"))}</td><td>{escape(shown("rebuilder_value"))}</td><td>{escape(available(row.get("confidence"), reason="Unavailable"))}</td><td>{escape(available(row.get("agreement"), reason="Unavailable"))}</td><td>{escape(available(row.get("evidence_coverage"), reason="Unavailable"))}</td></tr>'''
                )
                rank = int(row.get("result_position") or index)
                ownership_state = (row.get("ownership") or {}).get("state")
                compact_owner = "Free Agent" if ownership_state == "FREE_AGENT" else owner_label
                if ownership_state == "OWNED_BY_ME":
                    compact_owner = str(owner.get("team_name") or owner.get("owner") or "My Team")
                metadata = " · ".join(filter(None, (row.get("position"), row.get("nfl_team"), compact_owner)))
                if asset_id.startswith("pick:"):
                    pick_context = row.get('pick_context') or {}
                    metadata = " · ".join(item for item in (compact_owner, pick_context.get('tier_label'),
                                                            pick_context.get('price_label')) if item)
                price = values.get("market_value")
                if price is None:
                    price = row.get("market_value")
                evidence_links = ""
                projection_html = ""
                if active:
                    canonical_url = str(row.get("canonical_url") or "")
                    if canonical_url.startswith(("/players/", "/picks/")):
                        origin = "/market?" + detail_query
                        back_query = _market_query(from_market=origin, market_league=selected_league,
                                                   front_office=front_office)
                        label = "View player details" if asset_id.startswith("player:") else "View exact pick"
                        evidence_links = f'<a class="ds-action" href="{escape(canonical_url + "?" + back_query)}">{label}</a>'
                    evidence_links += '<a class="ds-action" href="#selected-asset">More asset evidence</a>'
                    evidence_links = f'<div class="ds-actions market-row-links">{evidence_links}</div>'
                    projection = card_projections.get(asset_id.removeprefix("player:"))
                    if projection:
                        projection_html = (f'<p class="muted">Week {int(projection["week"])} · '
                                           f'Sleeper {escape(projection["display"])}</p>')
                directory_link = ""
                status = ""
                pid = asset_id.removeprefix("player:")
                if asset_id.startswith("player:") and pid in (data.get("players") or {}):
                    from urllib.parse import quote
                    target = "/players/" + quote(pid, safe="")
                    directory_link = target + "?" + _market_query(
                        from_market="/market?" + detail_query, market_league=selected_league,
                        front_office=front_office)
                    status = data["players"][pid].get("injury_status") or ""
                    if active:
                        evidence_links += f'<a class="ds-action" href="{escape(directory_link)}&amp;compare=choose&amp;comparison_league={escape(selected_league)}">Compare players</a>'
                market_cards.append(result_row(
                    player_link=directory_link, status=status,
                    asset_id=asset_id, name=display_name, metadata=metadata,
                    price=shown("market_value").removesuffix(".0") if price is not None else "—",
                    has_price=price is not None, rank=rank, query=query, selected=selected,
                    trend=row.get("market_trend") or {}, projection_html=projection_html,
                    evidence_link=evidence_links,
                ))
            detail = market.detail(selected, front_office) if selected else None
            expanded = ""
            if selected and detail is None:
                # Historical search identities need not exist in the current
                # canonical Market index. Never turn absent detail into pricing
                # or ownership, and never leave the selected link a silent no-op.
                expanded = ('<section class="card" id="selected-asset" tabindex="-1">'
                            '<h2>Asset details unavailable</h2>'
                            '<p>This asset has no detail in the current Market list. '
                            'A historical identity does not establish current pricing or ownership.</p>'
                            '<p><a class="ds-action" href="/market">Browse current Market</a> '
                            '<a class="ds-action" href="/history">Review league history</a></p>'
                            '</section>')
            if detail:
                asset, recommendation = detail["asset"], detail["recommendation"]
                trend = trend_service.trend_for_asset(
                    str(asset["asset_id"]), (asset.get("values") or {}).get("market_value"),
                    league_id=selected_league, as_of=None,
                    generation=market.semantic_generation,
                    current_semantics=current_trend_evidence(market, [asset]).get(str(asset["asset_id"])),
                )
                history = detail.get("history") or {}
                layers = detail.get("value_layers") or {}
                forward_html = ""
                if str(asset['asset_id']).startswith('player:'):
                    selected_projection = player_projection_view(data, str(asset['asset_id']).split(':', 1)[1], pinned_reader)
                    weekly = selected_projection['value']
                    weekly_display = escape(selected_projection['display'])
                    confidence = selected_projection['confidence']
                    confidence_html = "Confidence not measured" if confidence is None else f"{confidence}%"
                    projection_notes = ''.join('<p class="muted">' + escape(plain_reason(selected_projection[key])) + '</p>' for key in ('participation_note', 'eligibility_note') if selected_projection.get(key))
                    projection_reason = escape(plain_reason(selected_projection.get('reason') or 'No matching Sleeper projection is ready for this player and week.'))
                    forward_html = f'<section class="card"><p class="eyebrow">Sleeper Weekly Projection</p><h3>Week {selected_projection["week"]}</h3>'
                    forward_html += (f'<p class="stat">{weekly_display} <small>projected points</small></p>' if weekly is not None else '<p class="evidence-unavailable"><b>Weekly projection unavailable.</b> ' + projection_reason + '</p>')
                    forward_html += projection_notes
                    if selected_projection.get('display_reason'):
                        forward_html += '<p class="muted">Exact Sleeper display precision has not been verified.</p>'
                    forward_html += '<details><summary>Projection sources</summary><p>Sleeper supplies this projection under the selected league’s scoring. A projection does not establish participation.</p>' + (f'<p>Evidence confidence: {confidence_html}.</p>' if confidence is not None else '') + '<p>' + escape(str(selected_projection.get('display_reason') or '')) + '</p></details></section>'

                values = asset.get("values") or {}
                ease = trading_ease(values.get("liquidity_score"), history)
                values_available = any(values.get(name) is not None for name in ("market_value", "intrinsic_dtos_value", "contender_value", "rebuilder_value"))
                value_html = (
                    f'<div class="summary-grid"><article class="metric"><b>{escape(_value(asset, "market_value", layers))}</b><span>Market</span></article><article class="metric"><b>{escape(_value(asset, "intrinsic_dtos_value", layers))}</b><span>Intrinsic</span></article><article class="metric"><b>{escape(_value(asset, "contender_value", layers))}</b><span>Contender</span></article><article class="metric"><b>{escape(_value(asset, "rebuilder_value", layers))}</b><span>Rebuilder</span></article></div>'
                    if values_available else
                    '<div class="evidence-unavailable"><b>Current market values are unavailable.</b><br>We could not verify a current price for this asset in your league format.</div>'
                )
                trade_href = "/trades" if front_office is None else f"/trades?front_office={front_office}"
                milestone_html = "".join(
                    f'<li>{escape(name.replace("_", " ").title())}: {float(row["change"]):+,.2f} Market points since {cx.exact_time(row["observed_at"])}</li>'
                    for name, row in trend["milestones"].items()
                )
                trend_heading = (str(trend['direction']).replace('_', ' ').upper() + ' · ' + trend['confidence'].upper() + ' CONFIDENCE'
                                 if trend['direction'] in ('rising', 'falling', 'stable', 'volatile') else 'Not enough comparable price history')
                supported_difference = not trend.get('comparison_reasons') and trend.get('magnitude') is not None
                trend_classification_note = ''
                if supported_difference and trend['direction'] == 'insufficient_evidence':
                    trend_heading = 'Observed price comparison'
                    trend_classification_note = '<p>More evidence is needed to classify the trend. A supported price difference is shown separately.</p>'
                trend_html = f'''<section class="card"><p class="eyebrow">Observed Market Trend</p><h3>{escape(trend_heading)}</h3><p>{_trend_observation_summary(trend)}</p>{f'<ul>{milestone_html}</ul>' if milestone_html else '<p class="muted">No supported milestone comparison is available yet.</p>'}<p class="muted">Recorded observations only; no daily prices are invented.</p></section>'''
                from src.ui.canonical_production import production_panel
                production_html = production_panel((detail.get('valuation') or {}).get('canonical_production'), refresh_failed=bool(selected_state.get('last_error')))
                scope_detail = {'historical_to_current': 'Historical to current publication',
                                'history_only': 'Historical observations only'}.get(
                    trend.get('comparison_scope'), 'No supported comparison')
                trend_html += '<p>Comparison scope: ' + escape(scope_detail) + '</p>'
                trend_html += trend_classification_note + _trend_checkpoint_details(trend)
                trend_html += _trend_boundary_notice(trend)
                from services.asset_explanations import market_explanation
                from src.ui.explanations import explanation_panel
                trend_html += explanation_panel(market_explanation(detail, trend, league_id=selected_league))
                ownership_html = player_actions_html(ownership.resolve(str(asset["asset_id"]).split(":", 1)[1], front_office), str(asset["asset_id"]).split(":", 1)[1], front_office) if str(asset["asset_id"]).startswith("player:") else ""
                dossier_url = asset["canonical_url"]
                if dossier_url.startswith(("/players/", "/picks/")):
                    origin = "/market?" + _market_query(q=q, position=position, availability=availability, sort=sort, direction=direction, front_office=front_office, selected=selected, offset=offset, limit=limit)
                    dossier_url += "?" + urlencode({"from_market": origin, "market_league": selected_league, **({"front_office": front_office} if front_office is not None else {})})
                asset_label = 'Open player' if str(asset['asset_id']).startswith('player:') else 'Open pick'
                market_value = available(values.get("market_value"), reason="No supported price is available for this asset.")
                expanded = f'''<section class="card" id="selected-asset" tabindex="-1"><p class="eyebrow">Asset details</p><h2>{escape(asset["display_name"])}</h2><p>{escape(str(asset.get("position") or asset["asset_type"]))} · {escape(str(asset.get("nfl_team") or "No NFL team"))}</p>{ownership_html}<p><b>Market value:</b> {escape(market_value)}</p>{forward_html}{production_html}<p><a class="ds-action" href="{escape(dossier_url)}">{asset_label}</a> · <a class="ds-action" href="{trade_href}">Open Trade Center</a></p><details><summary>Valuation and source evidence</summary>{value_html}{market_fact_html(asset.get("market_fact"))}{ease}{_market_guidance(recommendation, asset["historical_availability"])}</details><details class="technical-details"><summary>Saved evidence coverage</summary><p>Historical evidence records: {len(history.get("events") or history.get("ownership_intervals") or [])}</p><p>Market prices and recorded outcomes use separate sources. See the date on each supported price.</p></details></section><details><summary>Observed trends and comparison details</summary>{trend_html}</details>'''

            def options(values: Any, selected_value: str) -> str:
                return "".join(
                    f'<option value="{value}" {"selected" if selected_value == value else ""}>{label}</option>'
                    for value, label in values
                )
            trend_available = any((row.get("market_trend") or {}).get("direction") in {"rising", "falling", "stable", "volatile"} for row in rows)
            observed_comparison = any(
                (row.get('market_trend') or {}).get('magnitude') is not None
                and not (row.get('market_trend') or {}).get('comparison_reasons')
                for row in rows
            )
            if trend_available:
                movers_html = '<div class="card"><p>Saved dated prices support the changes below. Open an asset to inspect its price history.</p><a href="#market-roster-movement">Review price movement →</a></div>'
            elif observed_comparison:
                movers_html = ('<div class="card"><b>Dated price comparisons are available.</b>'
                               '<p>More observations are needed to classify a trend. Open an asset to review its retained evidence.</p></div>')
            else:
                movers_html = '<div class="evidence-unavailable"><b>Not enough comparable price history yet.</b><br>A change needs two prices from different times on the same scale. Missing observations do not mean values stayed the same.</div>'
            front_office_input = (
                f'<input type="hidden" name="front_office" value="{front_office}">'
                if front_office is not None else ""
            )
            previous_query = _market_query(q=q, position=position, availability=availability, sort=sort, direction=direction, front_office=front_office, offset=max(0, offset-limit), limit=limit)
            next_query = _market_query(q=q, position=position, availability=availability, sort=sort, direction=direction, front_office=front_office, offset=offset+limit, limit=limit)
            total = result.get("total", result.get("count", 0))
            pagination = []
            if offset > 0:
                pagination.append(f'<a href="/market?{escape(previous_query)}">Previous</a>')
            if offset + len(rows) < total:
                pagination.append(f'<a href="/market?{escape(next_query)}">Next page →</a>')
            if q or position or availability:
                browse_query = _market_query(front_office=front_office, limit=limit)
                pagination.append(f'<a href="/market?{escape(browse_query)}">Browse all assets</a>')
            pagination_html = " · ".join(pagination)
            empty_html = '<b>End of these results.</b>Use Previous or Browse all assets.' if total and offset >= total else '<b>No matching assets.</b>Adjust the current market filters.'
            ownership_notice = '<p class="evidence-unavailable">Current roster evidence is incomplete. Owner and free-agent filters may miss players.</p>' if (availability or re.search(r'\b(?:free[ -]+agents?|taxi)\b', q, re.I)) and not ownership.complete else ''
            current_query = _market_query(**{**filters, "selected": selected or None})
            mode = mode_links("/market?" + current_query, "/account/my-dtos?" + urlencode({
                "from_market": "/market?" + current_query, "market_league": selected_league,
            }))
            position_tabs = []
            for value, label in POSITIONS:
                tab_query = _market_query(**{**filters, "position": value, "offset": 0})
                choice = ' aria-current="true"' if position == value else ''
                position_tabs.append(f'<a class="ds-action" href="/market?{escape(tab_query)}"{choice}>{label}</a>')
            controls_hint = " · filters applied" if availability or sort != "market" or direction != "desc" else ""
            trading_sort = '<option value="liquidity" disabled' + (' selected' if sort == 'liquidity' else '') + '>Ease of trading (no scores)</option>'
            trading_sort_note = ('<p role="status">Ease of trading has no scores. Choose another sort to compare assets.</p>'
                                 if sort == 'liquidity' else '')
            form = f'''<form class="market-filters market-search-form" method="get" action="/market" aria-label="Asset Market filters">
                <h3 class="market-visually-hidden">Find players or picks</h3>
                <div class="market-search-row"><label for="market-search" class="market-visually-hidden">Player or pick</label>
                <input type="search" id="market-search" name="q" value="{escape(q)}" placeholder="Search players or picks">
                <button class="btn" type="submit">Search market</button></div>
                <nav class="market-position-tabs" aria-label="Market positions">{"".join(position_tabs)}</nav>
                {trading_sort_note}
                <details class="market-filter-field market-more-filters"><summary>Ownership and sorting{controls_hint}</summary>
                  <div class="market-filter-controls">
                    <div><label for="market-position">Position</label><select id="market-position" name="position">
                    {options(POSITIONS, position)}</select></div>
                    <div><label for="market-availability">Availability</label><select id="market-availability" name="availability">
                    <option value="">All</option>{options((("rostered","Rostered"),("day_traders_free_agent","Free Agents"),("taxi","Taxi"),("retired","Retired"),("owned_pick","Picks")), availability)}</select></div>
                    <div><label for="market-sort">Sort</label><select id="market-sort" name="sort">
                    {options((("market", "Market value"), ("intrinsic", "DTOS value"), ("contender", "Win Now value"), ("rebuilder", "Rebuild value"), ("confidence", "Price confidence"), ("risk", "Risk")), sort)}{trading_sort}</select></div>
                    <div><label for="market-direction">Direction</label><select id="market-direction" name="direction">
                    {options((("desc","Highest first"),("asc","Lowest first")), direction)}</select></div>
                  </div>
                  <p class="muted">Sorting only changes this list. Your saved rankings stay the same.</p>
                  <button type="submit" class="btn">Apply filters</button>
                </details><input type="hidden" name="limit" value="{limit}">{front_office_input}</form>'''
            display_rows = (
                '<div class="market-row-columns" aria-hidden="true"><span>Asset</span><span>Value</span>'
                '<span>Change</span><span></span></div>'
                + ''.join(market_cards)
            ) if market_cards else f'<div class="ds-empty">{empty_html}</div>'
            body = f'''<div class="market-directory" data-market-dataset="{escape(market.dataset_version[:12])}">{mode}{form}<!--market-opportunity-links-->
                <section id="market-results" class="market-results" aria-labelledby="market-results-heading">
                <div class="market-results-intro"><h2 id="market-results-heading">{"Search results" if q else "Market assets"}</h2>
                <span>{total} matching {"asset" if total == 1 else "assets"}</span></div>{ownership_notice}
                <div class="market-list">{display_rows}</div><p class="muted market-movement-key">A dash means no comparable change data. Zero means the compared price stayed the same.</p><nav aria-label="Market pagination">{pagination_html}</nav>
                <details class="technical-details"><summary>Full market evidence table</summary><div class="ds-table-wrap" tabindex="0" role="region" aria-label="Full Market evidence"><table><caption>Filtered asset results · order is not a dynasty rank</caption><thead><tr><th>Result</th><th>Asset</th><th>Owner</th><th>Market</th><th>Intrinsic</th><th>Contender</th><th>Rebuilder</th><th>Confidence</th><th>Agreement</th><th>Evidence</th></tr></thead><tbody>{''.join(table_rows) or '<tr><td colspan="10">No assets match these filters.</td></tr>'}</tbody></table></div></details>
                </section><section class="ux-section" id="market-movers"><div class="ux-section-head">
                <h2>Market Movement</h2><p>Changes supported by saved dated prices</p></div>
                {movers_html}<!--owned-market-movement-slot--><!--market-roster-movement-slot--></section>{expanded}
                <details class="market-view-evidence"><summary>About Neutral and Custom values</summary>
                <p class="muted">Neutral Market and Custom values stay separate. DTOS shows a price only when it can verify one. Open My DTOS to see your saved rankings and Custom values.</p>
                <p><a href="/api/market/trending" download="dtos-market-movement.json">Download Market movement data</a></p></details></div>'''
            # Keep a tiny neutral sample with the existing bounded byte cache.
            # No extra directory/trend read or personalized state on cache hits.
            from services.market_roster_relevance import movement_inputs
            return json.dumps([body, movement_inputs(rows, selected)], separators=(",", ":")).encode("utf-8")

        def render() -> bytes:
            return body_cache.get_or_build(
                body_key, generation, render_body,
            )

        # Shared caches must never retain account chrome or session CSRF fields.
        body, movement_rows = json.loads(render_cache.get_or_build(key, generation, render))
        # Personalized reasons and evidence tokens never enter shared HTML caches.
        # Reuse the cached neutral sample; no catalog clone or new runtime owner.
        from services.market_roster_relevance import movement_view
        from src.ui.market_roster_relevance import movement_panel
        relevance = movement_view(data, movement_rows, front_office, ownership,
            market_data=getattr(market, 'data', data), snapshot=pinned_projection,
            reader=projection_reader, selected=selected)
        if '<!--market-active-relevance-->' in body:
            resolved = ownership.resolve(selected[7:], front_office) if selected.startswith("player:") else {}
            ownership_reason = resolved.get("reason") if resolved.get("state") == "UNKNOWN" else ""
            body = body.replace('<!--market-active-relevance-->', row_evidence(relevance, ownership_reason), 1)
        body = body.replace('<!--market-roster-movement-slot-->', movement_panel(relevance,
            dict(q=q, position=position, availability=availability, sort=sort,
                 direction=direction, front_office=front_office, offset=offset, limit=limit)), 1)
        roster_html = ''
        if membership and membership.league_id == selected_league and membership.roster_id == front_office:
            roster_query = dict(q=q, position=position, availability=availability, sort=sort,
                                direction=direction, front_office=front_office, offset=offset, limit=limit)
            if movement == 'roster':
                from services.market_roster_relevance import owned_market_rows

                owned = owned_market_rows(data, market, ownership, front_office, selected_league)
                if owned is None:
                    roster_html = '<p>Current roster ownership could not be verified for this Market view.</p>'
                else:
                    rows, unresolved = owned
                    add_trends(market, rows, selected_league, compact=False)
                    roster_html = _owned_movement_panel(rows, unresolved, roster_query)
            else:
                href = '/market?' + _market_query(**roster_query, movement='roster') + '#owned-market-movement'
                roster_html = f'<p><a class="ds-action" href="{escape(href)}">View my roster price history</a></p>'
        if membership and membership.league_id == selected_league:
            shortcuts = '<div class="ds-actions"><a class="ds-action" href="/market/opportunities">Opportunities</a><a class="ds-action" href="/market/opportunities?scope=watch">Watchlist</a></div>'
            body = body.replace('<!--market-opportunity-links-->', shortcuts, 1)
        body = body.replace('<!--owned-market-movement-slot-->', roster_html, 1)
        selected_state, selected_league, cache = dependencies()
        if hasattr(cache, 'preparation_status'):
            observed = cache.preparation_status(
                selected_state.get('data') or {}, selected_state, historical_store, selected_league,
            )
            if observed['state'] == 'stale' or (
                observed['state'] not in {'ready', 'empty'} and observed.get('retained')
                and cache.current() is market
            ):
                from src.core.history_context.timestamps import canonical_utc_timestamp
                prepared_at = canonical_utc_timestamp(market.generated_at)
                freshness = f' Updated {escape(readable_time(prepared_at))}.' if prepared_at else ''
                freshness_detail = ('<details><summary>Exact update time</summary><p>' + cx.exact_time(prepared_at) + '</p></details>') if prepared_at else ''
                from services.market_preparation import presentation
                explanation = (presentation(observed)['message'] if observed['state'] == 'stale' else
                    'These prices are from the last successful update. New matching prices are not ready; current ownership is shown separately.')
                body = (
                    '<p class="evidence-unavailable" role="status"><b>Last successful Market available.</b> '
                    + explanation
                    + freshness + ' Custom ranking limitations are shown separately.</p>' + freshness_detail + body
                )
        return page("Asset Market", body)

    router.add_api_route("/market", market_page, methods=["GET"], response_class=HTMLResponse)
    return router
