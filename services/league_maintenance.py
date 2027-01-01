"""Lifecycle-owned refresh of resident leagues, never account-wide eager loading."""
from __future__ import annotations

import asyncio
from time import perf_counter
from typing import Any, Awaitable, Callable

from src.core.league_runtime import LeagueRuntime, RuntimeState


def ensure_fois_refresh(runtime: LeagueRuntime, generate: Callable[[dict[str, Any]], Awaitable[Any]],
                        *, retry_on_pressure: bool = True) -> None:
    """One optional, lifecycle-owned attempt; browsing never waits or retries it."""
    name = 'dtos-league-fois'
    if perf_counter() < runtime.lifecycle.get('fois_retry_after_monotonic', 0):
        return
    if runtime.status in {RuntimeState.EVICTING, RuntimeState.CLOSED} or any(
        task.get_name() == name and not task.done() for task in runtime.background_tasks
    ):
        return

    async def maintain() -> None:
        started = perf_counter()
        async with runtime.fois_publication_lock:
            data = runtime.state.get('data') or {}
            generations = dict(runtime.source_generations)
            runtime.lifecycle['fois_generation'] = 'running'
            context = runtime.canonical_context
            retained = context is not None and context.fois_state in {'ready', 'retained'}
            if context is not None:
                context.fois_state = 'pending'
            runtime.fois_publication_revision += 1
            publication_revision = runtime.fois_publication_revision
        def compatible() -> bool:
            return (
                runtime.canonical_context is context
                and runtime.state.get('data') is data
                and runtime.source_generations == generations
                and runtime.fois_publication_revision == publication_revision
                and runtime.status not in {RuntimeState.EVICTING, RuntimeState.CLOSED}
            )

        def mark_superseded(has_saved_grade: bool) -> None:
            runtime.lifecycle['fois_generation'] = 'superseded'
            # A source update can mark the same context pending. This flight
            # has ended, so the preserved grade is now the earlier result.
            if (has_saved_grade and context is not None
                    and runtime.canonical_context is context and context.fois_state == 'pending'
                    and runtime.status not in {RuntimeState.EVICTING, RuntimeState.CLOSED}):
                context.fois_state = 'retained'
                runtime.fois_publication_revision += 1

        try:
            scores = await generate(data)
        except asyncio.CancelledError:
            runtime.lifecycle['fois_generation'] = 'cancelled'
            async with runtime.fois_publication_lock:
                if context is not None and compatible():
                    context.fois_state = 'retained' if retained else 'unavailable'
                    runtime.fois_publication_revision += 1
            raise
        except Exception as exc:
            from src.platform.fois_admission import FOISMemoryDeferred
            async with runtime.fois_publication_lock:
                deferred = isinstance(exc, FOISMemoryDeferred)
                # A memory deferral still throttles this runtime when a newer
                # publication arrived. It must not re-label that publication.
                if deferred:
                    runtime.lifecycle['fois_retry_after_monotonic'] = perf_counter() + 60
                if not compatible():
                    mark_superseded(retained)
                    return
                runtime.lifecycle['fois_generation'] = 'deferred' if deferred else 'failed'
                runtime.lifecycle['fois_error_type'] = type(exc).__name__
                if context is not None:
                    context.fois_state = 'retained' if retained else 'unavailable'
                runtime.fois_publication_revision += 1
                if deferred and retry_on_pressure and context is not None:
                    # The cooldown used to expire without a wakeup. Allow one
                    # resident retry after transient pressure, outside the flight
                    # and its locks. Never carry a data snapshot across the wait.
                    _schedule_grade_retry(runtime, generate, runtime.fois_publication_revision)
        else:
            async with runtime.fois_publication_lock:
                if not compatible():
                    mark_superseded(bool(scores) or retained)
                    return
                runtime.lifecycle['fois_generation'] = 'complete'
                runtime.lifecycle.pop('fois_error_type', None)
                runtime.lifecycle['fois_last_run'] = getattr(scores[0], 'generated_at', None) if scores else None
                runtime.lifecycle['fois_records'] = len(scores or ())
                if context is not None:
                    context.fois_state = 'ready' if scores else 'retained' if retained else 'unavailable'
                runtime.fois_publication_revision += 1
        runtime.lifecycle['fois_duration_ms'] = round((perf_counter() - started) * 1000, 3)

    task = asyncio.create_task(maintain(), name=name)
    runtime.background_tasks.add(task)
    task.add_done_callback(runtime.background_tasks.discard)


def _schedule_grade_retry(runtime, generate, revision):
    async def retry():
        await asyncio.sleep(max(0, runtime.lifecycle['fois_retry_after_monotonic'] - perf_counter()))
        if (runtime.status != RuntimeState.WARM or runtime.fois_publication_revision != revision
                or runtime.lifecycle.get('fois_generation') != 'deferred'):
            return
        from src.platform.fois_admission import FOISMemoryDeferred, require_fois_headroom
        try:
            require_fois_headroom()
        except FOISMemoryDeferred:
            return
        ensure_fois_refresh(runtime, generate, retry_on_pressure=False)

    task = asyncio.create_task(retry(), name='dtos-league-grade-retry')
    runtime.background_tasks.add(task)
    task.add_done_callback(runtime.background_tasks.discard)


def ensure_periodic_refresh(
    runtime: LeagueRuntime,
    refresh: Callable[[LeagueRuntime], Awaitable[Any]],
    *, interval_seconds: float,
) -> None:
    """Attach one cancellable maintenance loop to an already resident runtime."""
    name = "dtos-resident-league-refresh"
    if any(task.get_name() == name and not task.done() for task in runtime.background_tasks):
        return

    async def maintain() -> None:
        while True:
            await asyncio.sleep(interval_seconds)
            if runtime.status is not RuntimeState.WARM:
                return
            runtime.lifecycle["refresh_state"] = "running"
            worker = asyncio.create_task(refresh(runtime))
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                # Runtime.close() must not release state before a writer exits.
                # Repeated cancellation must not propagate through a gather
                # into the writer while its source publication is still owned.
                while not worker.done():
                    try:
                        await asyncio.shield(worker)
                    except asyncio.CancelledError:
                        continue
                    except Exception:
                        break
                if not worker.cancelled():
                    worker.exception()
                raise
            except Exception as exc:
                runtime.lifecycle["refresh_state"] = "failed"
                runtime.lifecycle["refresh_error_type"] = type(exc).__name__
            else:
                runtime.lifecycle["refresh_state"] = (
                    "deferred" if runtime.lifecycle.get('preparation_state') == 'waiting_for_capacity'
                    else "failed" if runtime.state.get("last_error") else "complete"
                )
                runtime.lifecycle.pop("refresh_error_type", None)
                from src.platform.storage_accounting import periodic_storage_accounting
                await asyncio.to_thread(periodic_storage_accounting)
            finally:
                # A completed task owns its result or exception traceback.
                # Do not pin an obsolete publication throughout the next sleep.
                # Cancellation reaches here only after the writer is drained.
                del worker

    task = asyncio.create_task(maintain(), name=name)
    runtime.background_tasks.add(task)
    task.add_done_callback(runtime.background_tasks.discard)
