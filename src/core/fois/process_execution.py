"""Bounded spawned-process execution for canonical FOIS generation."""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import multiprocessing
import os
import tempfile
import threading
from contextlib import contextmanager
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path
from time import perf_counter
from typing import Any

from config import (
    CACHE_FILE, INTELLIGENCE_CHECKPOINT_FILE, LEAGUE_ID, METADATA_DATABASE_FILE,
    SLEEPER_SEASON_CACHE_ROOT,
)
from src.core.fois.models import FOIS_MODEL_VERSION
from src.platform.validation.progress import progress_from_environment
from src.platform.request_diagnostics import diagnosed, span
from src.platform.memory_attribution import memory_attribution
from src.platform.fois_admission import require_fois_headroom

FOIS_PROCESS_TIMEOUT_SECONDS = 60.0
FOIS_IDLE_RETENTION_SECONDS = 60.0
FOIS_WORKER_STOP_SECONDS = 2.0
_EXECUTOR: concurrent.futures.ProcessPoolExecutor | None = None
_EXECUTOR_LOCK = threading.RLock()
_EXECUTOR_STOPPING = False
_IN_FLIGHT = 0
_LAST_USED = 0.0
_GENERATION_SLOT = threading.Lock()


class FOISExecutionBusy(RuntimeError):
    """The single bounded compute slot is already owned by another flight."""


@contextmanager
def _generation_slot():
    # Admit before scratch copying. No queued copies or unrelated writers may
    # overlap a timeout/cancellation that needs to retire this one worker.
    if not _GENERATION_SLOT.acquire(blocking=False):
        raise FOISExecutionBusy('FOIS computation is already in progress.')
    try:
        yield
    finally:
        _GENERATION_SLOT.release()


async def _drain_owned(task):
    """Finish an already-owned operation despite repeated waiter cancellation."""
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            continue
    return task.result()


async def _stop_owned_worker():
    task = asyncio.create_task(shutdown_fois_executor())
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError as cancellation:
        try:
            await _drain_owned(task)
        finally:
            raise cancellation


def _worker_ready() -> dict[str, int]:
    """Import the complete compute path before the web process accepts traffic."""
    import psutil
    from src.core.fois.history import load_results_history  # noqa: F401
    from src.core.fois.repository import FOISRepository  # noqa: F401
    from src.core.fois.service import FOISService  # noqa: F401
    from src.core.history_context import canonical_history_store  # noqa: F401

    return {
        "pid": os.getpid(),
        "rss_bytes": psutil.Process(os.getpid()).memory_info().rss,
    }


def _executor() -> concurrent.futures.ProcessPoolExecutor:
    global _EXECUTOR
    with _EXECUTOR_LOCK:
        if _EXECUTOR_STOPPING:
            raise RuntimeError("FOIS compute worker is shutting down.")
        if _EXECUTOR is None:
            _EXECUTOR = concurrent.futures.ProcessPoolExecutor(
                max_workers=1,
                mp_context=multiprocessing.get_context("spawn"),
            )
        return _EXECUTOR


@diagnosed('fois_submission')
def _submit(function, *arguments):
    """Account for queued/running jobs atomically with idle retirement."""
    global _IN_FLIGHT, _LAST_USED
    with _EXECUTOR_LOCK:
        require_fois_headroom()
        executor = _executor()
        future = executor.submit(function, *arguments)
        processes = getattr(executor, '_processes', None)
        if isinstance(processes, dict):
            for process in processes.values():
                memory_attribution.register_fois_worker(getattr(process, 'pid', None))
        _IN_FLIGHT += 1
        _LAST_USED = perf_counter()
        future.add_done_callback(_finished)
        return future


def _finished(_future) -> None:
    global _IN_FLIGHT, _LAST_USED
    with _EXECUTOR_LOCK:
        _IN_FLIGHT -= 1
        _LAST_USED = perf_counter()


def retire_idle_fois_executor_sync(*, force: bool = False) -> bool:
    """Reap only an unused compute cache, never published scores or active work.

    Retain the warm process for clustered generations for one minute. Hold the
    submission lock until idle shutdown finishes so a new child cannot overlap.
    This function must run off the request/event-loop thread.
    """
    global _EXECUTOR
    with _EXECUTOR_LOCK:
        if _EXECUTOR is None or _IN_FLIGHT or (not force and perf_counter() - _LAST_USED < FOIS_IDLE_RETENTION_SECONDS):
            return False
        processes = getattr(_EXECUTOR, '_processes', None)
        pids = tuple(processes) if isinstance(processes, dict) else ()
        with span('fois_worker_retirement', activate=True, memory=True):
            _EXECUTOR.shutdown(wait=True, cancel_futures=True)
            memory_attribution.unregister_fois_workers(pids)
        _EXECUTOR = None
        return True


async def warm_fois_executor() -> dict[str, int]:
    """Start exactly one clean compute worker before request acceptance."""
    return await asyncio.to_thread(warm_fois_executor_sync)


@diagnosed('fois_submission', activate=True, memory=True)
def warm_fois_executor_sync() -> dict[str, int]:
    """Restore the bounded compute worker outside request-serving execution."""
    return _submit(_worker_ready).result(
        timeout=FOIS_PROCESS_TIMEOUT_SECONDS,
    )


def shutdown_fois_executor_sync() -> bool:
    """Reap the cache, including abandoned scratch work during app shutdown.

    Cancelling an asyncio waiter does not stop a running ProcessPool job.
    Such work only writes its disposable working database; canonical publication
    belongs to the still-live parent caller. Do not wait for an orphaned compute
    flight to finish after its caller has gone away.
    """
    global _EXECUTOR, _EXECUTOR_STOPPING
    with _EXECUTOR_LOCK:
        executor, _EXECUTOR = _EXECUTOR, None
        if executor is None:
            return False
        _EXECUTOR_STOPPING = True
        abandoned = bool(_IN_FLIGHT)
        processes = getattr(executor, '_processes', None)
        pids = tuple(processes) if isinstance(processes, dict) else ()
        # ProcessPool has no public worker-stop API before Python 3.14. Keep
        # this compatibility boundary local and use only this pool's handles.
        workers = tuple((executor._processes or {}).values()) if abandoned else ()
    try:
        for worker in workers:
            try:
                worker.terminate()
                worker.join(timeout=FOIS_WORKER_STOP_SECONDS)
                if worker.is_alive():
                    worker.kill()
                    worker.join(timeout=FOIS_WORKER_STOP_SECONDS)
            except ValueError:
                # The pool manager can close an already-reaped handle first.
                if not worker._closed:
                    raise
        executor.shutdown(wait=True, cancel_futures=True)
        memory_attribution.unregister_fois_workers(pids)
    finally:
        with _EXECUTOR_LOCK:
            _EXECUTOR_STOPPING = False
    return True


async def shutdown_fois_executor() -> None:
    """Reap the one bounded compute worker without blocking the event loop."""
    await asyncio.to_thread(shutdown_fois_executor_sync)


def compact_fois_input(data: dict[str, Any]) -> dict[str, Any]:
    """Return only canonical fields consumed by isolated FOIS generation."""
    teams = data.get("teams") or []
    asset_ids = {
        f"player:{player.get('id') or player.get('player_id')}"
        for team in teams
        for player in team.get("players") or ()
        if isinstance(player, dict) and (player.get("id") or player.get("player_id"))
    }
    report = data.get("valuation_intelligence") or {}
    compact_report = {
        name: value
        for name, value in report.items()
        if name not in {"assets", "timeline"}
    }
    compact_report["assets"] = {
        asset_id: row
        for asset_id, row in (report.get("assets") or {}).items()
        if asset_id in asset_ids
    }
    compact_report["timeline"] = {
        asset_id: row
        for asset_id, row in (report.get("timeline") or {}).items()
        if asset_id in asset_ids
    }
    compact = {
        name: data[name]
        for name in ("league", "league_settings", "scoring_settings", "roster_positions", "teams", "brain_semantic_metrics", "season_matchups")
        if name in data
    }
    if {'pregame', 'lineup_evidence'}.intersection(compact.get('season_matchups') or {}):
        compact['season_matchups'] = {key: value for key, value in compact['season_matchups'].items() if key not in ('pregame', 'lineup_evidence')}
    # The history store resolves eligibility from normalized identities, not
    # current team rows. Keep the minimal complete global identity projection:
    # historical players may no longer appear on any current league roster.
    from src.core.data_platform.normalization.birth_dates import birth_date_metadata
    compact['normalized_players'] = {}
    for player_id, row in (data.get('normalized_players') or {}).items():
        if not isinstance(row, dict):
            continue
        raw = (data.get('players') or {}).get(str(player_id)) or {}
        metadata = birth_date_metadata(row, birth_date_metadata(raw)
                                       if str(raw.get('player_id', player_id)) == str(player_id) else {})
        compact['normalized_players'][str(player_id)] = {
            **{key: row[key] for key in ('dtos_id', 'name', 'position', 'team', 'provider_ids', 'birthdate', 'birth_date') if key in row},
            'metadata': metadata,
        }
    if report:
        compact["valuation_intelligence"] = compact_report
    if "fois_history" in data:
        compact["fois_history"] = data["fois_history"]
    return compact


def _league_cache_file(league_id: str) -> Path:
    """Resolve the canonical cache without importing the application service."""
    if str(league_id) == str(LEAGUE_ID):
        return CACHE_FILE
    return CACHE_FILE.with_name(f"{CACHE_FILE.stem}.{league_id}{CACHE_FILE.suffix}")


def _load_compact_fois_input(cache_file: Path, league_id: str) -> tuple[dict[str, Any], int]:
    """Load and compact canonical input entirely inside the compute process."""
    raw = cache_file.read_bytes()
    payload = json.loads(raw)
    data = payload.get("data") or {}
    cached_league = str((data.get("league") or {}).get("league_id") or "")
    if cached_league != str(league_id):
        raise RuntimeError("FOIS canonical cache league identity mismatch.")
    return compact_fois_input(data), len(raw)


def _compute_fois_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Run one immutable compact FOIS work unit in the persistent child."""
    progress = progress_from_environment()
    record = progress.record if progress is not None else lambda *_args, **_kwargs: None
    record("fois_child_phase", phase="compute", status="started")
    import psutil
    from src.core.fois.history import load_results_history
    from src.core.fois.repository import FOISRepository
    from src.core.fois.service import FOISService
    from src.core.history_context import canonical_history_store
    from src.core.intelligence_memory import intelligence_checkpoint_store
    from src.core.intelligence_memory.checkpoint_flight import checkpoint_read_flight

    league_id = str(payload["league_id"])
    data, source_bytes = _load_compact_fois_input(
        Path(payload["cache_file"]), league_id,
    )
    compact_input_bytes = len(json.dumps(
        data, sort_keys=True, separators=(",", ":"), default=str,
    ).encode("utf-8"))
    try:
        canonical_history_store.update_current(league_id, data)
        repository = FOISRepository(Path(payload["fois_database"]))
        history_metrics: dict[str, Any] = {}
        started = perf_counter()
        with checkpoint_read_flight(intelligence_checkpoint_store) as reader:
            service = FOISService(
                repository,
                history_loader=lambda selected: load_results_history(
                    canonical_history_store, selected, metrics=history_metrics,
                    checkpoint_reader=reader,
                ),
            )
            scores = service._generate_sync(data)
            history_metrics["checkpoint_flight"] = reader.metrics()
        duration_ms = round((perf_counter() - started) * 1000, 3)
        record(
            "fois_child_phase", phase="compute", status="completed",
            duration_ms=duration_ms, records=len(scores), history_metrics=history_metrics,
        )
        return {
            "status": "complete",
            "records": len(scores),
            "duration_ms": duration_ms,
            "peak_rss_bytes": psutil.Process(os.getpid()).memory_info().rss,
            "worker_pid": os.getpid(),
            "source_bytes": source_bytes,
            "compact_input_bytes": compact_input_bytes,
            "history_metrics": history_metrics,
            "prepared_evidence": service.prepared_evidence,
        }
    finally:
        # The persistent child has no runtime-manager eviction owner. Keep this
        # source throughout evaluation, then drop only this flight's reference;
        # shared identities and bounded verified history caches remain reusable.
        canonical_history_store.release_current(league_id, data)


def _read_published(repository: Any, league_id: str) -> tuple[tuple[Any, ...], dict[str, object]]:
    scores = tuple(repository.league(league_id, FOIS_MODEL_VERSION))
    health = repository.canonical_health(league_id, FOIS_MODEL_VERSION)
    return scores, health


@diagnosed('fois_copy')
def _prepare_working_database(source: Path, target: Path, league_id: str) -> None:
    from src.core.fois.working_storage import prepare

    prepare(source, target, league_id)


@diagnosed('fois_publication')
def _validate_and_publish(
    working_path: Path, repository: Any, league_id: str, expected: int,
    checkpoint_generation: str,
) -> tuple[tuple[Any, ...], dict[str, object]]:
    from src.core.fois.repository import FOISRepository
    from src.core.intelligence_memory import intelligence_checkpoint_store
    from src.core.intelligence_memory.checkpoint_flight import (
        CheckpointGenerationChanged, checkpoint_read_flight,
    )

    working = FOISRepository(working_path)
    working_scores = tuple(working.league(league_id, FOIS_MODEL_VERSION))
    if len(working_scores) != expected:
        raise RuntimeError("FOIS compute publication count mismatch.")
    # The portable content identity crosses the process boundary, unlike SQLite
    # data_version. Recheck after IPC before merging the completed flight.
    with checkpoint_read_flight(intelligence_checkpoint_store) as reader:
        if not checkpoint_generation or reader.generation != checkpoint_generation:
            raise CheckpointGenerationChanged("Checkpoint evidence advanced before FOIS publication.")
    from src.core.fois.working_storage import publish

    publish(working_path, repository, league_id)
    return _read_published(repository, league_id)


async def generate_fois_isolated(
    data: dict[str, Any], repository: Any,
    *,
    timeout: float = FOIS_PROCESS_TIMEOUT_SECONDS,
    cache_file: Path | None = None,
) -> tuple[tuple[Any, ...], dict[str, object], dict[str, object]]:
    """Compute/persist FOIS in one spawned child, then reconcile in the parent."""
    with span('fois_generation', activate=True, memory=True), _generation_slot():
        require_fois_headroom()
        league_id = str((data.get("league") or {}).get("league_id") or "configured-league")
        started = perf_counter()
        progress = progress_from_environment()
        record = progress.record if progress is not None else lambda *_args, **_kwargs: None
        await asyncio.to_thread(
            record, "fois_phase", phase="parent_input", status="started",
            league_identity="configured",
        )
        repository.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix=".dtos-fois-compute-", dir=repository.path.parent,
        ) as directory:
            temporary = Path(directory)
            working_database = temporary / "fois.sqlite3"
            preparation = asyncio.create_task(asyncio.to_thread(
                _prepare_working_database, repository.path, working_database, league_id,
            ))
            try:
                await asyncio.shield(preparation)
            except asyncio.CancelledError as cancellation:
                # Cancelling a waiter cannot cancel its SQLite thread. Drain this
                # bounded scratch copy before removing its directory, and preserve
                # cancellation so abandoned maintenance cannot resume publication.
                try:
                    while not preparation.done():
                        try:
                            # Every wait must stay shielded: a second cancellation
                            # can otherwise cancel the task while its thread keeps
                            # writing, allowing cleanup to race/recreate scratch.
                            await asyncio.shield(preparation)
                        except asyncio.CancelledError:
                            continue
                    # Observe any preparation error, even when cancellation wins.
                    preparation.result()
                finally:
                    raise cancellation
            source_file = cache_file or _league_cache_file(league_id)
            if not source_file.is_file():
                raise RuntimeError("FOIS canonical cache input is unavailable.")
            payload: dict[str, Any] = {
                "input_contract": "canonical_cache_fois_v2",
                "league_id": league_id,
                "cache_file": str(source_file),
                "fois_database": str(working_database),
                "intelligence_checkpoint_file": str(INTELLIGENCE_CHECKPOINT_FILE),
                "metadata_database_file": str(METADATA_DATABASE_FILE),
                "sleeper_season_cache_root": str(SLEEPER_SEASON_CACHE_ROOT),
            }
            input_bytes = len(json.dumps(
                payload, sort_keys=True, separators=(",", ":"), default=str,
            ).encode("utf-8"))
            await asyncio.to_thread(
                record, "fois_phase", phase="parent_input", status="completed",
                input_bytes=input_bytes,
                duration_ms=round((perf_counter() - started) * 1000, 3),
            )
            future = None
            try:
                try:
                    # Creating/recreating the pool or waiting for idle shutdown must
                    # never hold the event loop that serves warming/read requests.
                    submission = asyncio.create_task(asyncio.to_thread(_submit, _compute_fois_payload, payload))
                    try:
                        future = await asyncio.shield(submission)
                    except asyncio.CancelledError as cancellation:
                        # Submission can start a child before its waiter obtains
                        # the handle. Recover that owned handle before cleanup.
                        try:
                            future = await _drain_owned(submission)
                        finally:
                            raise cancellation
                    result = await asyncio.wait_for(
                        asyncio.wrap_future(future),
                        timeout=timeout,
                    )
                except asyncio.TimeoutError:
                    if future is not None and not future.done() and not future.cancel():
                        await _stop_owned_worker()
                    raise RuntimeError("FOIS compute process timed out.") from None
                except BrokenProcessPool as exc:
                    await _stop_owned_worker()
                    raise RuntimeError("FOIS compute process failed.") from exc
                if result.get("status") != "complete" or int(result.get("records") or -1) < 0:
                    raise RuntimeError("FOIS compute process returned an invalid result contract.")
            except asyncio.CancelledError:
                if future is not None and not future.done() and not future.cancel():
                    # Stop the abandoned writer before TemporaryDirectory removes
                    # its scratch files. Published canonical evidence is untouched.
                    await _stop_owned_worker()
                raise

            publication_started = perf_counter()
            await asyncio.to_thread(
                record, "fois_phase", phase="publication", status="started",
            )
            publication = asyncio.create_task(asyncio.to_thread(
                _validate_and_publish, working_database, repository, league_id,
                int(result["records"]),
                str((result.get("history_metrics", {}).get("checkpoint_flight") or {}).get("generation") or ""),
            ))
            try:
                scores, canonical = await asyncio.shield(publication)
            except asyncio.CancelledError as cancellation:
                try:
                    await _drain_owned(publication)
                finally:
                    raise cancellation
            await asyncio.to_thread(
                record, "fois_phase", phase="publication", status="completed",
                records=len(scores),
                duration_ms=round((perf_counter() - publication_started) * 1000, 3),
            )
            metrics = {
                "execution": "spawned_subprocess",
                "process_model": "persistent_spawn_pool",
                "input_contract": "canonical_cache_fois_v2",
                "worker_pid": result["worker_pid"],
                "input_bytes": input_bytes,
                "output_bytes": len(json.dumps(result, sort_keys=True).encode("utf-8")),
                "child_duration_ms": result.get("duration_ms"),
                "child_peak_rss_bytes": result.get("peak_rss_bytes"),
                "source_bytes": result.get("source_bytes"),
                "compact_input_bytes": result.get("compact_input_bytes"),
                "history_metrics": result.get("history_metrics") or {},
                "parent_duration_ms": round((perf_counter() - started) * 1000, 3),
                "exit_status": 0,
                "reaped": False,
                "prepared_evidence": result.get("prepared_evidence") or {},
            }
            return scores, canonical, metrics
