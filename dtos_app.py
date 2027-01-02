"""DTOS FastAPI application setup and router registration."""
from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from contextvars import ContextVar
from html import escape
from math import isfinite
from time import monotonic, perf_counter
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from src.core.sync_status import league_update, synchronization_warning
from src.ui.league_sync_status import LEAGUE_SYNC_STATUS_CSS, league_status_summary
from src.ui.customer_experience import exact_time, readable_time

from app_metadata import APPLICATION_NAME, VERSION
from config import (
    ACCOUNT_DATABASE_FILE, AUTH_REQUIRED, BACKGROUND_START_DELAY,
    HISTORY_STORAGE_ROOT, MAX_WARM_LEAGUE_RUNTIMES, METADATA_DATABASE_FILE,
    SYNC_MINUTES,
)
from routes.accounts import create_accounts_router
from routes.api import create_api_router
from routes.audit import create_audit_router
from routes.crawl import create_crawl_router
from routes.draft import create_draft_router
from routes.front_offices import create_front_offices_router
from routes.fois import create_fois_router
from routes.hq import create_hq_router
from routes.history import create_history_router
from routes.home import create_home_router
from routes.historical_assets import create_historical_assets_router
from src.core.historical_memory.read_model import configure_ownership_observation_reader
from routes.inspect import create_inspection_router
from routes.operations_inspect import create_operations_inspection_router
from src.platform.inspection_security import OperationalInspectionBoundary
from routes.intelligence_memory import create_intelligence_memory_router
from routes.league_runtime import create_league_runtime_router
from routes.matchups import create_matchups_router
from routes.weekly_report import create_weekly_report_router
from routes.market import create_market_router
from routes.personal_rankings import create_personal_rankings_router
from routes.public_entry import create_public_entry_router
from routes.settings import create_settings_router
from services.league_sync_status import settings_status
from routes.teams import create_teams_router
from routes.trades import create_trades_router
from routes.trade_shortlist import create_trade_shortlist_router
from routes.transactions import create_transactions_router
from routes.valuation import create_valuation_router
from routes.projections import create_projections_router
from services.sleeper import (
    LEAGUE_ID,
    STATE,
    ensure_data_fresh,
    load_cache,
    league_cache_file,
    start_sleeper_sync as _start_sleeper_sync,
    sync_sleeper as _sync_sleeper,
    sync_sleeper_league,
    sync_transactions,
)
from services.history import (
    direct_fetch,
    history_progress_contracts,
    start_background_backfill,
)
from services.fois import fois_service, storage_summary as fois_storage_summary
from src.core.fois import FOIS_MODEL_VERSION
from src.platform.fois_admission import (
    FOISMemoryDeferred,
    WORKING_RESERVE_BYTES as FOIS_WORKING_RESERVE_BYTES,
    SAFETY_MARGIN_BYTES as FOIS_SAFETY_MARGIN_BYTES,
)
from src.platform.operational_inspection import identity as inspection_identity
from src.platform.restoration_preflight import restoration_preflight as read_restoration_preflight
from src.core.fois.process_execution import (
    shutdown_fois_executor,
    warm_fois_executor,
)
from src.core.asset_market import AssetMarketCache, asset_market_cache
from src.core.asset_market.resource_diagnostics import (
    disk_health, resource_diagnostics, runtime_component_sizes,
)
from src.core.league_runtime import (
    CanonicalLeagueContext, LeagueRuntime, LeagueRuntimeError, LeagueRuntimeManager, RuntimeState,
)
from src.core.accounts import AccountService, AccountStore
from src.core.brain import BrainService
from src.core.history_context import (
    canonical_history_store, legacy_access_guard, minimal_metadata_store,
)
from src.core.projection_intelligence import projection_service
from src.core.projection_intelligence.service import ProjectionService
from src.core.intelligence_memory import historical_trade_resolution_service
from src.platform.observability import (
    install_observability,
    mark_startup_complete,
    monitor_event_loop_lag,
    runtime_metrics,
)
from src.platform.request_diagnostics import diagnosed
from src.platform.memory_attribution import memory_attribution
from src.platform.market_warming import AssetMarketWarmingMiddleware
from src.platform.lifecycle import lifecycle_coordinator
from src.platform.league_context import (
    LeagueContextMiddleware, RuntimeStateProxy, current_league_context,
)
from src.platform.account_context import AccountContextMiddleware, current_account
from config import DURABLE_HISTORY_REQUIRED
from src.core.historical_memory.storage import validate_historical_storage
from src.core.intelligence_memory import (
    intelligence_checkpoint_store, sleeper_season_cache,
)
from src.ui import DESIGN_SYSTEM_CSS, manager_navigation, page_header, secondary_navigation
from routes.navigation import create_navigation_router
from routes.market_preparation import create_market_preparation_router
from services.market_preparation import observe_resident_market

historical_storage_status = validate_historical_storage(
    database=METADATA_DATABASE_FILE, root=HISTORY_STORAGE_ROOT,
    required=DURABLE_HISTORY_REQUIRED,
)

_PROCESS_STARTED = perf_counter()
_INSPECTION_REQUEST: ContextVar[bool] = ContextVar("dtos_inspection_request", default=False)
_MULTI_LEAGUE_IMPORT_ENABLED = (
    os.getenv("DTOS_MULTI_LEAGUE_IMPORT_ENABLED", "0").strip().casefold()
    in {"1", "true", "yes", "on"}
)
intelligence_heavy_lock = asyncio.Lock()
account_store = AccountStore(ACCOUNT_DATABASE_FILE)
account_service = AccountService(account_store)


@diagnosed('fois_coordination', activate=True, memory=True)
async def _generate_fois_coordinated(data: dict[str, Any]) -> tuple[Any, ...]:
    """Run FOIS as one lifecycle-heavy flight without overlapping other phases."""
    async with intelligence_heavy_lock:
        reservation = asyncio.create_task(asyncio.to_thread(lifecycle_coordinator.reserve_fois_generation))
        try:
            await asyncio.shield(reservation)
        except asyncio.CancelledError as cancellation:
            # Cancelling a waiter cannot cancel a queued Condition acquisition.
            # Drain it before releasing ownership, including repeated cancels.
            try:
                while not reservation.done():
                    try:
                        await asyncio.shield(reservation)
                    except asyncio.CancelledError:
                        continue
                reservation.result()
            finally:
                lifecycle_coordinator.release_fois_generation()
            raise cancellation
        try:
            return await fois_service.generate(data)
        finally:
            lifecycle_coordinator.release_fois_generation()


@diagnosed('runtime_publication')
def _publish_runtime_context(
    runtime: LeagueRuntime, projections: ProjectionService,
) -> CanonicalLeagueContext:
    """Publish one complete canonical consumer context atomically."""
    data = runtime.state.get("data") or {}
    brain = BrainService(data)
    market = runtime.market_context or AssetMarketCache(
        resource_context_provider=_resource_context_snapshot,
    )
    context = CanonicalLeagueContext(
        runtime=runtime,
        historical_store=canonical_history_store,
        projection=projections,
        brain=brain,
        market=market,
        fois_state=(
            "retained" if fois_service.repository.league(
                runtime.league_id, FOIS_MODEL_VERSION,
            ) else "pending"
        ),
    )
    runtime.projection_context = projections
    runtime.brain_context = brain
    runtime.market_context = market
    runtime.fois_context = fois_service
    context.refresh_generations()
    runtime.canonical_context = context
    # Cached restoration and startup publish here without running a Sleeper
    # sync. Register the same owned source reference for canonical history too;
    # context.close() releases it by identity on eviction. No source reads or
    # historical reconstruction are initiated by this publication.
    if data:
        canonical_history_store.update_current(runtime.league_id, data)
    return context


async def _remember_names(state) -> None:
    data, observed = state.get("data"), state.get("last_sync")
    if data and observed and not state.get("last_error") and not state.get("syncing"):
        from sqlite3 import Error

        try:
            await asyncio.to_thread(account_store.remember_franchise_names, data, observed)
        except Error:
            runtime_metrics.mark_background("franchise_names", "failed")


@diagnosed('runtime_hydration', activate=True, memory=True)
async def _hydrate_league_runtime(
    runtime: LeagueRuntime, *, prepare_history: bool = True,
) -> dict[str, Any]:
    """Hydrate one requested league without replacing the configured default."""
    if not runtime.state.get('data'):
        from services.league_preparation import restore_cached_runtime_owned
        from src.platform.account_context import current_account
        account = current_account()
        membership = account.membership if account is not None else None
        season = (membership.season if membership is not None
                  and membership.league_id == runtime.league_id else None)

        def publish_cached(selected):
            projection = ProjectionService(
                league_id=selected.league_id, scoring_profile_id=selected.scoring_profile,
            )
            projection.restore_into(selected.state['data'])
            context = _publish_runtime_context(selected, projection)
            context.history_state = 'partial'

        restored = await restore_cached_runtime_owned(
            runtime, publish_cached, expected_season=season,
        )
        if restored:
            await _remember_names(runtime.state)
            # Source/Market/history readiness keep their own compatibility
            # contracts. Browsing a saved roster must not start those builds.
            from services.league_maintenance import ensure_periodic_refresh
            ensure_periodic_refresh(runtime, _refresh_resident_league, interval_seconds=SYNC_MINUTES * 60)
            return runtime.state['data']
    projections = ProjectionService(league_id=runtime.league_id)
    from src.platform.lifecycle import HeavyWorkDeferred
    try:
        await sync_sleeper_league(
            runtime.league_id, runtime.state, force_players=False,
            projections=projections,
            publish_data=runtime.publish_source,
        )
        if runtime.state.get('preparation_state') == 'waiting_for_capacity':
            raise HeavyWorkDeferred('League synchronization is waiting for capacity.')
    except HeavyWorkDeferred:
        runtime.lifecycle['preparation_state'] = 'waiting_for_capacity'
        if runtime.state.get('data') and runtime.canonical_context is not None:
            return runtime.state['data']
        raise
    data = runtime.state.get("data") or {}
    if not data:
        # Sync retains valid facts on failure. A cold failure has no canonical
        # input to restore, score or publish; leave it retryable instead.
        raise LeagueRuntimeError(
            "Supported league facts are unavailable. Try again or choose another connected league."
        )
    async with runtime.fois_publication_lock:
        runtime.apply_data(data)
    runtime.lifecycle['preparation_state'] = 'ready'
    projections = ProjectionService(
        league_id=runtime.league_id,
        scoring_profile_id=runtime.scoring_profile,
    )
    projections.restore_into(data)
    if runtime.status in {RuntimeState.EVICTING, RuntimeState.CLOSED}:
        # An interval refresh may finish while close() awaits its writer. Do
        # not spawn a new history/Market flight outside close's task snapshot.
        return data
    prior_context = runtime.canonical_context
    async with runtime.fois_publication_lock:
        context = _publish_runtime_context(runtime, projections)
    if prior_context is not None:
        context.history_state = prior_context.history_state
    context.market.reconcile(data, runtime.state, canonical_history_store, runtime.league_id)
    await _remember_names(runtime.state)
    # The default startup pipeline already hydrates its historical chain.
    # Other authorized runtimes need the same provider-backed foundation,
    # without making a page request wait for multi-season archive reads.
    # Retry partial/evicted disposable caches on a cold runtime hydration too;
    # an existing compact chain manifest is not proof its cached facts exist.
    history_needed = (
        prepare_history or context.history_state in {"partial", "unavailable"}
        or runtime.lifecycle.get("historical_market_resolution") in {"deferred", "failed"}
    )
    history_active = any(
        task.get_name() == "dtos-league-history" and not task.done()
        for task in runtime.background_tasks
    )
    if history_needed and not history_active:
        context.history_state = "warming"
        async def prepare_league_history() -> None:
            try:
                result = await start_background_backfill(None, league_id=runtime.league_id)
                active_context = runtime.canonical_context or context
                active_context.history_state = str(result.get("status") or "partial")
                await asyncio.to_thread(history_progress_contracts, runtime.league_id)
                try:
                    await resolve_historical_trade_market(runtime=runtime, regenerate_fois=False)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    runtime.lifecycle["historical_market_resolution"] = "failed"
            except asyncio.CancelledError:
                raise
            except Exception:
                (runtime.canonical_context or context).history_state = "unavailable"
            from services.league_maintenance import ensure_fois_refresh
            ensure_fois_refresh(runtime, _generate_fois_coordinated)
        task = asyncio.create_task(prepare_league_history(), name="dtos-league-history")
        runtime.background_tasks.add(task)
        task.add_done_callback(runtime.background_tasks.discard)
    elif not history_active:
        from services.league_maintenance import ensure_fois_refresh
        ensure_fois_refresh(runtime, _generate_fois_coordinated)
    if runtime.league_id != str(LEAGUE_ID):
        from services.league_maintenance import ensure_periodic_refresh
        ensure_periodic_refresh(
            runtime, _refresh_resident_league, interval_seconds=SYNC_MINUTES * 60,
        )
    return data


async def _refresh_resident_league(runtime: LeagueRuntime) -> dict[str, Any]:
    return await _hydrate_league_runtime(runtime, prepare_history=False)


async def _generate_resident_fois(data: dict[str, Any], *, runtime: LeagueRuntime | None = None):
    """Track default startup/refresh and explicit requests through the same owner."""
    runtime = runtime or league_runtime_manager.resident(str((data.get('league') or {}).get('league_id') or ''))
    if runtime is None or runtime.canonical_context is None or runtime.state.get('data') is not data:
        return await _generate_fois_coordinated(data)
    from services.league_maintenance import ensure_fois_refresh
    ensure_fois_refresh(runtime, _generate_fois_coordinated)
    task = next((task for task in runtime.background_tasks if task.get_name() == 'dtos-league-fois' and not task.done()), None)
    if task is None:
        if runtime.lifecycle.get('fois_generation') == 'deferred':
            raise FOISMemoryDeferred('FOIS preparation is deferred while memory is constrained.')
        return None
    await asyncio.shield(task)
    if runtime.lifecycle.get('fois_generation') == 'failed':
        raise RuntimeError('FOIS calculation is unavailable.')
    if runtime.lifecycle.get('fois_generation') == 'deferred':
        raise FOISMemoryDeferred('FOIS preparation is deferred while memory is constrained.')
    if runtime.canonical_context.fois_state != 'ready':
        return None
    return fois_service.repository.league(runtime.league_id, FOIS_MODEL_VERSION)


async def _request_fois_calculation(data: dict[str, Any]):
    """Explicit calculation shares the existing lifecycle-owned compute flight."""
    context = current_league_context()
    if intelligence_heavy_lock.locked():
        return None
    if context is not None and any(
        task.get_name() == 'dtos-league-fois' and not task.done()
        for task in context.runtime.background_tasks
    ):
        return None
    return await _generate_resident_fois(data, runtime=context.runtime if context else None)


league_runtime_manager = LeagueRuntimeManager(
    max_warm=MAX_WARM_LEAGUE_RUNTIMES,
    hydrator=_hydrate_league_runtime,
)
memory_attribution.register_runtime_manager(league_runtime_manager)
default_league_runtime = league_runtime_manager.attach_default(
    LEAGUE_ID, STATE, warm=bool(STATE.get("data")),
)
# The configured league predates LeagueRuntimeManager and already has one
# canonical, durable Asset Market cache.  Its request context must expose that
# same object so artifact restoration and route serving share one owner.
default_league_runtime.market_context = asset_market_cache
runtime_state = RuntimeStateProxy(STATE)


def start_sleeper_sync(*, force_players: bool = False):
    return _start_sleeper_sync(force_players=force_players,
                              publish_data=default_league_runtime.publish_source)


async def sync_sleeper(force_players: bool = False):
    result = await _sync_sleeper(force_players=force_players,
                                 publish_data=default_league_runtime.publish_source)
    await _remember_names(STATE)
    return result


def _resource_context_snapshot() -> dict[str, Any]:
    lifecycle = lifecycle_coordinator.snapshot()
    manager = league_runtime_manager.health()
    background = runtime_metrics.health().get("background_tasks") or {}
    return {
        "cgroup_limit_bytes": (lifecycle.get("memory") or {}).get("cgroup_limit_bytes"),
        "runtime_count": manager["resident_runtime_count"],
        "warm_runtime_count": manager["warm_runtime_count"],
        "lifecycle_phase": lifecycle["phase"],
        "startup_fence_state": lifecycle["startup_fence"]["state"],
        "synchronization_state": background.get("sleeper_sync", "idle"),
        "background_work": {
            str(name): str(status) for name, status in background.items()
        },
    }


asset_market_cache.configure_resource_context_provider(_resource_context_snapshot)


def _resource_health() -> dict[str, Any]:
    manager = league_runtime_manager.health()
    storage = disk_health(canonical_history_store.path)
    caches = [
        runtime.market_context
        for runtime in league_runtime_manager.resident_runtimes()
        if runtime.market_context is not None
    ]
    return {
        "status": storage["status"],
        "resident_runtime_count": manager["resident_runtime_count"],
        "warm_runtime_count": manager["warm_runtime_count"],
        "warm_runtime_limit": manager["warm_runtime_limit"],
        "cache_count": len(caches),
        "artifact_cleanup": {
            "removed": sum(getattr(cache, "artifact_cleanup_count", 0) for cache in caches),
            "failures": sum(getattr(cache, "artifact_cleanup_failures", 0) for cache in caches),
        },
        "admission": resource_diagnostics.health(),
        "storage": storage,
        "fois_storage": fois_storage_summary(),
        "projection_storage": projection_service.storage(),
        "intelligence_memory": intelligence_checkpoint_store.health(),
        "sleeper_season_cache": sleeper_season_cache.health(),
    }


def _measure_resources() -> dict[str, Any]:
    measurements = [
        runtime_component_sizes(runtime)
        for runtime in league_runtime_manager.resident_runtimes()
    ]
    return {
        "status": "complete",
        "runtime_count": len(measurements),
        "runtimes": measurements,
        "storage": disk_health(canonical_history_store.path),
        "minimal_metadata": minimal_metadata_store.health(),
        "legacy_historical_store": legacy_access_guard.health(),
    }


def _restoration_runtime_metadata(league_id: str) -> dict[str, Any]:
    """Observe only an already resident runtime; never touch or prepare it."""
    runtime = league_runtime_manager.resident(league_id)
    if runtime is None:
        return {"resident": False, "status": "cold", "cooldown_remaining_seconds": 0.0,
                "cooldown_valid": True}
    deadline = runtime.lifecycle.get('hydration_retry_after', 0)
    deferred = runtime.status is RuntimeState.DEFERRED
    valid, remaining = True, 0.0
    if deferred:
        try:
            valid = type(deadline) in {int, float} and deadline >= 0
            remaining = max(0.0, float(deadline) - monotonic()) if valid else None
            valid = valid and isfinite(float(deadline)) and isfinite(remaining)
        except (OverflowError, TypeError, ValueError):
            valid, remaining = False, None
    return {
        "resident": True, "status": runtime.status.value,
        "cooldown_remaining_seconds": remaining if valid else None,
        "cooldown_valid": valid,
    }


def _restoration_preflight(league_id: str, budget: Any) -> dict[str, Any]:
    """Existing private operator route reads this serving process's providers."""
    return read_restoration_preflight(
        league_id, cache_path=league_cache_file,
        lifecycle_snapshot=lifecycle_coordinator.restoration_snapshot,
        resident_metadata=_restoration_runtime_metadata,
        deployment_identity=inspection_identity,
        fois_working_bytes=FOIS_WORKING_RESERVE_BYTES,
        fois_safety_bytes=FOIS_SAFETY_MARGIN_BYTES,
        check_budget=budget.check,
    )


async def ensure_fresh() -> None:
    """Keep ordinary reads local; startup owns recovery when no context exists."""
    context = current_league_context()
    if context is not None and context.league_id != LEAGUE_ID:
        return
    if _INSPECTION_REQUEST.get():
        return
    if not lifecycle_coordinator.startup_complete():
        return
    if not STATE.get("data"):
        await ensure_data_fresh(publish_data=default_league_runtime.publish_source)


async def background_sync() -> None:
    while True:
        await asyncio.sleep(SYNC_MINUTES * 60)
        await start_sleeper_sync()
        await _remember_names(STATE)
        if STATE.get('preparation_state') == 'waiting_for_capacity':
            default_league_runtime.lifecycle['preparation_state'] = 'waiting_for_capacity'
            runtime_metrics.mark_background('sleeper_sync', 'deferred')
            continue  # Existing interval, never an immediate expensive retry.
        projection_status = projection_service.health().get("status")
        runtime_metrics.mark_background(
            "projection_generation",
            "complete" if projection_status in {"ready", "stale"} else "failed",
        )
        if STATE.get("data"):
            runtime_metrics.mark_background("fois_generation", "running")
            try:
                await _generate_resident_fois(STATE["data"])
            except FOISMemoryDeferred:
                runtime_metrics.mark_background("fois_generation", "deferred")
            except Exception:
                runtime_metrics.mark_background("fois_generation", "failed")
        else:
            runtime_metrics.mark_background("fois_generation", "complete")
        asset_market_cache.reconcile(
            STATE.get("data") or {}, STATE, canonical_history_store, LEAGUE_ID,
        )


async def refresh_global_evidence() -> None:
    """One global current-season flight; never one job per league or request."""
    from config import GLOBAL_EVIDENCE_FILE
    from services.global_evidence import publish_current_schedule
    from services.global_evidence_ingestion import ingest_in_background

    delay = 30
    while True:
        await asyncio.sleep(delay)
        data = STATE.get("data") or {}
        season = (data.get("nfl_state") or {}).get("season")
        # Keep only source season identity across ingestion and its long sleep.
        # A later league publication must not leave this scheduler owning the old graph.
        del data
        if not season or not lifecycle_coordinator.startup_complete():
            continue
        runtime_metrics.mark_background("global_evidence", "preparing")
        try:
            async with intelligence_heavy_lock:
                await asyncio.to_thread(publish_current_schedule, int(season), GLOBAL_EVIDENCE_FILE)
                result = await ingest_in_background(int(season), GLOBAL_EVIDENCE_FILE)
                await asyncio.to_thread(publish_current_schedule, int(season), GLOBAL_EVIDENCE_FILE)
            status = result.get("status", "failed")
        except asyncio.CancelledError:
            raise
        except Exception:
            # Provider gaps never erase retained evidence or hold startup ready.
            status = "failed"
        runtime_metrics.mark_background("global_evidence", status)
        delay = 30 if status == "deferred" else 6 * 60 * 60


async def resolve_historical_trade_market(*, runtime: LeagueRuntime | None = None, regenerate_fois: bool = True) -> None:
    """Run event-driven provider matching only after the first Market is stable."""
    market = runtime.market_context if runtime is not None else asset_market_cache
    state = runtime.state if runtime is not None else STATE
    selected_league = runtime.league_id if runtime is not None else LEAGUE_ID

    def mark(status: str) -> None:
        if runtime is not None:
            runtime.lifecycle["historical_market_resolution"] = status
        else:
            runtime_metrics.mark_background("historical_market_resolution", status)

    mark("waiting")
    for _ in range(300):
        metrics = market.metrics()
        if metrics.get("status") == "ready" and not metrics.get("build_active"):
            break
        await asyncio.sleep(1)
    else:
        mark("deferred")
        return
    mark("running")
    def resolve() -> Any:
        with lifecycle_coordinator.phase("historical_market_resolution"):
            return historical_trade_resolution_service.run_safe(
                canonical_history_store, selected_league,
            )

    async with intelligence_heavy_lock:
        worker = asyncio.create_task(asyncio.to_thread(resolve))
        try:
            result = await asyncio.shield(worker)
        except asyncio.CancelledError:
            await asyncio.gather(worker, return_exceptions=True)
            raise
    mark("complete" if result else "failed")
    if result and regenerate_fois:
        runtime_metrics.mark_background("fois_generation", "running")
        try:
            await _generate_resident_fois(state["data"], runtime=runtime)
        except FOISMemoryDeferred:
            runtime_metrics.mark_background("fois_generation", "deferred")
        except Exception:
            runtime_metrics.mark_background("fois_generation", "failed")
        else:
            runtime_metrics.mark_background("fois_generation", "complete")


async def deployment_maintenance(startup_epoch: int | None = None) -> None:
    """Start required data promptly and defer optional cached maintenance."""
    epoch = startup_epoch or lifecycle_coordinator.begin_startup(
        "Validating durable storage and cached canonical state."
    )
    cached_generation_available = bool(STATE.get("data"))
    if not historical_storage_status.healthy:
        runtime_metrics.mark_not_ready(historical_storage_status.reason)
        runtime_metrics.mark_background("historical_storage", "failed")
        lifecycle_coordinator.fail_startup(epoch, historical_storage_status.reason)
        return
    runtime_metrics.mark_background("historical_storage", "ready")
    if STATE.get("data"):
        runtime_metrics.mark_ready("Cached league data loaded.")
        runtime_metrics.mark_background("deployment_delay", "waiting")
        await asyncio.sleep(BACKGROUND_START_DELAY)
        lifecycle_coordinator.update_startup(
            epoch, "Synchronizing canonical Sleeper and provider state."
        )
        runtime_metrics.mark_background("sleeper_sync", "running")
        sleeper_task = start_sleeper_sync()
        await asyncio.gather(sleeper_task, return_exceptions=True)
        runtime_metrics.mark_background("sleeper_sync", "complete")
    else:
        runtime_metrics.mark_not_ready("Waiting for the initial Sleeper dataset.")
        runtime_metrics.mark_background("sleeper_sync", "running")
        await start_sleeper_sync(force_players=True)
        runtime_metrics.mark_background("sleeper_sync", "complete")
        if not STATE.get("data"):
            runtime_metrics.mark_not_ready(
                "Initial Sleeper synchronization did not produce league data."
            )
            lifecycle_coordinator.fail_startup(
                epoch, "Initial Sleeper synchronization produced no league data."
            )
            return
        runtime_metrics.mark_ready("Initial Sleeper dataset loaded.")
        await asyncio.sleep(BACKGROUND_START_DELAY)

    if STATE.get("last_error"):
        if not cached_generation_available or not STATE.get("data"):
            reason = "Canonical Sleeper synchronization did not complete successfully."
            runtime_metrics.mark_not_ready(reason)
            lifecycle_coordinator.fail_startup(epoch, reason)
            return
        lifecycle_coordinator.update_startup(
            epoch,
            "Refresh reached a terminal failure; retaining the cached canonical generation.",
        )

    runtime_metrics.mark_background("deployment_delay", "complete")
    lifecycle_coordinator.update_startup(
        epoch, "Completing bounded historical maintenance."
    )
    runtime_metrics.mark_background("history_backfill", "running")
    history_task = start_background_backfill(direct_fetch)
    history_results = await asyncio.gather(history_task, return_exceptions=True)
    history_result = history_results[0]
    if isinstance(history_result, BaseException):
        runtime_metrics.mark_background("history_backfill", "failed")
    else:
        runtime_metrics.mark_background(
            "history_backfill",
            "complete" if history_result.get("status") == "complete" else "partial",
        )
    await asyncio.to_thread(history_progress_contracts, LEAGUE_ID)
    projection_status = projection_service.health().get("status")
    runtime_metrics.mark_background(
        "projection_generation",
        "complete" if projection_status in {"ready", "stale"} else "failed",
    )
    runtime_metrics.mark_background("fois_generation", "running")
    try:
        await _generate_resident_fois(STATE["data"])
    except FOISMemoryDeferred:
        runtime_metrics.mark_background("fois_generation", "deferred")
    except Exception:
        # FOIS is an optional persisted intelligence projection. Its failure is
        # observable, but cannot hold canonical readiness or Asset Market idle.
        runtime_metrics.mark_background("fois_generation", "failed")
    else:
        runtime_metrics.mark_background("fois_generation", "complete")
    startup_reason = (
        "Cached canonical generation established after refresh reached a terminal failure."
        if STATE.get("last_error")
        else "Canonical startup generation established."
    )
    lifecycle_coordinator.complete_startup(epoch, startup_reason)
    asset_market_cache.reconcile(
        STATE.get("data") or {}, STATE, canonical_history_store, LEAGUE_ID,
    )


async def maintain_nfl_clock() -> None:
    """One small league-neutral observation on the owned maintenance loop."""
    import httpx
    from services.sleeper import request_headers, sleeper_get, source_hooks
    from src.core.intelligence.league_clock import POLL_SECONDS, nfl_clock_due, publish_nfl_clock

    async with httpx.AsyncClient(timeout=10, headers=request_headers(), event_hooks=source_hooks()) as client:
        while True:
            if nfl_clock_due():
                try:
                    publish_nfl_clock(await sleeper_get(client, "/state/nfl"))
                except (httpx.HTTPError, ValueError):
                    # Keep the last successful observation. A failed clock
                    # read does not schedule a league refresh.
                    pass
            await asyncio.sleep(POLL_SECONDS)


async def startup_and_periodic_maintenance(startup_epoch: int) -> None:
    """Complete one startup epoch before beginning the refresh interval."""
    try:
        await deployment_maintenance(startup_epoch)
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        lifecycle_coordinator.fail_startup(
            startup_epoch,
            f"Canonical startup failed: {type(exc).__name__}.",
        )
        runtime_metrics.mark_not_ready(
            f"Canonical startup failed: {type(exc).__name__}."
        )
        return
    if lifecycle_coordinator.startup_complete():
        resolution_task = asyncio.create_task(
            resolve_historical_trade_market(),
            name="dtos-historical-trade-market-resolution",
        )
        evidence_task = asyncio.create_task(
            refresh_global_evidence(), name="dtos-global-evidence-ingestion",
        )
        try:
            await background_sync()
        finally:
            resolution_task.cancel()
            evidence_task.cancel()
            await asyncio.gather(resolution_task, evidence_task, return_exceptions=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    from src.core.fois.history_execution import history_requests
    from src.core.fois.process_execution import retire_idle_fois_executor_sync
    from src.core.intelligence.cache import intelligence_cache
    from src.platform.memory_reclamation import maintain_unused_memory

    history_requests.startup()
    memory_reclaimer = asyncio.create_task(
        maintain_unused_memory(
            lambda: runtime_metrics.requests, lambda: runtime_metrics.ready,
            retire_idle=lambda: retire_idle_fois_executor_sync() if lifecycle_coordinator.startup_complete() else False,
            expire_one=intelligence_cache.expire_one,
            expiry_limit=intelligence_cache.max_entries,
        ),
        name="dtos-unused-memory-reclaimer",
    )
    event_loop_monitor = asyncio.create_task(
        monitor_event_loop_lag(), name="dtos-event-loop-lag-monitor",
    )
    runtime_metrics.mark_not_ready("Loading cached league data.")
    startup_epoch = lifecycle_coordinator.begin_startup(
        "Loading cached canonical state."
    )
    if not historical_storage_status.healthy:
        runtime_metrics.mark_not_ready(historical_storage_status.reason)
        lifecycle_coordinator.fail_startup(
            startup_epoch, historical_storage_status.reason,
        )
        mark_startup_complete(_PROCESS_STARTED)
        try:
            yield
        finally:
            await history_requests.shutdown()
            memory_reclaimer.cancel()
            event_loop_monitor.cancel()
            await asyncio.gather(memory_reclaimer, event_loop_monitor, return_exceptions=True)
        return
    try:
        await warm_fois_executor()
        runtime_metrics.mark_background("fois_compute_worker", "ready")
    except Exception:
        runtime_metrics.mark_background("fois_compute_worker", "failed")
    load_cache()
    await _remember_names(STATE)
    default_runtime = league_runtime_manager.resident(LEAGUE_ID)
    if default_runtime is not None and STATE.get("data"):
        async with default_runtime.fois_publication_lock:
            default_runtime.apply_data(STATE["data"])
        default_runtime.status = RuntimeState.WARM
    if STATE.get("data"):
        projection_service.restore_into(STATE["data"])
        if default_runtime is not None:
            async with default_runtime.fois_publication_lock:
                _publish_runtime_context(default_runtime, projection_service)
        await asyncio.to_thread(asset_market_cache.cleanup_artifacts, canonical_history_store)
        await asyncio.to_thread(
            asset_market_cache.restore_compatible,
            STATE["data"], STATE, canonical_history_store, LEAGUE_ID,
        )
    await asyncio.to_thread(history_progress_contracts, LEAGUE_ID)
    mark_startup_complete(_PROCESS_STARTED)
    if STATE.get("data"):
        runtime_metrics.mark_ready("Cached league data loaded.")
    else:
        runtime_metrics.mark_not_ready(
            "Waiting for the initial Sleeper dataset."
        )
    clock_task = asyncio.create_task(maintain_nfl_clock(), name="dtos-nfl-clock")
    maintenance_task = asyncio.create_task(
        startup_and_periodic_maintenance(startup_epoch),
        name="dtos-deployment-maintenance",
    )
    try:
        yield
    finally:
        # Drain a response lease before joining background lifecycle waiters
        # which may be waiting for that same lease to retire.
        await history_requests.shutdown()
        maintenance_task.cancel()
        clock_task.cancel()
        memory_reclaimer.cancel()
        event_loop_monitor.cancel()
        await asyncio.gather(
            maintenance_task, clock_task, memory_reclaimer, event_loop_monitor,
            return_exceptions=True,
        )
        await league_runtime_manager.shutdown()
        await shutdown_fois_executor()
        sleeper_season_cache.clear_resident()


app = FastAPI(title=APPLICATION_NAME, version=VERSION, lifespan=lifespan)
app.add_middleware(
    LeagueContextMiddleware,
    manager=league_runtime_manager,
    default_league_id=LEAGUE_ID,
    import_enabled=_MULTI_LEAGUE_IMPORT_ENABLED,
)
app.add_middleware(
    AssetMarketWarmingMiddleware,
    cache=asset_market_cache,
    data_provider=lambda: STATE.get("data") or {},
    state=STATE,
    store=canonical_history_store,
    league_id=LEAGUE_ID,
    build_allowed=lifecycle_coordinator.market_build_allowed,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["Accept", "Content-Type", "X-DTOS-Diagnostics"],
)
app.add_middleware(
    AccountContextMiddleware, service=account_service, required=AUTH_REQUIRED,
    public_welcome=True,
)
install_observability(app)


@app.middleware("http")
async def deterministic_inspection_mode(request: Any, call_next: Any) -> Any:
    """Make browser audits cached-only without changing ordinary requests."""
    enabled = request.headers.get("X-DTOS-Inspection", "").casefold() == "deterministic"
    token = _INSPECTION_REQUEST.set(enabled)
    try:
        response = await call_next(request)
        if enabled:
            response.headers["X-DTOS-Inspection-Mode"] = "deterministic"
        return response
    finally:
        _INSPECTION_REQUEST.reset(token)


CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 50% -20%,rgba(44,93,118,.18),transparent 38%),linear-gradient(180deg,var(--surface-0),#09131e 55%,var(--surface-0));color:var(--text);font-family:Inter,ui-sans-serif,system-ui,-apple-system,sans-serif;letter-spacing:-.005em}
a{color:inherit;text-decoration:none}.wrap{max-width:1180px;margin:auto;padding:20px}.top{display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:20px}
.brand h1{margin:0;font-size:28px}.brand p{margin:4px 0;color:var(--muted)}.btn{border:0;border-radius:10px;padding:11px 15px;background:var(--accent);color:#062018;font-weight:800;cursor:pointer}.nav{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}.nav a{padding:9px 12px;border:1px solid var(--line);border-radius:999px;color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}.card{background:linear-gradient(145deg,rgba(15,29,42,.97),rgba(9,20,32,.97));border:1px solid var(--line);border-radius:var(--radius-lg);padding:17px;box-shadow:var(--shadow-card)}.card h2,.card h3{margin-top:0;letter-spacing:-.025em}.muted{color:var(--muted)}.good{color:var(--accent)}.warn{color:#ff8a92}
.stat{font-size:27px;font-weight:850}.team{margin-bottom:14px}.record{color:var(--gold);font-weight:800}.players{display:grid;gap:5px}.player{display:flex;justify-content:space-between;gap:10px;padding:7px 0;border-top:1px solid rgba(38,55,76,.65)}.starter{font-weight:800}.pill{font-size:12px;padding:3px 7px;border:1px solid var(--line);border-radius:999px;color:var(--muted)}
.team-link{display:block;transition:transform .15s ease,border-color .15s ease}.team-link:hover{transform:translateY(-2px);border-color:#3d5877}.team-head{display:flex;justify-content:space-between;gap:14px;align-items:flex-start}.rank-badge{min-width:38px;height:38px;border-radius:12px;background:var(--surface-elevated);border:1px solid var(--line);display:grid;place-items:center;font-weight:900;color:var(--gold)}.metric-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:14px}.metric{background:var(--surface-elevated);border:1px solid var(--line);border-radius:10px;padding:10px}.metric b{display:block;font-size:17px}.metric span{font-size:11px;color:var(--muted)}.roster-section{margin-top:18px}.section-title{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}.slot-label{font-size:12px;color:var(--accent);font-weight:800;text-transform:uppercase;letter-spacing:.08em}.back{display:inline-block;margin-bottom:14px;color:var(--accent)}.pick-year{margin-top:14px}.pick-list{display:grid;gap:7px}.pick-row{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:9px 0;border-top:1px solid rgba(38,55,76,.65)}.pick-origin{font-size:12px;color:var(--muted)}.away{color:#fca5a5}

.identity-kicker{font-size:12px;color:var(--accent);font-weight:800;text-transform:uppercase;letter-spacing:.09em}.franchise-name{margin:3px 0 0}.owner-line{margin:8px 0 0;color:var(--muted)}
.fois-leaderboard{display:grid;gap:10px;margin-top:14px}.fois-leader{display:grid;grid-template-columns:72px minmax(170px,1.2fr) 110px minmax(180px,1fr) minmax(180px,1fr) auto;gap:14px;align-items:center}.fois-rank b{display:block;font-size:28px;color:var(--gold)}.fois-rank span,.fois-score span,.fois-evidence span{display:block;font-size:11px;color:var(--muted)}.fois-score b{display:block;font-size:28px}.fois-score span{font-size:16px;font-weight:800;color:var(--gold)}.fois-evidence b{display:block;color:var(--accent)}
.summary-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:14px}.summary-grid .metric{min-height:66px}.analytics-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}.analytics-card{background:linear-gradient(180deg,#122238,var(--surface-elevated));border:1px solid var(--line);border-radius:12px;padding:12px}.analytics-card b{display:block;font-size:18px}.analytics-card span{font-size:11px;color:var(--muted)}
.position-strip{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:10px}.position-count{background:var(--surface-elevated);border:1px solid var(--line);border-radius:10px;padding:9px;text-align:center}.position-count b{display:block;font-size:18px}.position-count span{font-size:11px;color:var(--muted)}
.position-block{margin-top:10px}.position-head{display:flex;justify-content:space-between;align-items:center;padding:8px 2px;color:var(--muted);font-size:12px;font-weight:800;text-transform:uppercase;letter-spacing:.08em}.player-name{display:flex;align-items:center;gap:8px}.pos-dot{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px rgba(110,231,183,.10)}
.pick-row.own{border-left:3px solid var(--accent);padding-left:10px}.pick-row.acquired{border-left:3px solid #60a5fa;padding-left:10px}.pick-row.traded-away{border-left:3px solid #f87171;padding-left:10px}.pick-status{font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.06em}.pick-status.own{color:var(--accent)}.pick-status.acquired{color:#93c5fd}.pick-status.away{color:#fca5a5}

.team-report{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:14px}.report-card{background:linear-gradient(180deg,var(--surface-elevated),var(--surface-elevated));border:1px solid var(--line);border-radius:12px;padding:12px}.report-card .grade{font-size:26px;font-weight:900;color:var(--gold)}.report-card small{display:block;color:var(--muted);margin-top:4px}
.progress-row{margin-top:10px}.progress-label{display:flex;justify-content:space-between;color:var(--muted);font-size:12px;margin-bottom:5px}.progress-track{height:8px;background:#07111f;border:1px solid var(--line);border-radius:999px;overflow:hidden}.progress-fill{height:100%;background:linear-gradient(90deg,var(--accent),#60a5fa);border-radius:999px}
details.pick-year{margin-top:12px}.pick-summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;background:#101d2d;border:1px solid var(--line);border-radius:12px;padding:12px 14px}.pick-summary::-webkit-details-marker{display:none}.pick-summary:after{content:"＋";color:var(--accent);font-size:18px}.pick-year[open] .pick-summary:after{content:"−"}.pick-year .pick-list{border-top-left-radius:0;border-top-right-radius:0;margin-top:-1px}
.sleeper-lineup{display:grid;gap:8px}.lineup-row{display:grid;grid-template-columns:56px 1fr;gap:8px;align-items:stretch}.lineup-slot{display:grid;place-items:center;background:var(--surface-elevated);border:1px solid var(--line);border-radius:10px;font-size:11px;font-weight:900;color:var(--accent)}.lineup-player{display:flex;justify-content:space-between;align-items:center;gap:10px;background:#101d2d;border:1px solid var(--line);border-radius:10px;padding:10px 12px}.lineup-player b{font-size:14px}.lineup-meta{font-size:11px;color:var(--muted);text-align:right}.lineup-empty{color:var(--muted);font-style:italic}
.owner-primary{font-size:13px;color:var(--accent);font-weight:900;text-transform:uppercase;letter-spacing:.08em}.franchise-secondary{color:var(--muted);font-size:13px;margin-top:3px}

.matchup-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}.matchup-card{display:block;background:linear-gradient(180deg,#122238,var(--surface-elevated));border:1px solid var(--line);border-radius:16px;padding:16px;transition:transform .15s ease,border-color .15s ease}.matchup-card:hover{transform:translateY(-2px);border-color:#3d5877}.matchup-label{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}.matchup-number{font-size:12px;color:var(--accent);font-weight:900;text-transform:uppercase;letter-spacing:.08em}.matchup-status{font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:4px 8px}.versus{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:center}.matchup-team{text-align:left}.matchup-team.right{text-align:right}.matchup-team h3{margin:3px 0 2px;font-size:18px}.matchup-owner{font-size:12px;color:var(--muted)}.score{font-size:30px;font-weight:900;margin-top:8px}.vs-mark{color:var(--muted);font-size:12px;font-weight:900}.matchup-footer{display:flex;justify-content:space-between;gap:10px;margin-top:14px;padding-top:12px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}.edge{color:var(--gold);font-weight:900}.matchup-hero{background:linear-gradient(180deg,var(--surface-elevated),var(--surface-elevated));border:1px solid var(--line);border-radius:16px;padding:18px}.scoreboard{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:center}.scoreboard-side.right{text-align:right}.scoreboard-score{font-size:42px;font-weight:950}.scoreboard-team{font-size:20px;font-weight:900}.battle-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}.battle-card{background:#101d2d;border:1px solid var(--line);border-radius:14px;padding:12px;overflow:hidden}.battle-card h3{margin:0 0 10px;font-size:13px;color:var(--accent);letter-spacing:.08em;text-transform:uppercase}.battle-head{display:grid;grid-template-columns:minmax(0,1fr) 34px minmax(0,1fr);align-items:center;gap:8px}.battle-side{min-width:0;border:1px solid rgba(38,55,76,.8);border-radius:11px;padding:11px 9px;background:var(--surface-elevated);text-align:left}.battle-side.right{text-align:right}.battle-side.winning{border-color:rgba(110,231,183,.8);box-shadow:inset 0 0 0 1px rgba(110,231,183,.18)}.battle-side.losing{border-color:rgba(248,113,113,.55)}.battle-side.tied{border-color:var(--line)}.battle-side.vacant{border-style:dashed;opacity:.72}.battle-owner{font-size:9px;font-weight:900;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.battle-player b{display:block;font-size:14px;line-height:1.15;margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.battle-player span{display:block;font-size:10px;color:var(--muted);margin-top:3px}.battle-points{font-size:18px;font-weight:950;margin-top:8px}.battle-points small{display:block;font-size:8px;color:var(--muted);text-transform:uppercase}.starter-projections{display:grid;grid-template-columns:1fr 1fr;gap:5px;margin-top:8px}.starter-projections>span{display:block;background:#13243a;border-radius:7px;padding:5px}.starter-projections small{display:block;font-size:7px;color:var(--muted);line-height:1.2}.starter-projections b{display:block;font-size:13px;margin-top:2px}.starter-projections .projection-difference{grid-column:1/-1;background:transparent;padding:2px;color:var(--accent);font-size:9px;font-weight:800}.starter-projections.unavailable{display:block;color:var(--muted);font-size:10px}.starter-projections details{margin-top:4px;font-size:8px}.battle-vs{display:grid;place-items:center;color:var(--muted);font-size:10px;font-weight:950}.battle-result{display:block;font-size:8px;margin-top:4px;text-transform:uppercase;letter-spacing:.08em}.winning .battle-result{color:var(--accent)}.losing .battle-result{color:#fca5a5}.tied .battle-result{color:var(--muted)}.matchup-summary-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:14px}.leader-banner{margin-top:14px;padding:10px 12px;border-radius:10px;background:var(--surface-elevated);border:1px solid var(--line);color:var(--muted)}.advantage-strip{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:center;margin-top:14px}.advantage-side{background:var(--surface-elevated);border:1px solid var(--line);border-radius:12px;padding:10px 12px}.advantage-side.right{text-align:right}.advantage-side b{display:block;font-size:20px}.advantage-side span{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}.advantage-center{text-align:center;color:var(--muted);font-size:10px;font-weight:900;text-transform:uppercase;letter-spacing:.08em}.bench-compare{display:grid;gap:8px}.bench-row{display:grid;grid-template-columns:minmax(0,1fr) 34px minmax(0,1fr);gap:8px;align-items:stretch}.bench-player{background:var(--surface-elevated);border:1px solid var(--line);border-radius:10px;padding:9px;min-width:0}.bench-player.right{text-align:right}.bench-player.leading{border-color:rgba(110,231,183,.72)}.bench-player.trailing{border-color:rgba(248,113,113,.48)}.bench-player.empty{border-style:dashed;opacity:.68}.bench-player b{display:block;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.bench-player span{display:block;color:var(--muted);font-size:9px;margin-top:3px}.bench-player strong{display:block;font-size:15px;margin-top:6px}.bench-vs{display:grid;place-items:center;color:var(--muted);font-size:9px;font-weight:900}.bench-total-card{background:linear-gradient(180deg,var(--surface-elevated),var(--surface-elevated));border:1px solid var(--line);border-radius:14px;padding:12px;margin-bottom:10px}.bench-total-grid{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:center}.bench-total-side.right{text-align:right}.bench-total-side b{display:block;font-size:24px}.bench-total-side span{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.08em}.edge-badge{display:inline-block;margin-top:8px;padding:4px 8px;border-radius:999px;border:1px solid var(--line);font-size:9px;font-weight:900;text-transform:uppercase;letter-spacing:.07em}.edge-badge.good{border-color:rgba(110,231,183,.55);background:rgba(110,231,183,.08)}.edge-badge.warn{border-color:rgba(248,113,113,.45);background:rgba(248,113,113,.07)}.edge-badge.tie{color:var(--muted)}
.matchup-hero.leading-left{border-color:rgba(110,231,183,.52);box-shadow:0 14px 34px rgba(0,0,0,.18),inset 3px 0 0 rgba(110,231,183,.75)}
.matchup-hero.leading-right{border-color:rgba(96,165,250,.52);box-shadow:0 14px 34px rgba(0,0,0,.18),inset -3px 0 0 rgba(96,165,250,.75)}
.matchup-hero.tied-game{box-shadow:0 14px 34px rgba(0,0,0,.16)}
.leader-banner.leading{border-color:rgba(110,231,183,.50);background:linear-gradient(90deg,rgba(110,231,183,.11),rgba(11,23,39,.96));color:var(--text)}
.leader-banner.tied{background:linear-gradient(90deg,rgba(159,176,198,.08),rgba(11,23,39,.96))}
.live-share{margin-top:12px}.live-share-head{display:flex;justify-content:space-between;gap:12px;font-size:10px;color:var(--muted);font-weight:900;text-transform:uppercase;letter-spacing:.07em}.live-share-track{height:8px;margin-top:6px;background:#07111f;border:1px solid var(--line);border-radius:999px;overflow:hidden;display:flex}.live-share-left{height:100%;background:linear-gradient(90deg,var(--accent),#34d399)}.live-share-right{height:100%;background:linear-gradient(90deg,#60a5fa,#93c5fd)}
.battle-card{box-shadow:0 8px 20px rgba(0,0,0,.10)}.battle-card.top-battle{border-color:rgba(245,196,81,.58);box-shadow:0 0 0 1px rgba(245,196,81,.08),0 10px 24px rgba(0,0,0,.14)}
.top-performer{position:relative}.top-performer:after{content:"TOP STARTER";display:inline-block;margin-top:7px;padding:3px 6px;border-radius:999px;border:1px solid rgba(245,196,81,.5);background:rgba(245,196,81,.08);color:var(--gold);font-size:7px;font-weight:950;letter-spacing:.08em}
.scoreboard-side.leading .scoreboard-score{color:var(--accent);text-shadow:0 0 18px rgba(110,231,183,.16)}.scoreboard-side.trailing{opacity:.84}.scoreboard-side.right.leading .scoreboard-score{color:#93c5fd;text-shadow:0 0 18px rgba(96,165,250,.16)}
@media(max-width:600px){.versus,.scoreboard{grid-template-columns:1fr auto 1fr;gap:8px}.score{font-size:24px}.scoreboard-score{font-size:32px}.scoreboard-team{font-size:16px}.matchup-summary-grid{grid-template-columns:repeat(2,1fr)}.battle-grid{grid-template-columns:1fr}.battle-card{padding:9px}.battle-head{grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr);gap:5px}.battle-side{padding:8px 7px}.battle-player b{font-size:13px}.battle-owner{font-size:8px}.battle-points{font-size:17px}.bench-row{grid-template-columns:minmax(0,1fr) 24px minmax(0,1fr);gap:5px}.bench-player{padding:8px 6px}.bench-player b{font-size:11px}.bench-total-side b{font-size:20px}}
@media(max-width:760px){.summary-grid{grid-template-columns:repeat(2,1fr)}.team-report{grid-template-columns:repeat(2,1fr)}.analytics-grid{grid-template-columns:repeat(2,1fr)}.position-strip{grid-template-columns:repeat(2,1fr)}}
@media(max-width:760px){.fois-leader{grid-template-columns:58px minmax(0,1fr) 78px;gap:9px}.fois-leader .fois-evidence,.fois-leader>div:nth-of-type(5),.fois-leader .ds-action{grid-column:2/4}.fois-rank b,.fois-score b{font-size:23px}.fois-leader h3{font-size:16px;margin-bottom:2px}.fois-leader .ds-action{text-align:center}.fois-leader{overflow:hidden}}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted)}pre{white-space:pre-wrap;word-break:break-word}.footer{color:var(--muted);font-size:13px;padding:24px 0}.error{background:#3b1720;border:1px solid #7f1d1d;padding:12px;border-radius:10px;margin-bottom:15px}@media(max-width:600px){.wrap{padding:14px}.card{padding:13px}th,td{padding:7px;font-size:13px}}
"""
CSS += DESIGN_SYSTEM_CSS
CSS += """
button,input,select,textarea{font:inherit}
input,select,textarea{min-height:42px;background:var(--surface-0);color:var(--text);border:1px solid var(--line);border-radius:var(--radius-sm);padding:9px 11px}
label{color:var(--muted);font-size:12px;font-weight:750}
"""
CSS += LEAGUE_SYNC_STATUS_CSS


def page(title: str, body: str, commissioner_chrome: bool = False) -> HTMLResponse:
    context = current_league_context()
    account = current_account()
    if context is not None and account is not None and account.membership is not None:
        if (str(context.league_id) != str(account.membership.league_id)
                or str(((context.state.get("data") or {}).get("league") or {}).get("league_id") or "") != str(account.membership.league_id)):
            raise HTTPException(409, "Your selected league changed. Reload this page.")
    # Account pages intentionally avoid runtime hydration. Never substitute the
    # default runtime's identity or sync diagnostics for the selected membership.
    if context is None and account is not None:
        membership = account.membership
        selected_state = {"last_sync": "Not checked here", "data": {"league": {
            "league_id": membership.league_id if membership else "",
            "name": (membership.league_name or membership.league_id) if membership else "Choose a league",
        }}}
    else:
        selected_state = context.state if context is not None else STATE
    from src.core.intelligence.league_clock import saved_week

    league_data = selected_state.get("data") or {}
    league = league_data.get("league") or {}
    stale = saved_week(league_data)
    sync = selected_state.get("last_sync") or "Never"
    error = selected_state.get("last_error")
    error_html = f'<div class="error"><b>Sync error:</b> {escape(synchronization_warning(selected_state))}</div>' if error else ""
    preparation_state = selected_state.get('preparation_state')
    if not preparation_state and context is not None:
        preparation_state = getattr(getattr(context, 'runtime', None), 'lifecycle', {}).get('preparation_state')
    if preparation_state in {'last_valid', 'waiting_for_capacity'}:
        waiting = preparation_state == 'waiting_for_capacity'
        message = ('Refresh is waiting for capacity. Existing supported league data remains available. '
                   if waiting else 'Showing saved league data. ')
        error_html += ('<p role="status" class="muted">' + message + 'Last successful sync: '
                       + escape(readable_time(selected_state.get('last_sync')))
                       + '. Current projections and Market values retain their own availability checks.</p>')
    league_name = str(((selected_state.get("data") or {}).get("league") or {}).get("name") or "Sleeper League")
    shared_status = title in {"Home", "Trade Center", "Trade Intelligence", "Asset Market"}
    if stale and shared_status and not commissioner_chrome:
        body = body.replace("<!--home-league-update-->", "", 1)
        error_html = ""
    elif shared_status:
        summary = league_status_summary(league_update(
            selected_state, str(league.get("league_id") or ""), league_name=league_name,
            runtime=getattr(context, "runtime", None),
        ))
        # Preserve Home's action and shortcuts as the first things managers see.
        if "<!--home-league-update-->" in body:
            body = body.replace("<!--home-league-update-->", summary, 1)
            error_html = ""
        elif title == "Trade Center":
            # Keep the offer and search controls within easy reach on a phone.
            body += ('<details class="card cx-evidence"><summary>League data and freshness</summary>'
                     + summary + error_html + '</details>')
            error_html = ""
        else:
            error_html = summary
    elif title == "League Settings":
        error_html = ""
    account = current_account()
    account_html = ""
    market_screen = title == "Asset Market" and 'class="market-directory"' in body
    league_screen = title == "League" and '<!--league-secondary-chrome-->' in body
    home_switch = title == "Home" and "<!--home-league-switch-->" in body
    csrf_html = ""
    navigation_roster_id = None
    if account is not None:
        selected_league_id = str(((selected_state.get("data") or {}).get("league") or {}).get("league_id") or "")
        if account.membership and str(account.membership.league_id) == selected_league_id:
            navigation_roster_id = account.membership.roster_id
        csrf_html = f'<input type="hidden" name="csrf_token" value="{escape(account.csrf_token)}">'
        memberships = sorted(account_store.memberships(account.account_id),
                             key=lambda item: str(item.league_id) != selected_league_id)
        from src.core.team_identity import account_franchise_name
        switch_options = []
        for item in memberships:
            if item.status != 'active' or item.roster_id is None:
                continue
            identity = escape(item.league_id, quote=True)
            team_name = account_franchise_name(account, item, league_runtime_manager, prepared=league_data)
            description = f' aria-describedby="switch-franchise-{identity}"' if team_name else ''
            current = ' aria-current="true"' if str(item.league_id) == selected_league_id else ''
            label = f'<small id="switch-franchise-{identity}">{escape(team_name)}</small>' if team_name else ''
            switch_options.append(
                f'<form method="post" action="/account/leagues/{identity}/activate">{csrf_html}'
                f'<button class="ds-action" type="submit"{current}{description}>'
                f'{escape(item.league_name or item.league_id)}</button>{label}</form>')
        switches = "".join(switch_options)
        franchise = (account_franchise_name(account, account.membership, league_runtime_manager, prepared=league_data)
                     if account.membership else "Choose a league")
        switch_label = f'{escape(franchise or "Team name not recorded")} · Switch league'
        account_html = f'<aside aria-label="Account and league context"><details class="account-context"><summary><b>{escape(league_name)}</b><span>{switch_label}</span></summary><div class="ds-actions">{switches}<a class="ds-action" href="/account">Account · {escape(account.display_name)}</a></div><!--compact-tools--></details></aside>'
    from services.contextual_navigation import navigation_markup, with_back
    back, navigation_head = navigation_markup()
    team_heading = 'data-my-team-context=' in body
    own_heading = team_heading or 'id="my-dtos"' in body
    if back and team_heading:
        body = body.replace('<div class="thq-identity">', '<div class="thq-identity dtos-page-title">' + back, 1)
    elif own_heading:
        body = with_back(body, back)
    header_update = None if shared_status or title == "League Settings" else str(sync)
    if context is None and account is not None:
        from src.core.team_identity import membership_state
        member = account.membership
        state = membership_state(member, league_runtime_manager) if member and member.account_id == account.account_id else {}
        header_update = league_update(state, str(member.league_id)).updated_at if state else None
        # The compact account page omits its normal header. The footer must
        # use the same successful clock, never the synthetic account state.
        sync = header_update
    header = with_back(page_header("Market" if market_screen else title, league_name=league_name,
                                  last_updated=header_update), '' if own_heading else back)
    league_id = str(league.get("league_id") or "")
    sync_control = f'<form method="post" action="/sync">{csrf_html}<button class="btn" type="submit">Sync League</button></form>'
    if stale and not commissioner_chrome:
        sync_url = f'/sync?refresh_for={escape(league_id, quote=True)}'
        status = league_update(selected_state, league_id, runtime=getattr(context, "runtime", None))
        update_text, button = {
            "refreshing": ("An update is in progress.", ""),
            "queued": ("Your update is waiting to start.", ""),
            "failed": ("The latest update couldn’t finish.", "Try again"),
        }.get(status.status, ("", "Update league"))
        updated = f' Saved {escape(readable_time(status.updated_at))}.' if status.updated_at else ''
        if title == "Home":
            label = stale.message
        else:
            label = f'League data is saved from Week {stale.viewed}. Sleeper is on Week {stale.current}.'
        recovery = (f'<form method="post" action="{sync_url}">{csrf_html}'
                    f'<button class="ux-primary-action" data-dtos-action="primary" type="submit">{button}</button></form>') if button else ''
        classes = "" if "<!--home-saved-week-->" in body else ' class="card"'
        notice = (f'<section{classes} aria-label="League update needed" data-saved-week="{stale.viewed}">'
                  f'<p role="status"><strong>{escape(label)}</strong>{updated} {update_text}</p>{recovery}</section>')
        if "<!--home-saved-week-->" in body:
            body = body.replace("<!--home-saved-week-->", notice, 1)
        else:
            error_html = notice

    # One qualification for the league, not a warning repeated on each player.
    if (not commissioner_chrome and not stale and (
            shared_status or title.endswith((" Headquarters", " Player Intelligence", " Matchup", " Matchups"))
            or title in {"Roster Space Planner", "Offseason Plan", "Front Office", "Scenario Planner",
                         "Playoff lineup checklist", "Weekly Coaching"})):
        from src.core.projection_intelligence.scoring import first_down_notice
        scoring = league_data.get("scoring_settings") or league.get("scoring_settings") or {}
        if note := first_down_notice(scoring):
            error_html += f'<p class="muted" role="note">{escape(note)}</p>'

    from src.ui import club
    signed_shell = account is not None and not commissioner_chrome
    tools = secondary_navigation()
    brand_mark = f'<a class="brand-mark" href="/" aria-label="DTOS Home">{club.WORDMARK if signed_shell else APPLICATION_NAME}</a>'
    compact_variant = " market-top" if market_screen else ""
    account_html = account_html.replace("<!--compact-tools-->",
        "" if home_switch or league_screen else f'<div class="compact-tools">{sync_control}{tools}</div>')
    compact_top = f'<header class="top compact-top{compact_variant}"><div class="brand">{brand_mark}</div>{account_html}{club.ACCOUNT if signed_shell else ""}</header>'
    if home_switch:
        body = body.replace("<!--home-league-switch-->", "", 1)
        body = body.replace("<!--home-secondary-chrome-->", sync_control + tools, 1)
        top = compact_top
        account_html = ""
        header = back
    elif league_screen:
        top = compact_top
        body = with_back(body.replace("<!--league-secondary-chrome-->", sync_control + tools, 1), back)
        account_html = ""
        header = ""
    elif account is not None or market_screen:
        top = compact_top if account is not None else compact_top + f'<div class="compact-tools">{tools}{sync_control}</div>'
        account_html = ""
    else:
        top = f'<header class="top"><div class="brand">{brand_mark}<p>{escape(league_name)} Front Office</p></div>{sync_control}{tools}</header>'
    standard_chrome = f"""<div class="ds-shell">{top}{account_html}
{manager_navigation("Market" if 'id="my-dtos"' in body else title, roster_id=navigation_roster_id, include_tools=False)}</div>{header}"""
    footer = f'<footer class="footer"><details class="cx-evidence"><summary>League data · {escape(readable_time(sync))}</summary><p>Last recorded league sync: {exact_time(sync)}. Automatic refresh is scheduled every {SYNC_MINUTES} minutes while the service is active. Projections, results and Market prices keep their own source dates and qualifications.</p></details></footer>'
    if shared_status or title == "League Settings" or not sync:
        footer = (f'<footer class="footer"><details class="cx-evidence"><summary>Update schedule</summary>'
                  f'<p>DTOS schedules automatic league updates every {SYNC_MINUTES} minutes while the service is active. '
                  'Projections, results and Market prices each have their own source dates.</p></details></footer>')
    if title in {'Trade Center', 'Trade Intelligence'}:
        footer = '<footer class="footer"><a href="/settings?view=sync#sync-status">League update details</a></footer>'
    club_style = f'<style>{club.SHELL}</style>' if signed_shell else ''
    if signed_shell and any(key in body for key in ('league-hub', 'season-week-nav', 'fois-profile', 'gm-rankings',
                                   'lb-', 'weekly-report', 'foi-hero', 'playoff-checklist')):
        club_style += f'<style>{club.LEAGUE}</style>'
    if any(marker in body for marker in ('record-heading', 'section-links', 'record-search', 'member-rules', 'season-track')):
        from src.ui.collection import CSS as collection_css
        club_style += f'<style>{collection_css}</style>'
    club_class = ' dt8' if signed_shell else ''
    inset = ',viewport-fit=cover' if signed_shell else ''
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1{inset}"><title>{escape(title)} · {APPLICATION_NAME}</title><style>{CSS}</style>{navigation_head}{club_style}</head>
<body><main class="wrap{club_class}">{"" if commissioner_chrome else standard_chrome}{error_html}{body}{"" if commissioner_chrome else footer}</main></body></html>"""
    return HTMLResponse(html)


class LeagueDataUnavailable(HTTPException):
    pass


@app.exception_handler(LeagueDataUnavailable)
async def league_data_unavailable(request: Request, error: LeagueDataUnavailable):
    from fastapi.exception_handlers import http_exception_handler
    from src.platform.league_context import unavailable_league_page

    path = request.url.path
    if (request.method == "GET" and "text/html" in request.headers.get("accept", "")
            and (path in {"/", "/market", "/settings", "/trades"} or path.startswith("/trades/"))):
        _, update, _ = settings_status(league_runtime_manager, LEAGUE_ID, canonical_history_store)
        return unavailable_league_page(request.scope, status=503, deferred=update.status == "queued", update=update)
    return await http_exception_handler(request, error)


def require_data() -> dict[str, Any]:
    context = current_league_context()
    data = context.data if context is not None else STATE.get("data") or {}
    if not data:
        raise LeagueDataUnavailable(503, "DTOS has not completed its first Sleeper sync.")
    return data


def historical_ownership_observation(data: dict[str, Any], league_id: str) -> dict[str, Any] | None:
    """Bind historical reads to the exact state publishing their current facts."""
    context = current_league_context()
    state = context.state if context is not None else STATE
    if state.get('data') is not data or str((data.get('league') or {}).get('league_id')) != league_id:
        return None
    from src.core.league_runtime.context import ownership_source_observation
    runtime = getattr(context, 'runtime', None)
    return ownership_source_observation(data, state, getattr(runtime, 'source_generations', None))


def home_presentation_generation() -> tuple[object, ...]:
    """Return retained O(1) identities for the manager Home presentation cache."""
    context = current_league_context()
    if context is not None:
        return (
            context.league_id,
            tuple(sorted(context.runtime.source_generations.items())),
            str((context.data.get("season_matchups") or {}).get("semantic_generation") or "season-matchups:unavailable"),
            str(
                context.data.get(
                    "asset_market_semantic_revision", "market:pending",
                )
            ),
        )
    data = STATE.get("data") or {}
    return (
        LEAGUE_ID,
        id(data),
        str((data.get("season_matchups") or {}).get("semantic_generation") or "season-matchups:unavailable"),
        str(data.get("asset_market_semantic_revision", "market:pending")),
    )


def current_league_id() -> str:
    context = current_league_context()
    return context.league_id if context is not None else LEAGUE_ID


async def sync_current_league(*, force_players: bool = False) -> dict[str, Any]:
    context = current_league_context()
    if context is None or context.league_id == LEAGUE_ID:
        return await sync_sleeper(force_players=force_players)
    return await _hydrate_league_runtime(context.runtime)


async def sync_current_transactions() -> bool:
    context = current_league_context()
    if context is None or context.league_id == LEAGUE_ID:
        return await sync_transactions(publish_data=default_league_runtime.publish_transactions)
    result = await sync_transactions(
        state=context.state, league_id=context.league_id,
        publish_data=context.runtime.publish_transactions,
    )
    if result:
        async with context.runtime.fois_publication_lock:
            context.refresh_generations()
    return result


app.include_router(
    create_accounts_router(
        service=account_service, runtime_manager=league_runtime_manager,
    )
)

app.include_router(
    create_api_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        sync_sleeper=sync_current_league,
        state=runtime_state,
        league_id=LEAGUE_ID,
        league_resolver=current_league_id,
    )
)

app.include_router(create_public_entry_router())

app.include_router(create_league_runtime_router(
    manager=league_runtime_manager,
    import_enabled=_MULTI_LEAGUE_IMPORT_ENABLED,
    resource_health=_resource_health,
    resource_measurement=_measure_resources,
))

app.include_router(create_intelligence_memory_router(
    default_league_id=LEAGUE_ID,
    secondary_import_enabled=_MULTI_LEAGUE_IMPORT_ENABLED,
))

app.include_router(
    create_valuation_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        state=runtime_state,
        page=page,
    )
)

def current_projection_service() -> ProjectionService:
    context = current_league_context()
    return context.projection if context is not None else projection_service


app.include_router(create_projections_router(
    service=projection_service, service_resolver=current_projection_service,
))
app.include_router(create_audit_router(
    require_data=require_data,
    projection_service=projection_service,
    market_cache=asset_market_cache,
    fois_service=fois_service,
    context_resolver=current_league_context,
))

app.include_router(
    create_crawl_router(
        get_data=require_data,
        state=runtime_state,
        league_id=LEAGUE_ID,
    )
)

app.include_router(
    create_draft_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        page=page,
    )
)

app.include_router(
    create_front_offices_router(
        market_reader=lambda: current_personal_market(),
        store=lambda: account_store,
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        page=page,
    )
)

app.include_router(create_trade_shortlist_router(store=lambda: account_store, page=page))

app.include_router(
    create_fois_router(
        service=fois_service,
        require_data=require_data,
        page=page,
        generate=_request_fois_calculation,
    )
)

app.include_router(
    create_hq_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        state=runtime_state,
        league_id=LEAGUE_ID,
        page=page,
        league_resolver=current_league_id,
    )
)

app.include_router(create_home_router(
    ensure_fresh=ensure_fresh,
    require_data=require_data,
    page=page,
    generation_provider=home_presentation_generation,
    review_store=lambda: account_store,
))

app.include_router(create_history_router(
    league_id=LEAGUE_ID, page=page, league_resolver=current_league_id, require_data=require_data,
))
configure_ownership_observation_reader(historical_ownership_observation)
app.include_router(
    create_historical_assets_router(
        league_id=LEAGUE_ID, require_data=require_data, page=page,
        league_resolver=current_league_id,
    )
)

app.add_middleware(OperationalInspectionBoundary)
app.include_router(create_operations_inspection_router(restoration_preflight=_restoration_preflight))
app.include_router(create_inspection_router(
    state=runtime_state, route_provider=lambda: app.routes, league_id=LEAGUE_ID,
    projection_service=projection_service, market_cache=asset_market_cache,
    context_resolver=current_league_context,
    resource_health=_resource_health,
))

app.include_router(create_weekly_report_router(require_data=require_data, page=page))

app.include_router(
    create_matchups_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        page=page,
    )
)

def current_personal_market():
    """Prepared-only My DTOS access; never launch Market construction on reads."""
    context = current_league_context()
    cache = context.market if context is not None else asset_market_cache
    market = cache.current()
    requested = cache.metrics().get("requested_generation")
    if market is not None and requested and requested != market.semantic_generation:
        return None
    return market


app.include_router(create_navigation_router())
app.include_router(create_market_preparation_router(
    observer=lambda: observe_resident_market(league_runtime_manager, canonical_history_store),
))
app.include_router(create_personal_rankings_router(
    service=account_service, require_data=require_data,
    market_model=current_personal_market, page=page,
))


app.include_router(
    create_market_router(
        require_data=require_data,
        state=runtime_state,
        league_id=LEAGUE_ID,
        page=page,
        context_resolver=current_league_context,
    )
)

app.include_router(
    create_settings_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        page=page,
        observe_status=lambda: settings_status(league_runtime_manager, LEAGUE_ID, canonical_history_store),
    )
)

app.include_router(
    create_teams_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        state=runtime_state,
        page=page,
    )
)

app.include_router(
    create_transactions_router(
        market_reader=current_personal_market,
        store=lambda: account_store,
        ensure_fresh=ensure_fresh,
        refresh_transactions=sync_current_transactions,
        require_data=require_data,
        state=runtime_state,
        page=page,
    )
)

app.include_router(
    create_trades_router(
        ensure_fresh=ensure_fresh,
        require_data=require_data,
        page=page,
        personal_resolver=lambda data, payload: __import__(
            'services.personal_rankings', fromlist=['resolve_personal_context']
        ).resolve_personal_context(data, payload, store=account_store,
                                   market_reader=current_personal_market()),
        personal_validator=lambda data, payload, context: __import__(
            'services.personal_rankings', fromlist=['validate_personal_context']
        ).validate_personal_context(data, payload, context, store=account_store,
                                    market_reader=current_personal_market()),
        personal_bootstrap=lambda data, active_id: __import__(
            'services.personal_rankings', fromlist=['personal_bootstrap']
        ).personal_bootstrap(data, active_id, store=account_store,
                             market_reader=current_personal_market()),
    )
)
