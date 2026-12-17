"""DTOS health, API, and synchronization routes."""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse

from src.core.sync_status import synchronization_warning

from app_metadata import BUILD_NUMBER, VERSION, deployment_metadata
from src.core.intelligence.serialization import recommendation_contract
from services.asset_intelligence import player_asset_index
from src.core.data_platform import data_platform
from src.core.intelligence import intelligence_orchestrator
from src.platform.observability import environment_summary, runtime_metrics
from config import DURABLE_HISTORY_REQUIRED, HISTORY_STORAGE_ROOT, METADATA_DATABASE_FILE
from src.core.historical_memory.storage import validate_historical_storage

historical_storage_status = validate_historical_storage(
    database=METADATA_DATABASE_FILE, root=HISTORY_STORAGE_ROOT,
    required=DURABLE_HISTORY_REQUIRED,
)


EnsureFresh = Callable[[], Awaitable[None]]
RequireData = Callable[[], dict[str, Any]]
SyncSleeper = Callable[..., Awaitable[dict[str, Any]]]


def create_api_router(
    *,
    ensure_fresh: EnsureFresh,
    require_data: RequireData,
    sync_sleeper: SyncSleeper,
    state: dict[str, Any],
    league_id: str,
    league_resolver: Callable[[], str] | None = None,
) -> APIRouter:
    """Create system routes using shared application dependencies."""
    router = APIRouter()

    def selected_league() -> str:
        return league_resolver() if league_resolver else league_id

    def public_identity() -> dict[str, Any]:
        # Explicit public allowlist: no league facts, source errors, paths,
        # runtime counters, worker state or historical preparation queries.
        return {"version": VERSION, "build": BUILD_NUMBER, "deployment": deployment_metadata()}

    @router.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ready" if runtime_metrics.ready else "starting",
                             **public_identity()}, status_code=200 if runtime_metrics.ready else 503,
                            headers={"Cache-Control": "no-store"})

    @router.get("/health/live")
    async def health_live() -> JSONResponse:
        return JSONResponse({"status": "alive", "version": VERSION}, headers={"Cache-Control": "no-store"})

    @router.get("/health/ready")
    async def health_ready() -> JSONResponse:
        return JSONResponse({"status": "ready" if runtime_metrics.ready else "not_ready",
                             **public_identity(),
                             "reason": "Application ready." if runtime_metrics.ready else "Application is not ready."},
                            status_code=200 if runtime_metrics.ready else 503,
                            headers={"Cache-Control": "no-store"})

    @router.get("/api/status")
    async def api_status() -> JSONResponse:
        return JSONResponse({"status": "ready" if runtime_metrics.ready else "starting",
                             **public_identity()}, headers={"Cache-Control": "no-store"})

    @router.get("/api/platform/health")
    async def platform_health() -> JSONResponse:
        return JSONResponse({"version": VERSION, "runtime": runtime_metrics.health(), "configuration": environment_summary(), "data_platform": data_platform.health(), **intelligence_orchestrator.health(state)})

    @router.get("/api/data/providers")
    async def data_providers() -> JSONResponse:
        from dataclasses import asdict
        from fastapi.encoders import jsonable_encoder
        return JSONResponse(jsonable_encoder({"providers": [asdict(provider.metadata) for provider in data_platform.registry.providers()], "health": data_platform.health()}))

    @router.get("/api/data/health")
    async def data_health() -> JSONResponse:
        return JSONResponse(data_platform.health())

    @router.get("/api/data/history/{category}/{key}")
    async def data_history(category: str, key: str) -> JSONResponse:
        from dataclasses import asdict
        from fastapi.encoders import jsonable_encoder
        return JSONResponse(jsonable_encoder({"key": key, "category": category, "snapshots": [asdict(row) for row in data_platform.warehouse.history(key, category)]}))

    @router.get("/api/data/trend/{category}/{key}")
    async def data_trend(category: str, key: str) -> JSONResponse:
        from dataclasses import asdict
        return JSONResponse(asdict(data_platform.trend(key, category)))

    @router.get("/api/data/consensus/{category}/{key}")
    async def data_consensus(category: str, key: str) -> JSONResponse:
        from dataclasses import asdict
        from fastapi.encoders import jsonable_encoder
        data = state.get("data") or {}
        context = {"asset": (data.get("players") or {}).get(key, {}), "market_data": data.get("market_data") or {}, "namespace": f"{selected_league()}:api"}
        mode = "online" if context["market_data"].get("providers") else "offline"
        return JSONResponse(jsonable_encoder(asdict(data_platform.aggregate(category, key, context, mode=mode))))

    @router.get("/api/data/{category}/{key}")
    async def unified_data(category: str, key: str) -> JSONResponse:
        from dataclasses import asdict
        from fastapi.encoders import jsonable_encoder
        data = state.get("data") or {}
        context = {"asset": (data.get("players") or {}).get(key, {}), "market_data": data.get("market_data") or {}, "namespace": f"{selected_league()}:api"}
        mode = "online" if context["market_data"].get("providers") else "offline"
        rows = [asdict(data_platform.fetch(provider.metadata.name, key, context, mode=mode)) for provider in data_platform.registry.providers(category)]
        return JSONResponse(jsonable_encoder({"key": key, "category": category, "sources": rows}))

    @router.post("/api/data/refresh/{category}")
    async def refresh_data(category: str, key: str | None = None, provider: str | None = None) -> JSONResponse:
        from dataclasses import asdict
        from fastapi.encoders import jsonable_encoder
        data = state.get("data") or {}
        keys = (key,) if key else tuple(player_asset_index(data))[:100]
        context = {"market_data": data.get("market_data") or {}, "namespace": f"{selected_league()}:refresh"}
        return JSONResponse(jsonable_encoder({"results": [asdict(row) for row in data_platform.refresh(category, context, keys, provider_name=provider)]}))

    @router.get("/api/intelligence")
    async def unified_intelligence(front_office: int | None = None) -> JSONResponse:
        await ensure_fresh()
        data = require_data()
        teams = data.get("teams") or []
        valid_ids = {int(team.get("roster_id") or 0) for team in teams}
        roster_id = front_office if front_office in valid_ids else min(valid_ids)
        result = intelligence_orchestrator.analyze(data, roster_id)
        from dataclasses import asdict
        from fastapi.encoders import jsonable_encoder
        market_summary = {
            "available_assets": sum(item.consensus.value is not None for item in result.market.assets.values()),
            "opportunities": [asdict(item) for item in result.market.opportunities],
            "provider_health": result.market.provider_health,
            "offline": result.market.offline,
        }
        return JSONResponse(jsonable_encoder({"active_front_office": roster_id, "competitive_window": asdict(result.decision.competitive_window), **recommendation_contract(result.recommendation, result.brain_decision), "market": market_summary, "player_values": {key: asdict(value) for key, value in result.player_values.items()}, "roster": asdict(result.roster), "league_intelligence": asdict(result.league), "timings_ms": result.timings_ms, "cache_hit": result.cache_hit}))

    @router.get("/api/league")
    async def api_league(include_players: bool = False) -> JSONResponse:
        await ensure_fresh()
        source = require_data()
        data = source.copy()
        from src.core.intelligence.league_scope import scoped_evidence
        manager_rejected = 0
        for field in ('front_office_evidence', 'gm_behavioral_intelligence'):
            if field in data:
                admitted = scoped_evidence(source, field)
                data[field] = admitted.rows
                manager_rejected += admitted.rejected
        data.pop('_manager_evidence_publication', None)
        data['manager_evidence_qualification'] = {
            'rejected_products': manager_rejected,
            'meaning': 'Only compatible current-manager products are included; franchise history remains separate.'}
        data.pop("players", None)
        brain = data.get("valuation_intelligence")
        if isinstance(brain, dict):
            data["valuation_intelligence"] = {
                key: brain.get(key)
                for key in (
                    "application_version", "application_build", "commit",
                    "schema_version", "generated_at", "availability",
                    "asset_count", "summary", "safety",
                )
            }
            data["valuation_intelligence"]["diagnostics"] = {
                key: len(value) if isinstance(value, list) else value
                for key, value in (brain.get("diagnostics") or {}).items()
            }
            data["valuation_intelligence"]["canonical_endpoints"] = {
                "assets": "/api/brain/assets/{asset_id}",
                "timeline": "/api/brain/timeline/{asset_id}",
                "health": "/api/brain/health",
                "migration": "/api/brain/migration",
            }
        data.pop("valuation_intelligence_timeline", None)
        if include_players:
            data["players"] = player_asset_index(require_data())
        return JSONResponse(data)

    @router.get("/api/players")
    async def api_players() -> JSONResponse:
        """List cached rostered players with canonical dossier URLs."""
        await ensure_fresh()
        players = player_asset_index(require_data())
        return JSONResponse({"count": len(players), "players": players})

    @router.get("/api/players/{player_id}/intelligence")
    async def api_player_intelligence(player_id: str) -> JSONResponse:
        import asyncio
        from services.global_evidence import canonical_player_evidence
        from fastapi.encoders import jsonable_encoder
        await ensure_fresh()
        data = require_data()
        if str((data.get("league") or {}).get("league_id") or "") != str(selected_league()):
            return JSONResponse({"detail": "Selected league context is not ready"}, status_code=503)
        try:
            from src.platform.league_context import current_league_context
            from src.core.projection_intelligence import projection_service
            active = current_league_context()
            report = data_platform.player_report(player_id, data,
                projection_service=active.projection if active else projection_service)
        except KeyError:
            return JSONResponse({"detail": "Player not found"}, status_code=404)
        from src.core.player_ownership import PlayerOwnershipIndex
        from src.platform.account_context import current_account
        account = current_account()
        roster_id = account.membership.roster_id if account and account.membership else None
        report["ownership"] = PlayerOwnershipIndex(data).resolve(player_id, roster_id)
        report["canonical_evidence"] = await asyncio.to_thread(
            canonical_player_evidence, player_id, data, expected_league_id=selected_league(),
        )
        return JSONResponse(jsonable_encoder(report))

    @router.post("/sync")
    async def manual_sync(request: Request):
        refresh_for = request.query_params.get("refresh_for")
        if refresh_for is not None and refresh_for != selected_league():
            raise HTTPException(409, "Your selected league changed. Open the league you want to update.")
        requested_scope = request.scope.get("dtos_lineup_recheck")
        if requested_scope:
            from services.matchup_season import lineup_recheck_context
            from src.platform.account_context import current_account
            from src.platform.lifecycle import HeavyWorkDeferred
            from src.platform.runtime_errors import PRIVATE_HEADERS, log_sync_failure, runtime_error_response

            account = current_account()
            before = lineup_recheck_context(state.get("data") or {}, account)
            if not before or before["scope"] != requested_scope:
                return JSONResponse({"status": "scope_changed"}, status_code=409, headers=PRIVATE_HEADERS)
            try:
                await sync_sleeper(force_players=False)
            except HeavyWorkDeferred:
                return runtime_error_response(503, deferred=True)
            except Exception as error:
                log_sync_failure(error, operation="lineup_recheck")
                return runtime_error_response(503)
            if state.get("preparation_state") == "waiting_for_capacity":
                return runtime_error_response(503, deferred=True)
            if state.get("last_error") or state.get("preparation_state") == "failed":
                return runtime_error_response(503)
            after = lineup_recheck_context(state.get("data") or {}, account)
            if not after or after["scope"] != requested_scope:
                return JSONResponse({"status": "scope_changed"}, status_code=409, headers=PRIVATE_HEADERS)
            observed = after["observed_at"]
            if not observed or (before["observed_at"] and observed <= before["observed_at"]):
                return JSONResponse({"status": "not_updated"}, status_code=503, headers=PRIVATE_HEADERS)
            return JSONResponse({"status": "updated", **after}, headers=PRIVATE_HEADERS)
        await sync_sleeper(force_players=False)
        if "application/json" in request.headers.get("accept", ""):
            if state.get('preparation_state') == 'waiting_for_capacity':
                from src.platform.runtime_errors import runtime_error_response
                return runtime_error_response(503, deferred=True)
            return JSONResponse(
                {
                    "ok": state.get("last_error") is None,
                    "last_sync": state.get("last_sync"),
                    "error": synchronization_warning(state) if state.get("last_error") else None,
                }
            )
        return RedirectResponse(url="/", status_code=303)

    return router
