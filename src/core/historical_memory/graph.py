"""Canonical, deterministic read model connecting all historical DTOS assets."""
from __future__ import annotations

import hashlib
import copy
import sys
import threading
import time
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any
from collections import OrderedDict

from src.core.historical_memory.season_state import SeasonState, classify_season
from src.core.historical_memory.models import (
    HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
    HISTORICAL_SCHEMA_VERSION,
    IMPORTER_VERSION,
    PLAYER_HISTORY_SCHEMA_VERSION,
    HistoricalAssetEvent,
    OwnershipInterval,
    PlayerSeasonSummary,
)
from src.core.history_context.store import CanonicalHistoryStore as HistoricalStore
from src.core.history_context.assets import draft_selection_id, future_pick_id, reconcile_player_weeks, PlayerWeekIndexLimit


COMPLETED_STATUSES = {"complete", "completed"}
FAILED_STATUSES = {"failed", "failure"}
PLAYER_DOSSIER_CACHE_LIMIT = 128


def _search_name(value):
    # Search aliases only. No change to canonical identity or historical attribution.
    return ''.join(c for c in str(value or '').casefold() if c.isalnum())


def _open_scoring_season() -> int:
    """Use the same NFL boundary for summaries and their cached dossiers."""
    today = datetime.now(timezone.utc).date()
    previous = today.year - 1
    if today.month == 1 and classify_season(previous, today=today).state == SeasonState.ACTIVE:
        return previous
    return today.year


def canonical_player_id(sleeper_player_id: str) -> str:
    """Return a stable ID without guessing identity or display metadata."""
    return f"DTOS-P-{sleeper_player_id}"


def canonical_pick_id(season: int | str, round_number: int | str, original_roster_id: int | str) -> str:
    return f"PICK-{season}-R{round_number}-ORIG{original_roster_id}"


def canonical_transaction_id(source_league_id: str, transaction_id: str) -> str:
    return f"TX-{source_league_id}-{transaction_id}"


def canonical_trade_id(source_league_id: str, transaction_id: str) -> str:
    return f"TRADE-{source_league_id}-{transaction_id}"


def canonical_event_id(*parts: object) -> str:
    source = "|".join(str(part) for part in parts)
    return "EVENT-" + hashlib.sha256(source.encode()).hexdigest()[:24].upper()


def franchise_id(root_league_id: str, roster_id: object | None) -> str | None:
    if roster_id in (None, ""):
        return None
    return f"{root_league_id}:franchise:{roster_id}"


class HistoricalAssetGraph:
    """Versioned read model built only from immutable historical evidence."""

    def __init__(
        self,
        store: HistoricalStore,
        league_id: str,
        current_data: dict[str, Any] | None = None,
        intelligence_store: Any | None = None,
    ) -> None:
        self.store = store
        self.league_id = league_id
        self.current_data = current_data or {}
        self._intelligence_store = intelligence_store
        self._identity_by_provider_id: dict[str, dict[str, Any] | None] = {}
        self._identity_positions: dict[str, str] | None = None
        self._records_cache: dict[str, list[dict[str, Any]]] = {}
        self._partial_record_families: set[str] = set()
        self._index_lock = threading.RLock()
        self._events_all: list[dict[str, Any]] | None = None
        self._events_by_asset: dict[str, list[dict[str, Any]]] = {}
        self._events_by_parent: dict[str, list[dict[str, Any]]] = {}
        self._player_rows_by_id: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
        self._player_totals_by_season: dict[int, dict[str, float]] | None = None
        self._directory_ids: dict[str, list[str]] | None = None
        self._trade_dossiers_cache: list[dict[str, Any]] | None = None
        self._trade_by_id: dict[str, dict[str, Any]] = {}
        self._timelines = OrderedDict()
        self._exact_lineages = {}
        self._transaction_archive_cache: list[dict[str, Any]] | None = None
        self._coverage_cache: dict[str, Any] | None = None
        self._player_dossiers: OrderedDict[tuple[str, str, str, int, str], dict[str, Any]] = OrderedDict()
        self._player_dossier_build_count = 0
        self._player_dossier_hits = 0
        self._cache_metadata: dict[str, Any] = {}
        self._query_count = 0
        self._records_hydrated = 0
        self._last_query_duration_ms: float | None = None
        self._approximate_size_bytes = 0

    @property
    def index_event_count(self) -> int:
        if self._events_all is not None:
            return len(self._events_all)
        return sum(len(events) for events in self._events_by_asset.values())

    @property
    def index_asset_count(self) -> int:
        return sum(len(values) for values in (self._directory_ids or {}).values())

    @property
    def approximate_size_bytes(self) -> int:
        return self._approximate_size_bytes

    def set_cache_metadata(self, metadata: dict[str, Any]) -> None:
        self._cache_metadata = metadata

    def prepare_indexes(self) -> None:
        """Build immutable lookup structures exactly once for this graph."""
        self._ensure_event_indexes()
        self._ensure_directory_ids()
        self._approximate_size_bytes = self._estimate_index_size()

    def query_metrics(self) -> dict[str, Any]:
        return {
            **self._cache_metadata,
            "asset_count": self.index_asset_count,
            "event_count": self.index_event_count,
            "approximate_model_bytes": self.approximate_size_bytes,
            "query_count": self._query_count,
            "query_duration_ms": self._last_query_duration_ms,
            "records_hydrated": self._records_hydrated,
            "player_summary_build_count": self._player_dossier_build_count,
            "player_summary_cache_hits": self._player_dossier_hits,
            "player_summary_cache_entries": len(self._player_dossiers),
            "player_summary_cache_limit": PLAYER_DOSSIER_CACHE_LIMIT,
            "partial_historical_families": sorted(self._partial_record_families),
        }

    def _record_query(self, started: float, hydrated: int) -> None:
        self._query_count += 1
        self._records_hydrated = hydrated
        self._last_query_duration_ms = round(
            (time.perf_counter() - started) * 1000, 3,
        )

    def _estimate_index_size(self) -> int:
        """Return a bounded shallow estimate without walking every payload."""
        containers = (
            self._records_cache, self._events_all, self._events_by_asset,
            self._events_by_parent, self._player_rows_by_id,
            self._player_totals_by_season, self._directory_ids,
        )
        total = sum(sys.getsizeof(value) for value in containers)
        events = self._events_all or []
        if events:
            total += len(events) * sys.getsizeof(events[0])
        total += sum(
            len(rows) * 8
            for index in (
                self._events_by_asset, self._events_by_parent,
                self._player_rows_by_id,
            )
            for rows in index.values()
        )
        return total

    def _records(self, entity_type: str) -> list[dict[str, Any]]:
        if entity_type not in self._records_cache:
            from src.core.history_context.recovery import HistoricalRecoveryUnavailable
            try:
                _, rows = self.store.records(
                    self.league_id, entity_type, limit=100_000,
                )
            except HistoricalRecoveryUnavailable:
                # Cross-family graph queries may retain supported seasons and
                # transactions when optional identity/roster context is absent.
                # Keep that limitation visible; never fill it from current data.
                self._partial_record_families.add(entity_type)
                _, supported = self.store.records(self.league_id, None, limit=100_000)
                rows = [row for row in supported if row['entity_type'] == entity_type]
            self._records_cache[entity_type] = rows
        return self._records_cache[entity_type]

    def player_identity(self, player_id: str) -> dict[str, Any]:
        raw_id = player_id.removeprefix("DTOS-P-")
        if raw_id not in self._identity_by_provider_id:
            self._identity_by_provider_id[raw_id] = self.store.identity_for_provider_id(raw_id)
        identity = self._identity_by_provider_id[raw_id]
        current = (self.current_data.get("players") or {}).get(raw_id) or {}
        display = (
            (identity or {}).get("display_name")
            or current.get("full_name")
            or " ".join(
                value for value in (current.get("first_name"), current.get("last_name"))
                if value
            )
            or f"Unresolved Sleeper player {raw_id}"
        )
        resolved = bool(identity and int(identity.get("confidence") or 0) >= 70) or bool(current)
        return {
            "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
            "canonical_id": canonical_player_id(raw_id),
            "asset_type": "player",
            "sleeper_player_id": raw_id,
            "display_label": display,
            "resolution_status": "resolved" if resolved else "unresolved",
            "aliases": {
                "Sleeper": raw_id,
                **({"DTOS legacy": identity["dtos_player_id"]} if identity else {}),
            },
            "metadata": current or ((identity or {}).get("metadata") or {}),
            "provenance": ["Sleeper player ID", "Historical Memory player_identity"],
            "missing_reasons": [] if resolved else [
                "No verified current metadata or approved identity alias is available."
            ],
        }

    def _ensure_event_indexes(self) -> None:
        if self._events_all is not None:
            return
        with self._index_lock:
            if self._events_all is not None:
                return
            if self.store.import_active(self.league_id):
                raise RuntimeError(
                    "Global Historical Asset Graph hydration is unavailable while "
                    "a historical import is active; use an indexed read path."
                )
            self._build_event_indexes()
            self._approximate_size_bytes = self._estimate_index_size()

    def _build_event_indexes(self) -> None:
        events: list[HistoricalAssetEvent] = []
        for row in self._records("draft_pick"):
            payload = row["payload"]
            sleeper_player_id = str(payload.get("player_id") or row.get("player_id") or "")
            if not sleeper_player_id:
                continue
            selection = payload.get('selection_id') or draft_selection_id(
                self._source_league(row), str(payload.get('draft_id') or ''), payload.get('pick_no'))
            if not selection:
                selection = 'UNRESOLVED-SELECTION-' + canonical_event_id(self.league_id, row['source_record_id'])
            pick = future_pick_id(payload, row['season'], selection=True)
            selecting = payload.get('selecting_roster_id') or payload.get('roster_id')
            original = payload.get('original_roster_id')
            memory = self._intelligence_store
            if memory is None:
                from src.core.intelligence_memory import intelligence_checkpoint_store
                memory = intelligence_checkpoint_store
            if hasattr(memory, 'exact_lineages') and str(payload.get('pick_no')).isdigit():
                key = (self._source_league(row), str(payload.get('draft_id') or ''))
                if key not in self._exact_lineages:
                    self._exact_lineages[key] = memory.exact_lineages(league_id=key[0], draft_id=key[1])
                retained = self._exact_lineages[key].get(int(payload['pick_no']))
                if retained and (retained.selected_player_id != 'player:' + sleeper_player_id
                                 or retained.season != int(row['season']) or retained.round != int(payload.get('round') or 0)):
                    pick = None  # Conflicting exact source/retained evidence cannot create a conversion.
                elif retained and original is None and retained.original_roster_id is not None:
                    original = retained.original_roster_id
                    pick = canonical_pick_id(row['season'], payload['round'], original)

            events.append(self._event(row, canonical_player_id(sleeper_player_id), 'player',
                'draft_selection', 'completed', parent_id=selection, to_roster=selecting,
                original_roster=original))
            # A unique selection always exists independently of a future-pick conversion.
            events.append(self._event(row, selection, 'selection', 'draft_selection', 'completed',
                parent_id=str(payload.get('draft_id') or '') or None, to_roster=selecting,
                original_roster=original, suffix='selection:' + sleeper_player_id))
            if pick:
                events.append(self._event(row, pick, 'pick', 'pick_exercise', 'completed',
                    parent_id=str(payload.get('draft_id') or '') or None, to_roster=selecting,
                    original_roster=original, suffix=sleeper_player_id))
        for row in (*self._records("transaction"), *self._records("trade")):
            payload = row["payload"]
            status = str(payload.get("status") or "unknown").casefold()
            transaction_type = str(payload.get("type") or row["entity_type"]).casefold()
            parent = (
                canonical_trade_id(self._source_league(row), row["source_record_id"])
                if transaction_type == "trade"
                else canonical_transaction_id(self._source_league(row), row["source_record_id"])
            )
            for player, roster in (payload.get("adds") or {}).items():
                events.append(self._event(
                    row, canonical_player_id(str(player)), "player",
                    self._movement_type(transaction_type, "addition"), status,
                    parent_id=parent, to_roster=roster, suffix=f"add:{player}:{roster}",
                ))
            for player, roster in (payload.get("drops") or {}).items():
                events.append(self._event(
                    row, canonical_player_id(str(player)), "player",
                    self._movement_type(transaction_type, "drop"), status,
                    parent_id=parent, from_roster=roster, suffix=f"drop:{player}:{roster}",
                ))
            for index, pick_payload in enumerate(payload.get("draft_picks") or []):
                pick = canonical_pick_id(
                    pick_payload.get("season") or "UNKNOWN",
                    pick_payload.get("round") or "UNKNOWN",
                    pick_payload.get("roster_id") or "UNKNOWN",
                )
                events.append(self._event(
                    row, pick, "pick", "pick_transfer", status,
                    parent_id=parent,
                    from_roster=pick_payload.get("previous_owner_id"),
                    to_roster=pick_payload.get("owner_id"),
                    original_roster=pick_payload.get("roster_id"), suffix=f"pick:{index}",
                ))
        for row in self._records("pick_snapshot"):
            payload = row["payload"]
            pick = canonical_pick_id(
                payload.get("season") or row["season"],
                payload.get("round") or "UNKNOWN",
                payload.get("roster_id") or payload.get("original_roster_id") or "UNKNOWN",
            )
            events.append(self._event(
                row, pick, "pick", "pick_snapshot", "completed",
                from_roster=payload.get("previous_owner_id"),
                to_roster=payload.get("owner_id") or payload.get("current_owner_id"),
                original_roster=payload.get("roster_id") or payload.get("original_roster_id"),
            ))
        for row in (*self._records("weekly_roster"), *self._records("roster_snapshot")):
            payload = row["payload"]
            for player in dict.fromkeys([*(payload.get("players") or []), *(payload.get("starters") or []), *(payload.get("bench") or [])]):
                events.append(self._event(
                    row, canonical_player_id(str(player)), "player", "roster_snapshot",
                    "completed", to_franchise=row.get("franchise_id"),
                    suffix=f"snapshot:{player}",
                ))
        result = [asdict(event) for event in events]
        result.sort(key=lambda item: (
            item["season"], item["week"] or 0, item["occurred_at"] or item["observed_at"] or "",
            0 if item.get("from_franchise_id") and not item.get("to_franchise_id") else 1,
            item["event_id"],
        ))
        by_asset: dict[str, list[dict[str, Any]]] = {}
        by_parent: dict[str, list[dict[str, Any]]] = {}
        for event in result:
            by_asset.setdefault(event["asset_id"], []).append(event)
            if event.get("parent_id"):
                by_parent.setdefault(str(event["parent_id"]), []).append(event)
        self._events_by_asset = by_asset
        self._events_by_parent = by_parent
        self._events_all = result

    def events(self, *, asset_id: str | None = None) -> list[dict[str, Any]]:
        started = time.perf_counter()
        if asset_id is not None and asset_id not in self._events_by_asset:
            targeted = HistoricalAssetGraph(self.store, self.league_id, self.current_data)
            targeted._records_cache.update(
                self.store.asset_event_records(self.league_id, asset_id),
            )
            targeted._build_event_indexes()
            self._events_by_asset[asset_id] = list(
                targeted._events_by_asset.get(asset_id, []),
            )
        elif asset_id is None:
            self._ensure_event_indexes()
        rows = (
            self._events_all or []
            if asset_id is None
            else self._events_by_asset.get(asset_id, [])
        )
        result = list(rows)
        self._record_query(started, len(result))
        return result

    def ownership_intervals(self, asset_id: str) -> list[dict[str, Any]]:
        events = self.events(asset_id=asset_id)
        completed = [
            event for event in events
            if event["event_status"].casefold() in COMPLETED_STATUSES
            and event["event_type"] not in {"roster_snapshot", "pick_snapshot"}
        ]
        snapshots = [event for event in events if event["event_type"] == "roster_snapshot"]
        ambiguous = {e['event_id'] for e in completed if not e.get('occurred_at')}
        clocks = {}
        for event in completed:
            clocks.setdefault((event.get('occurred_at'), event.get('parent_id')), []).append(event)
        # Separate transactions sharing a clock have no established order.
        for event in completed:
            if sum(1 for stamp, parent in clocks if stamp == event.get('occurred_at') and parent != event.get('parent_id')):
                ambiguous.add(event['event_id'])
        intervals: list[OwnershipInterval] = []
        active: dict[str, Any] | None = None
        for event in completed:
            outgoing = event.get("from_franchise_id")
            incoming = event.get("to_franchise_id")
            if outgoing and active and active["franchise_id"] == outgoing:
                intervals.append(self._close_interval(active, event, "uncertain_chronology" if ambiguous else "verified"))
                active = None
            if incoming:
                if active and active["franchise_id"] != incoming:
                    intervals.append(self._close_interval(active, event, "warning_unobserved_transition"))
                active = {
                    "asset_id": asset_id, "franchise_id": incoming,
                    "event": event, "sources": [event["event_id"]],
                }
        snapshot_owners = [event["to_franchise_id"] for event in snapshots if event.get("to_franchise_id")]
        latest_snapshot_owner = snapshot_owners[-1] if snapshot_owners else None
        if active:
            status = "uncertain_chronology" if ambiguous else "verified" if latest_snapshot_owner in {None, active["franchise_id"]} else "warning_snapshot_disagreement"
            intervals.append(OwnershipInterval(
                asset_id=asset_id, franchise_id=active["franchise_id"],
                acquisition_event_id=active["event"]["event_id"],
                acquired_at=active["event"]["occurred_at"], disposition_event_id=None,
                disposed_at=None, duration_days=None, season=active["event"]["season"],
                season_end_owner=False, source_event_ids=tuple(active["sources"]),
                reconciliation_status=status,
            ))
        elif latest_snapshot_owner:
            snapshot = snapshots[-1]
            intervals.append(OwnershipInterval(
                asset_id=asset_id, franchise_id=latest_snapshot_owner,
                acquisition_event_id=snapshot["event_id"], acquired_at=snapshot["occurred_at"],
                disposition_event_id=None, disposed_at=None, duration_days=None,
                season=snapshot["season"], season_end_owner=False,
                source_event_ids=(snapshot["event_id"],),
                reconciliation_status="snapshot_only",
            ))
        return [asdict(interval) for interval in intervals]

    def player_season_summaries(self, player_id: str) -> list[dict[str, Any]]:
        raw_id = player_id.removeprefix("DTOS-P-")
        self._ensure_player_indexes(raw_id)
        rows = list((self._player_rows_by_id or {}).get(raw_id, []))
        league_settings = {
            int(row["season"]): row["payload"].get("scoring_settings") or {}
            for row in self._records("league_season")
        }
        by_season: dict[int, list[dict[str, Any]]] = {}
        for row in rows:
            by_season.setdefault(int(row["season"]), []).append(row)
        summaries = []
        open_season = _open_scoring_season()
        for season, season_rows in sorted(by_season.items()):
            observed = [row for row in season_rows if row["payload"].get("fantasy_points") is not None]
            points = round(sum(float(row["payload"]["fantasy_points"]) for row in observed), 2) if observed else None
            weeks = {int(row["week"]) for row in observed if row.get("week")}
            expected = set(range(1, 19))
            player_totals = (self._player_totals_by_season or {}).get(season, {})
            ordered = sorted(player_totals.items(), key=lambda item: (-item[1], item[0]))
            rank = next((index for index, item in enumerate(ordered, 1) if item[0] == raw_id), None)
            franchises = tuple(dict.fromkeys(str(row["franchise_id"]) for row in sorted(season_rows, key=lambda item: item.get("week") or 0) if row.get("franchise_id")))
            summary = PlayerSeasonSummary(
                player_id=canonical_player_id(raw_id), season=season,
                scoring_settings_version=self._settings_version(league_settings.get(season, {})),
                games_observed=len(observed),
                starts=sum(row["payload"].get("starter") is True for row in season_rows),
                bench_appearances=sum(row["payload"].get("starter") is False for row in season_rows),
                fantasy_points=points,
                points_per_game=round(points / len(observed), 2) if points is not None and observed else None,
                overall_rank=rank, positional_rank=self._positional_rank(raw_id, player_totals),
                starter_points=(round(sum(float(row["payload"]["fantasy_points"]) for row in observed if row["payload"].get("starter")), 2)
                    if any(row["payload"].get("starter") for row in observed) and not any(row["payload"].get("starter") and row["payload"].get("fantasy_points") is None for row in season_rows) else None),
                end_of_season_franchise_id=None,
                franchise_ids=franchises,
                completeness_percentage=round(100 * len(weeks) / 18, 1),
                missing_weeks=tuple(sorted(expected - weeks)),
                source_record_ids=tuple(sorted(str(row["source_record_id"]) for row in season_rows)),
                status="in_progress" if season >= open_season else "complete" if len(weeks) == 18 else "incomplete",
            )
            summary_row = asdict(summary)
            summary_row['unknown_role_appearances'] = sum(row['payload'].get('starter') is None for row in season_rows)
            latest_scored = max((int(row.get('week') or 0) for row in observed), default=None)
            latest_owners = {row.get('franchise_id') for row in observed
                             if int(row.get('week') or 0) == latest_scored}
            summary_row['last_scored_franchise_id'] = next(iter(latest_owners)) if len(latest_owners) == 1 else None
            summary_row['scoring_conflicts'] = [{'week': row.get('week'),
                'reason': row['payload'].get('scoring_conflict_reason') or 'Retained scoring conflict'}
                for row in season_rows if row['payload'].get('scoring_conflict')]
            summary_row['observed_roster_franchise_ids'] = sorted({row.get('franchise_id') for row in self._records('roster_snapshot')
                if row['season'] == season and raw_id in set(map(str, row['payload'].get('players') or ())) and row.get('franchise_id')})
            summary_row['production_scope'] = 'Observed season weeks, not production attributed to a trade or holding interval'
            summaries.append(summary_row)
        return summaries

    def player_score_observations(self, player_id: str, season: int) -> list[dict[str, Any]]:
        """Use the same retained index as the dossier without decoding another archive."""
        raw_id = player_id.removeprefix("DTOS-P-")
        with self._index_lock:
            self._ensure_player_indexes(raw_id)
            return [row for row in self._player_rows_by_id.get(raw_id, ())
                    if row.get("season") == season]

    def _ensure_player_indexes(self, player_id: str) -> None:
        from src.core.history_context.recovery import HistoricalRecoveryUnavailable
        with self._index_lock:
            if self._player_totals_by_season is None:
                try:
                    self._player_totals_by_season = self.store.player_week_totals(self.league_id)
                except PlayerWeekIndexLimit:
                    self._player_totals_by_season = {}
                    self._partial_record_families.add('player_week_comparison_limit')
                except HistoricalRecoveryUnavailable:
                    self._player_totals_by_season = {}
                    self._partial_record_families.add('player_week')
            if player_id not in self._player_rows_by_id:
                reader = getattr(self.store, 'optional_records', self.store.records)
                _, rows = reader(self.league_id, 'player_week',
                    player_id=player_id, limit=100_000)
                self._player_rows_by_id[player_id] = reconcile_player_weeks(rows)
                while len(self._player_rows_by_id) > PLAYER_DOSSIER_CACHE_LIMIT:
                    self._player_rows_by_id.popitem(last=False)
            self._player_rows_by_id.move_to_end(player_id)
            self._approximate_size_bytes = self._estimate_index_size()

    def player_dossier(self, player_id: str) -> dict[str, Any]:
        canonical_id = canonical_player_id(player_id.removeprefix("DTOS-P-"))
        cache_key = (
            self.league_id,
            str(self._cache_metadata.get("dataset_version") or "unversioned"),
            HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
            _open_scoring_season(),
            canonical_id,
        )
        with self._index_lock:
            cached = self._player_dossiers.get(cache_key)
            if cached is not None:
                self._player_dossier_hits += 1
                self._player_dossiers.move_to_end(cache_key)
                return {**copy.deepcopy(cached), 'current_owner_observation': self.current_asset_observation(canonical_id)}
            dossier = self._build_player_dossier(player_id, canonical_id)
            self._player_dossiers[cache_key] = dossier
            self._player_dossiers.move_to_end(cache_key)
            while len(self._player_dossiers) > PLAYER_DOSSIER_CACHE_LIMIT:
                self._player_dossiers.popitem(last=False)
            self._player_dossier_build_count += 1
            return {**copy.deepcopy(dossier), 'current_owner_observation': self.current_asset_observation(canonical_id)}

    def _build_player_dossier(
        self, player_id: str, canonical_id: str,
    ) -> dict[str, Any]:
        events = self.events(asset_id=canonical_id)
        draft_events = [event for event in events if "draft_selection" in event["event_type"]]
        origin = draft_events[0] if draft_events else None
        return {
            "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
            "identity": self.player_identity(player_id),
            "league_origin": origin or {
                "event_type": "waiver_or_free_agency_or_unavailable",
                "missing_reasons": ["No verified draft selection exists in imported Sleeper history."],
            },
            "season_summaries": self.player_season_summaries(player_id),
            "ownership_timeline": events,
            "ownership_intervals": self.ownership_intervals(canonical_id),
            "trades": self.player_trades(player_id),
            "waiver_and_free_agent_history": [
                event for event in events
                if event["event_type"] in {
                    "waiver_addition", "waiver_drop", "free_agent_addition",
                    "free_agent_drop", "commissioner_addition", "commissioner_drop",
                }
            ],
            "limitations": [
                "Historical value at event remains unavailable without a timestamped valuation snapshot.",
                "Missing Sleeper observations are not converted to zero.",
            ] + (["Historical comparison ranks unavailable: league-wide preparation exceeds the bounded index; supported individual scores remain available."]
                 if 'player_week_comparison_limit' in self._partial_record_families else [])
                + (["Historical scoring is partial or unavailable; supported observations are shown without filling missing scores or lineup roles."]
                   if 'player_week' in self._partial_record_families else []),
        }

    def current_asset_observation(self, asset_id: str) -> dict[str, Any]:
        """Current prepared Sleeper holding, never inferred from historic legs."""
        from src.core.history_context.timestamps import canonical_utc_timestamp
        data = self.current_data
        metadata = data.get('ownership_source_observation') or {}
        scoped = str(metadata.get('league_id')) == self.league_id
        observation = {'current_observed_owner': None, 'current_observed_owner_name': None,
                       'as_of': None, 'state': 'unavailable', 'source': 'Prepared current Sleeper ownership'}
        observation['observation_kind'] = metadata.get('observation_kind') if scoped else 'Prepared source observation; timing unavailable'
        observation['source_generation'] = self._cache_metadata.get('dataset_version') or self.store.dataset_version(self.league_id)
        observation['ownership_source_generations'] = metadata.get('source_generations', {}) if scoped else {}
        if str((data.get('league') or {}).get('league_id')) != self.league_id:
            return observation
        teams = {str(t.get('roster_id')): t for t in data.get('teams') or [] if isinstance(t, dict)}
        if asset_id.startswith('DTOS-P-'):
            player = asset_id.removeprefix('DTOS-P-')
            owners = {rid for rid, team in teams.items() if any(
                str(p.get('id') or p.get('player_id')) == player
                for p in team.get('players') or [] if isinstance(p, dict))}
        elif asset_id.startswith('PICK-'):
            parts = self._pick_parts(asset_id)
            rows = [p for p in data.get('pick_ledger') or [] if isinstance(p, dict)
                    and all(str(p.get(field)) == parts.get(key) for field, key in (
                        ('season', 'season'), ('round', 'round'), ('original_roster_id', 'original_roster')))]
            if any(str(p.get('league_id') or self.league_id) != self.league_id for p in rows):
                return observation
            owners = {str(p.get('current_owner_id')) for p in rows}
        else:
            return observation
        if len(owners) != 1:
            observation['state'] = 'conflicted' if owners else 'unavailable'
            return observation
        owner = next(iter(owners))
        if owner not in teams or not owner.isdigit() or int(owner) < 1:
            return observation
        team = teams[owner]
        observation.update(current_observed_owner=franchise_id(self.league_id, owner),
                           current_observed_owner_name=team.get('team_name') or team.get('owner') or f'Franchise {owner}',
                           as_of=canonical_utc_timestamp(metadata.get('observed_at') if scoped else
                               data.get('last_sync') or data.get('updated_at') or (data.get('league') or {}).get('last_refresh')),
                           state='observed')
        return observation

    def refresh_current_observation(self, data: dict[str, Any]) -> None:
        """Refresh retrieval metadata without rebuilding indexes or writing history."""
        with self._index_lock:
            previous = self.current_data
            self.current_data = data
            fields = ('ownership_source_observation', 'last_sync', 'updated_at')
            if any(previous.get(key) != data.get(key) for key in fields):
                self._timelines.clear()

    def recipient_production(self, player_id: str, franchise_id: str, *, minimum_season: int | None = None) -> dict[str, Any]:
        """Supported franchise/week subtotals, never whole-season trade credit."""
        raw_id = player_id.removeprefix('DTOS-P-')
        self._ensure_player_indexes(raw_id)
        rows = [r for r in self._player_rows_by_id.get(raw_id, ()) if r.get('franchise_id') == franchise_id
                and (minimum_season is None or r['season'] >= minimum_season)]
        observed_rows = sorted(rows, key=lambda r: (int(r['season']), int(r['week']) if r.get('week') is not None else -1))
        known = [r for r in rows if r['payload'].get('fantasy_points') is not None]
        def subtotal(values):
            return round(sum(r['payload']['fantasy_points'] for r in values), 2) if values else None
        return {'player_id': canonical_player_id(raw_id), 'franchise_id': franchise_id,
                'observed_roster_points': subtotal(known),
                'started_points': subtotal([r for r in known if r['payload'].get('starter') is True]),
                'bench_points': subtotal([r for r in known if r['payload'].get('starter') is False]),
                'unknown_role_points': subtotal([r for r in known if r['payload'].get('starter') is None]),
                'observed_weeks': [{'season': r['season'], 'week': r['week'],
                                    'points': r['payload'].get('fantasy_points'),
                                    'role': r['payload'].get('lineup_role', 'unknown'),
                                    'conflict': r['payload'].get('scoring_conflict', False)} for r in observed_rows],
                'scored_observations': len(known), 'membership_observations': len(rows),
                'missing_score_observations': len(rows) - len(known),
                'supported_starts': sum(r['payload'].get('starter') is True for r in rows),
                'unknown_role_observations': sum(r['payload'].get('starter') is None for r in rows),
                'ownership_intervals': [i for i in self.ownership_intervals(canonical_player_id(raw_id)) if i['franchise_id'] == franchise_id],
                'complete_holding_period_points': None,
                'scope': 'Unallocated observed recipient-franchise roster weeks' + (f' from source season {minimum_season} onward' if minimum_season else '') + ', not season totals or an exact trade-benefit allocation.',
                'limitation': 'Exact holding-period production unavailable without supported week time bounds and interval admission. Boundary weeks, uncertain transitions and reacquisitions are not allocated. Missing periods are not zero; team success is not causal trade credit.'}

    def franchise_label(self, identity: str | None, season: int | None) -> str:
        if identity is None:
            return 'Unavailable franchise'
        rows = [r for r in self._records('franchise_identity')
                if r.get('franchise_id') == identity and r.get('season') == season]
        payload = rows[0]['payload'] if len(rows) == 1 else {}
        return payload.get('dtos_display_name') or 'Franchise ' + identity.rsplit(':', 1)[-1]

    def asset_label(self, identity: str, season: int | None) -> str:
        if identity.startswith('DTOS-P-'):
            return self.player_identity(identity)['display_label']
        if identity.startswith('PICK-'):
            parts = self._pick_parts(identity)
            original = self.franchise_label(franchise_id(self.league_id, parts.get('original_roster')), season)
            return f"{parts.get('season')} Round {parts.get('round')} · originally {original}"
        return 'Exact asset identity unavailable'

    def trade_reference(self, reference: str) -> dict | None:
        """Resolve an exact retained transaction reference without pricing it."""
        raw = reference.rsplit('-', 1)[-1] if reference.startswith(('TRADE-', 'TX-')) else reference
        row = self.store.transaction_record(self.league_id, raw)
        if not row or row['entity_type'] != 'trade' or str(row['payload'].get('status')).casefold() not in COMPLETED_STATUSES:
            return None
        source = self._source_league(row)
        if reference.startswith('TRADE-') and reference != canonical_trade_id(source, raw):
            return None
        if reference.startswith('TX-') and reference != canonical_transaction_id(source, raw):
            return None
        parties = [self.franchise_label(franchise_id(self.league_id, roster), row['season']) for roster in row['payload'].get('roster_ids') or []]
        return {'url': '/trades/history/' + raw, 'transaction_id': raw,
                'participating_franchises': [franchise_id(self.league_id, roster) for roster in row['payload'].get('roster_ids') or []],
                'label': f"{row['season']} · {row.get('occurred_at') or 'Date unavailable'} · " + ' ↔ '.join(parties)}

    def player_trades(self, player_id: str) -> list[dict[str, Any]]:
        canonical_id = canonical_player_id(player_id.removeprefix("DTOS-P-"))
        transaction_ids = {
            event["source_record_id"] for event in self.events(asset_id=canonical_id)
            if event["event_type"] == "trade" and event.get("parent_id")
        }
        dossiers = [self.trade_dossier(transaction_id) for transaction_id in transaction_ids]
        return sorted(
            (dossier for dossier in dossiers if dossier is not None),
            key=lambda item: (
                item["season"], item["week"] or 0, item["occurred_at"] or "",
                item["trade_id"],
            ),
            reverse=True,
        )

    def pick_dossier(self, pick_id: str) -> dict[str, Any] | None:
        events = self.events(asset_id=pick_id)
        if not events and not pick_id.startswith("PICK-"):
            return None
        parts = self._pick_parts(pick_id)
        exercise = next((event for event in events if event["event_type"] == "pick_exercise"
                         and event["event_status"].casefold() in COMPLETED_STATUSES), None)
        selected_player = None
        if exercise:
            candidates = self.store.asset_event_records(
                self.league_id, pick_id,
            )["draft_pick"]
            row = next((row for row in candidates if str(row['source_record_id']) == str(exercise['source_record_id'])), None)
            if row and row.get("player_id"):
                selected_player = canonical_player_id(str(row["player_id"]))
        # Preserve chronology, including a return to a previous owner. Global
        # deduplication destroys A -> B -> A and conceals incomplete transfers.
        owners: list[str] = []
        chain_gaps: list[str] = []
        transfers = [event for event in events if event['event_type'] not in {'pick_snapshot', 'pick_exercise'}
                     and event['event_status'].casefold() in COMPLETED_STATUSES]
        clocks = [self._parse_time(event.get('occurred_at')) for event in transfers]
        uncertain_chronology = None in clocks or len(clocks) != len(set(clocks))
        if not uncertain_chronology:
            transfers = [event for _, event in sorted(zip(clocks, transfers), key=lambda pair: pair[0])]
        for event in transfers:
            outgoing = event.get("from_franchise_id")
            incoming = event.get("to_franchise_id")
            if outgoing and not owners:
                owners.append(outgoing)
            elif outgoing and owners[-1] != outgoing:
                chain_gaps.append(event["event_id"])
            if incoming and (not owners or owners[-1] != incoming):
                owners.append(incoming)
        current = self.current_asset_observation(pick_id) if not exercise else {}
        owner = current.get('current_observed_owner')
        last_transfer = transfers[-1] if transfers and not uncertain_chronology else None
        last_holder = last_transfer.get('to_franchise_id') if last_transfer else None
        transition_unresolved = bool(owner and (chain_gaps or uncertain_chronology or last_holder and owner != last_holder))
        original_franchise = franchise_id(self.league_id, parts.get('original_roster'))
        def historical_label(franchise, season):
            reader = getattr(self.store, 'retained_franchise_label', None)
            retained = reader(self.league_id, season, franchise) if reader else None
            return retained if isinstance(retained, str) and retained else self.franchise_label(franchise, season)
        readable_events = [{**event,
                            'from_franchise_name': self.franchise_label(event.get('from_franchise_id'), event.get('season')),
                            'to_franchise_name': self.franchise_label(event.get('to_franchise_id'), event.get('season'))}
                           for event in events]
        return {
            "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
            "pick_id": pick_id,
            "season": parts.get("season"), "round": parts.get("round"),
            "original_franchise_id": original_franchise,
            "original_franchise_season_label": historical_label(original_franchise, exercise['season']) if exercise else None,
            "owner_chain": owners,
            "ownership_chain_gaps": chain_gaps,
            "current_owner": owner,
            "current_owner_observation": current,
            "current_owner_transition_unresolved": transition_unresolved,
            "last_observed_holder": last_holder,
            "last_observed_holder_name": historical_label(last_holder, last_transfer['season']) if last_holder else None,
            "events": readable_events,
            "exercised": bool(exercise), "conversion_state": "confirmed" if exercise else "not_confirmed_from_available_evidence", "selected_player_id": selected_player,
            "selected_player_url": f"/players/{selected_player.removeprefix('DTOS-P-')}" if selected_player else None,
            "selected_player_name": self.player_identity(selected_player)['display_label'] if selected_player else None,
            "selected_player_observation": self.current_asset_observation(selected_player) if selected_player else None,
            "slot_status": "determined" if exercise else "unknown",
            "reconciliation_status": ("current_source_transition_unresolved" if transition_unresolved else
                                      "uncertain_chronology" if uncertain_chronology else "ownership_chain_gap" if chain_gaps else
                                      "verified" if owners else "no_historical_events"),
            "provenance": ["Sleeper drafts", "Sleeper traded-pick transaction snapshots"],
        }

    def trade_dossiers(self) -> list[dict[str, Any]]:
        if self._trade_dossiers_cache is not None:
            return list(self._trade_dossiers_cache)
        with self._index_lock:
            if self._trade_dossiers_cache is not None:
                return list(self._trade_dossiers_cache)
            return self._build_trade_dossiers()

    def _build_trade_dossiers(self) -> list[dict[str, Any]]:
        dossiers = []
        self._ensure_event_indexes()
        for row in self._records("trade"):
            payload = row["payload"]
            trade_id = canonical_trade_id(self._source_league(row), row["source_record_id"])
            trade_events = list(self._events_by_parent.get(trade_id, []))
            intelligence = self._trade_time_intelligence(row, trade_events)
            dossiers.append({
                "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
                "trade_id": trade_id, "transaction_id": row["source_record_id"],
                "season": row["season"], "week": row["week"],
                "occurred_at": row.get("occurred_at"),
                "status": str(payload.get("status") or "unknown"),
                "participating_franchises": [franchise_id(self.league_id, roster) for roster in payload.get("roster_ids") or []],
                "asset_events": trade_events,
                "faab": payload.get("waiver_budget") or [],
                "value_at_trade": intelligence["side_totals"],
                "value_at_trade_availability": intelligence["coverage_state"],
                "trade_time_intelligence": intelligence,
                "current_value_label": "Current value is intentionally separate from historical value.",
                "source": self._source(row),
                "raw_transaction": payload,
            })
        dossiers.sort(key=lambda item: (item["season"], item["week"] or 0, item["occurred_at"] or "", item["trade_id"]), reverse=True)
        self._trade_dossiers_cache = dossiers
        self._trade_by_id = {
            key: dossier
            for dossier in dossiers
            for key in (dossier["trade_id"], dossier["transaction_id"])
        }
        return list(dossiers)

    def trade_dossier(self, transaction_id: str) -> dict[str, Any] | None:
        cached = self._trade_by_id.get(transaction_id)
        if cached is not None:
            return cached
        prefix = f"TRADE-{self.league_id}-"
        if transaction_id.startswith(prefix):
            raw_id = transaction_id[len(prefix):]
        elif transaction_id.startswith("TRADE-"):
            _, _, raw_id = transaction_id.removeprefix("TRADE-").partition("-")
        else:
            raw_id = transaction_id
        row = self.store.transaction_record(self.league_id, raw_id)
        if row is None or row["entity_type"] != "trade":
            return None
        payload = row["payload"]
        trade_id = canonical_trade_id(self._source_league(row), row["source_record_id"])
        if transaction_id.startswith("TRADE-") and transaction_id != trade_id:
            return None
        asset_ids = {
            canonical_player_id(str(player))
            for player in [*(payload.get("adds") or {}), *(payload.get("drops") or {})]
        }
        asset_ids.update(
            canonical_pick_id(
                pick.get("season") or "UNKNOWN", pick.get("round") or "UNKNOWN",
                pick.get("roster_id") or "UNKNOWN",
            )
            for pick in payload.get("draft_picks") or []
        )
        trade_events = [
            event
            for asset_id in sorted(asset_ids)
            for event in self.events(asset_id=asset_id)
            if event.get("parent_id") == trade_id
        ]
        intelligence = self._trade_time_intelligence(row, trade_events)
        dossier = {
            "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
            "trade_id": trade_id, "transaction_id": row["source_record_id"],
            "season": row["season"], "week": row["week"],
            "occurred_at": row.get("occurred_at"),
            "status": str(payload.get("status") or "unknown"),
            "participating_franchises": [
                franchise_id(self.league_id, roster)
                for roster in payload.get("roster_ids") or []
            ],
            "asset_events": trade_events,
            "faab": payload.get("waiver_budget") or [],
            "value_at_trade": intelligence["side_totals"],
            "value_at_trade_availability": intelligence["coverage_state"],
            "trade_time_intelligence": intelligence,
            "current_value_label": "Current value is intentionally separate from historical value.",
            "source": self._source(row), "raw_transaction": payload,
        }
        self._trade_by_id[raw_id] = dossier
        self._trade_by_id[trade_id] = dossier
        return dossier

    def trade_timeline(self, transaction_id: str):
        from .timeline import timeline
        before = self.store.dataset_version(self.league_id)
        def unknown_packages(result):
            result = copy.deepcopy(result)
            result['next_exchanges'] = []
            for branch in result['branches']:
                branch['next_exchange'] = {'state': 'unknown', 'trade_id': None,
                    'reason': 'Source evidence changed while reading; reload before following a package.'}
            return result
        if transaction_id in self._timelines:
            self._timelines.move_to_end(transaction_id)
            cached = self._timelines[transaction_id]
            return copy.deepcopy(cached) if cached['generation'] == before else unknown_packages(cached)
        dossier = self.trade_dossier(transaction_id)
        if dossier is None or dossier['status'].casefold() not in COMPLETED_STATUSES:
            return None
        result = timeline(self, dossier)
        if self.store.dataset_version(self.league_id) != before:
            return unknown_packages(result)  # Never cache a mixed-generation package.
        self._timelines[transaction_id] = result
        while len(self._timelines) > 32:
            self._timelines.popitem(last=False)
        return copy.deepcopy(result)

    def trade_time_coverage(self) -> dict[str, Any]:
        """Return bounded canonical timestamp/process coverage by season."""
        dossiers = self.trade_dossiers()
        seasons: dict[str, dict[str, int]] = {}
        totals = {
            "historical_trade_count": len(dossiers), "timestamped_trade_count": 0,
            "execution_value_complete_count": 0,
            "execution_value_partial_count": 0,
            "execution_value_unavailable_count": 0,
            "process_gradable_count": 0, "process_not_gradable_count": 0,
        }
        for dossier in dossiers:
            bucket = seasons.setdefault(str(dossier["season"]), {
                key: 0 for key in totals
            })
            bucket["historical_trade_count"] += 1
            if dossier.get("occurred_at"):
                totals["timestamped_trade_count"] += 1
                bucket["timestamped_trade_count"] += 1
            intelligence = dossier["trade_time_intelligence"]
            coverage_key = {
                "complete": "execution_value_complete_count",
                "partial": "execution_value_partial_count",
            }.get(intelligence["coverage_state"], "execution_value_unavailable_count")
            totals[coverage_key] += 1
            bucket[coverage_key] += 1
            process_key = (
                "process_gradable_count" if intelligence["process_state"] == "gradable"
                else "process_not_gradable_count"
            )
            totals[process_key] += 1
            bucket[process_key] += 1
        return {
            **totals, "by_season": seasons,
            "timestamp_contract": "provider_created_then_status_updated_utc",
            "later_observation_substitution": 0,
            "unavailable_assets_treated_as_zero": 0,
        }

    def _trade_time_intelligence(
        self, row: dict[str, Any], events: list[dict[str, Any]],
    ) -> dict[str, Any]:
        occurred_at = row.get("occurred_at")
        unique_assets = list(dict.fromkeys(
            event["asset_id"] for event in events if event.get("asset_id")
        ))
        if not occurred_at:
            return {
                "coverage_state": "unavailable_without_timestamped_valuation",
                "process_state": "not_gradable", "outcome_state": "separate_current_state",
                "valued_assets": 0, "total_assets": len(unique_assets),
                "coverage_percentage": 0.0, "side_totals": {}, "assets": [],
                "confidence": 0, "reason": "provider_timestamp_unavailable",
            }
        store = self._intelligence_store
        if store is None:
            from src.core.intelligence_memory import intelligence_checkpoint_store
            store = intelligence_checkpoint_store
        from types import SimpleNamespace
        from src.core.intelligence_memory.confidence import temporal_confidence
        from src.core.intelligence_memory.market_memory import market_context_id
        from src.core.historical_intelligence.market_comparison import (
            comparison_reason, observation_clocks, trade_observation_admission)
        from src.core.history_context.timestamps import canonical_utc_timestamp
        boundary = canonical_utc_timestamp(occurred_at)
        asset_rows, compare = [], []
        for asset_id in unique_assets:
            is_pick = asset_id.startswith('PICK-')
            if is_pick:
                parts = self._pick_parts(asset_id)
                memory_id = f"pick:{parts.get('season')}:{parts.get('round')}:{parts.get('original_roster')}"
            else:
                memory_id = 'player:' + asset_id.removeprefix('DTOS-P-')
            kinds = ('future_pick', 'pick') if is_pick else ('player',)
            def admission(candidate):
                return trade_observation_admission(candidate, asset_id=memory_id,
                    league_ids=(self.league_id, (row.get('payload') or {}).get('source_league_id')), boundary=boundary)

            contexts = tuple(market_context_id(asset_type=kind, scoring_profile_id=None) for kind in kinds)
            observation = store.observation_at_or_before(asset_id=memory_id,
                market_context_id=contexts[0] if len(contexts) == 1 else contexts, event_at=occurred_at,
                eligible=lambda candidate: admission(candidate)[0] is not None, reject_conflicts=True)
            retained = observation
            if retained is None and hasattr(store, 'observations'):
                latest = []
                for kind in kinds:
                    rows = store.observations(asset_id=memory_id,
                        market_context_id=market_context_id(asset_type=kind, scoring_profile_id=None), limit=1)
                    if isinstance(rows, list):
                        latest.extend(rows)
                retained = max(latest, key=lambda r: r.observed_at) if latest else None
            clocks = observation_clocks(observation, boundary) if observation else None
            identity, issue = admission(observation) if observation else (None, None)
            if retained is not None and observation is None:
                _, issue = admission(retained)
                issue = issue or 'No unique latest compatible pre-trade quote can be established from retained evidence.'
            # A rejected foreign-scope record is not a public raw quote.
            retained_for_display = retained if issue not in (
                'Retained observation belongs to a different league context.',
                'Retained observation has a different exact asset identity.',
                'Retained observation has unavailable source metadata.') else None
            value = observation.canonical_value if observation and identity and clocks else None
            quote_age = None
            if value is not None:
                from src.core.intelligence_memory.timestamps import observation_time
                quote_age = (observation_time(boundary) - observation_time(clocks['oldest_quote_at'])).total_seconds()
            confidence, reason = temporal_confidence(clocks['oldest_quote_at'] if clocks else None, occurred_at)
            entry = {'asset_id': asset_id, 'asset_name': self.asset_label(asset_id, row.get('season')), 'value': value,
                'match_state': ('EXACT' if clocks and clocks['oldest_quote_at'] == boundary and clocks['source_knowledge_at'] == boundary else 'DATED_ESTIMATE') if value is not None else 'UNAVAILABLE',
                'observation_id': observation.observation_id if observation else None,
                'observed_at': clocks['quote_observed_at'] if clocks else None,
                'source_knowledge_at': clocks['source_knowledge_at'] if clocks else None,
                'retained_attachment_at': clocks['retained_attachment_at'] if clocks else None,
                'market_context_id': getattr(observation, "market_context_id", None) if observation else None,
                'provider_evidence': [r.__dict__ for r in getattr(observation, "provider_evidence", ())] if observation else [],
                'normalization_version': getattr(observation, "normalization_version", None) if observation else None,
                'comparison_identity': identity, 'temporal_confidence': min(confidence, getattr(observation, "confidence", 0)) if value is not None else 0,
                'source_quote_confidence': getattr(observation, 'confidence', None),
                'retained_observation': ({'provider_evidence': [r.__dict__ for r in retained_for_display.provider_evidence],
                                          'normalization_version': retained_for_display.normalization_version,
                                          'source_confidence': retained_for_display.confidence}
                                         if retained_for_display is not None else None),
                'quote_age_seconds': quote_age, 'age_basis': 'oldest admitted provider observation',
                'admission_reason': (issue or 'No quote in available exact asset/context evidence.' if value is None else
                                     'Compatible dated quote: not an exact trade-time observation.' if clocks['oldest_quote_at'] != boundary or clocks['source_knowledge_at'] != boundary else
                                     'Contemporaneous admitted evidence; whole-package coverage is assessed separately.'),
                'temporal_reason': reason, 'provenance': observation.provenance_type.value if observation else 'unavailable',
                'limitation': 'Dated estimates require event-stability evidence; proximity alone does not establish an exact price.'}
            asset_rows.append(entry)
            # Asset-type contexts are verified by exact lookup above. Shared
            # price units are compared using the admitted producer identity.
            compare.append(SimpleNamespace(market_value=value,
                market_provider='|'.join(sorted({r.provider for r in getattr(observation, "provider_evidence", ())})) if observation else None,
                market_context_id=str(identity), market_normalization_version=getattr(observation, "normalization_version", None) if observation else None,
                market_value_concept='canonical_market' if identity else None,
                market_comparison_identity=identity, market_observed_at=entry['observed_at']))
        # An unjoinable original pick is still consideration, not an absent
        # asset. Its missing exact identity cannot certify package coverage.
        for pick in (row.get('payload') or {}).get('draft_picks') or []:
            if future_pick_id(pick, row.get('season')) is not None:
                continue
            asset_rows.append({'asset_id': None, 'asset_name': f"{pick.get('season') or 'Year unavailable'} Round {pick.get('round') or '?'} · original franchise unavailable",
                               'value': None, 'match_state': 'UNAVAILABLE', 'provider_evidence': [],
                               'temporal_confidence': 0, 'admission_reason': 'Exact original-franchise/pick identity unavailable; no historical price is admitted.'})
            compare.append(SimpleNamespace(market_value=None))
        reason = comparison_reason(compare, boundary=occurred_at)
        complete = reason is None and bool(compare)
        exact = complete and all(r['match_state'] == 'EXACT' for r in asset_rows)
        destinations = {e['asset_id']:e.get('to_franchise_id') for e in events if e.get('to_franchise_id')}
        totals = {}
        if complete and all(destinations.get(r['asset_id']) for r in asset_rows):
            for r in asset_rows:
                side = destinations[r['asset_id']]
                totals[side] = totals.get(side, 0) + float(r['value'])
        return {'coverage_state': 'complete' if complete else 'partial' if any(r['value'] is not None for r in asset_rows) else 'unavailable',
            'process_state': 'gradable' if exact and len(totals) >= 2 else 'not_gradable',
            'fairness_state': 'comparable_exact_evidence' if exact and len(totals) >= 2 else 'estimated_comparison' if complete else 'unavailable',
            'outcome_state':'separate_current_state', 'valued_assets':sum(r['value'] is not None for r in asset_rows),
            'total_assets':len(asset_rows), 'coverage_percentage':round(100*sum(r['value'] is not None for r in asset_rows)/len(asset_rows),1) if asset_rows else 0,
            'side_totals':totals, 'assets':asset_rows, 'confidence':min((r['temporal_confidence'] for r in asset_rows), default=0),
            'reason':reason or 'complete_compatible_dated_evidence', 'later_observation_substitution':False,
            'unavailable_assets_are_zero':False, 'pick_hindsight_used':False}

    def transaction_archive(self) -> list[dict[str, Any]]:
        if self._transaction_archive_cache is not None:
            return list(self._transaction_archive_cache)
        rows = [*self._records("transaction"), *self._records("trade")]
        result = []
        for row in rows:
            payload = row["payload"]
            transaction_type = str(payload.get("type") or row["entity_type"])
            transaction_id = str(row["source_record_id"])
            malformed = any(payload.get(k) is not None and not isinstance(payload[k], dict) for k in ('adds', 'drops'))
            malformed |= any(payload.get(k) is not None and (not isinstance(payload[k], list)
                or any(not isinstance(p, dict) for p in payload[k])) for k in ('draft_picks', 'waiver_budget'))
            incomplete_pick = not malformed and any(future_pick_id(p, p.get('season')) is None
                for p in payload.get('draft_picks') or [])
            result.append({
                "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
                "transaction_id": canonical_transaction_id(self._source_league(row), transaction_id),
                "sleeper_transaction_id": transaction_id,
                "trade_dossier_url": f"/trades/history/{transaction_id}" if transaction_type == "trade" and not malformed and not incomplete_pick and str(payload.get('status') or '').casefold() in COMPLETED_STATUSES else None,
                "season": row["season"], "week": row["week"],
                "type": transaction_type, "status": payload.get("status") or "unknown",
                "occurred_at": row.get("occurred_at"), "roster_ids": payload.get("roster_ids") or [],
                "adds": payload.get("adds") if isinstance(payload.get('adds'), dict) else {},
                "drops": payload.get("drops") if isinstance(payload.get('drops'), dict) else {},
                "draft_picks": [p for p in payload.get('draft_picks') or [] if isinstance(p, dict)] if isinstance(payload.get('draft_picks'), list) else [],
                "waiver_budget": [p for p in payload.get('waiver_budget') or [] if isinstance(p, dict)] if isinstance(payload.get('waiver_budget'), list) else [],
                "malformed_consideration": malformed,
                "incomplete_pick_identity": incomplete_pick,
                "source": self._source(row), "raw": payload,
            })
        result.sort(key=lambda item: (item["season"], item["week"] or 0, item["occurred_at"] or "", item["transaction_id"]), reverse=True)
        self._transaction_archive_cache = result
        return list(result)

    def franchise_history(self, roster_id: str) -> dict[str, Any]:
        target = franchise_id(self.league_id, roster_id)
        records = {}
        for entity in ("franchise_identity", "season_standing", "weekly_roster", "roster_snapshot"):
            records[entity] = [row for row in self._records(entity) if row.get('franchise_id') == target]
        archive = self.transaction_archive()
        transactions = [row for row in archive if str(roster_id) in {str(value) for value in row["roster_ids"]}]
        from src.core.history_context.coverage import transaction_coverage_summary
        coverage = self.store.transaction_coverage(self.league_id) if hasattr(self.store, 'transaction_coverage') else {}
        coverage_by_season = {r['season']: r for r in coverage.get('seasons') or []}
        years = {int(row['season']) for values in records.values() for row in values} | set(coverage_by_season)
        return {
            "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
            "franchise_id": target, "identities": records["franchise_identity"],
            "standings": records["season_standing"],
            "roster_snapshots": records["weekly_roster"],
            "observed_season_roster_snapshots": records["roster_snapshot"],
            "roster_coverage_note": "Season roster snapshots are observed source holdings, not weekly historical rosters. Missing weekly rosters remain unavailable.",
            "transactions": transactions,
            "partial_historical_families": sorted(self._partial_record_families),
            "season_status": {str(season): transaction_coverage_summary(coverage_by_season.get(season) or {},
                # Retained source transactions establish partial season evidence
                # even when their franchise attribution is incomplete. A compact
                # checkpoint does not establish acquisition of all weekly buckets.
                records_present=any(r['season'] == season for r in archive))['state'] for season in sorted(years)},
            "season_status_meaning": "Transaction acquisition coverage, not calendar age or an overall historical grade.",
        }

    def search(self, query: str, limit: int = 50) -> list[dict[str, Any]]:
        needle = query.strip().casefold()
        if not needle:
            return []
        alias = _search_name(needle)

        def matches(label):
            return needle in str(label or '').casefold() or bool(alias and alias in _search_name(label))

        results: dict[tuple[str, str], dict[str, Any]] = {}
        current_players = self.current_data.get("players") or {}
        raw_player_ids = set(
            self.store.search_player_ids(self.league_id, needle, limit),
        )
        raw_player_ids.update(
            str(player_id)
            for player_id, player in current_players.items()
            if needle in str(player_id).casefold()
            or matches(player.get("full_name"))
            or needle in str(player.get("first_name") or "").casefold()
            or needle in str(player.get("last_name") or "").casefold()
        )
        for raw_id in sorted(raw_player_ids):
            identity = self.player_identity(raw_id)
            if needle in raw_id.casefold() or matches(identity["display_label"]) or needle in identity["canonical_id"].casefold():
                results[("player", identity["canonical_id"])] = {
                    "canonical_id": identity["canonical_id"], "result_type": "player",
                    "display_label": identity["display_label"],
                    "resolution_status": identity["resolution_status"],
                    "canonical_url": f"/players/{raw_id}", "historical_availability": "available",
                    "match_reason": "player identity or alias",
                }
        pick_ids = (
            self.store.distinct_pick_ids(self.league_id)
            if any(character.isdigit() for character in needle)
            else ()
        )
        for pick_id in pick_ids:
            if needle in pick_id.casefold():
                results[("pick", pick_id)] = {
                    "canonical_id": pick_id, "result_type": "pick",
                    "display_label": pick_id, "resolution_status": "resolved",
                    "canonical_url": f"/picks/{pick_id}",
                    "historical_availability": "available", "match_reason": "pick identity",
                }
        for trade in self.store.search_transaction_ids(self.league_id, needle, limit):
            if trade["entity_type"] != "trade":
                continue
            transaction_id = trade["source_record_id"]
            source_league = str(
                trade["payload"].get("source_league_id") or self.league_id
            )
            trade_id = canonical_trade_id(source_league, transaction_id)
            results[("trade", trade_id)] = {
                    "canonical_id": trade_id, "result_type": "trade",
                    "display_label": f"Trade {transaction_id}", "resolution_status": "resolved",
                    "canonical_url": f"/trades/history/{transaction_id}",
                    "historical_availability": "available", "match_reason": "transaction identity",
                }
        for row in self._records("franchise_identity"):
            payload = row["payload"]
            label = str(payload.get("dtos_display_name") or payload.get("sleeper_username") or row["franchise_id"])
            if matches(label) or needle in str(row["franchise_id"]).casefold():
                results[("franchise", str(row["franchise_id"]))] = {
                    "canonical_id": row["franchise_id"], "result_type": "franchise",
                    "display_label": label, "resolution_status": "resolved",
                    "canonical_url": f"/history/team/{row['franchise_id']}",
                    "historical_availability": "available", "relevant_season": row["season"],
                    "match_reason": "franchise or manager identity",
                }
        return list(results.values())[:limit]

    def _ensure_directory_ids(self) -> None:
        if self._directory_ids is not None:
            return
        with self._index_lock:
            if self._directory_ids is not None:
                return
            player_ids = set((self.current_data.get("players") or {}))
            player_ids.update(self.store.distinct_player_ids(self.league_id))
            pick_ids = set(self.store.distinct_pick_ids(self.league_id))
            self._directory_ids = {
                "player": sorted(str(value) for value in player_ids),
                "pick": sorted(pick_ids),
            }
            self._approximate_size_bytes = self._estimate_index_size()

    def asset_directory_page(
        self, *, asset_type: str | None = None, limit: int = 100,
        offset: int = 0,
    ) -> tuple[int, list[dict[str, Any]]]:
        started = time.perf_counter()
        self._ensure_directory_ids()
        kinds = (
            (asset_type,) if asset_type in {"player", "pick"}
            else () if asset_type
            else ("player", "pick")
        )
        references = [
            (kind, value)
            for kind in kinds
            for value in (self._directory_ids or {}).get(kind, [])
        ]
        selected = references[offset:offset + limit]
        records = []
        for kind, value in selected:
            if kind == "player":
                identity = self.player_identity(value)
                records.append({
                    **identity,
                    "canonical_url": f"/players/{identity['sleeper_player_id']}",
                    "historical_availability": "available",
                })
                continue
            events = self.events(asset_id=value)
            owners = [
                event["to_franchise_id"] for event in events
                if event.get("to_franchise_id")
                and event["event_status"].casefold() in COMPLETED_STATUSES
            ]
            records.append({
                "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
                "canonical_id": value, "asset_type": "pick",
                "display_label": value, "resolution_status": "resolved",
                "canonical_url": f"/picks/{value}",
                "historical_availability": "available",
                "current_owner": owners[-1] if owners else None,
            })
        self._record_query(started, len(records))
        return len(references), records

    def asset_directory(self) -> list[dict[str, Any]]:
        total, records = self.asset_directory_page(limit=max(self.index_asset_count, 1))
        if len(records) < total:
            _, records = self.asset_directory_page(limit=total)
        return records

    def coverage(self) -> dict[str, Any]:
        if self._coverage_cache is not None:
            return {**self._coverage_cache, "read_model": self.query_metrics()}
        entity_types = (
            "league_season", "franchise_identity", "season_standing", "weekly_roster",
            "matchup", "player_week", "transaction", "trade", "draft", "draft_pick",
            "pick_snapshot",
        )
        seasons, counts = self.store.entity_counts_by_season(
            self.league_id, entity_types,
        )
        event_statistics = self.store.compact_event_statistics(self.league_id)
        identity_coverage = self.store.compact_identity_coverage(self.league_id)
        current_ids = {str(value) for value in (self.current_data.get("players") or {})}
        historical_ids = set(identity_coverage.pop("historical_player_ids"))
        resolved_ids = set(identity_coverage.pop("resolved_provider_ids")) | current_ids
        unresolved_ids = sorted((historical_ids | current_ids) - resolved_ids)
        unresolved = [
            self.player_identity(player_id)
            for player_id in unresolved_ids
        ]
        identity_count = len(historical_ids | current_ids)
        quality = self.store.quality(self.league_id)
        latest = self.store.latest_completed_foundation(self.league_id)
        source_coverage = self.store.source_coverage(self.league_id) if hasattr(self.store, 'source_coverage') else {}
        acquired = source_coverage.get('seasons') or []
        acquisition_complete = bool(acquired) and all(
            isinstance(row.get('transactions'), dict) and row['transactions'].get('complete_acquisition')
            for row in acquired)
        self._coverage_cache = {
            "schema_version": HISTORICAL_ASSET_GRAPH_SCHEMA_VERSION,
            "historical_schema_version": HISTORICAL_SCHEMA_VERSION,
            "player_history_schema_version": PLAYER_HISTORY_SCHEMA_VERSION,
            "importer_version": IMPORTER_VERSION,
            "seasons": seasons, "counts_by_season": counts,
            "asset_event_count": len(self._events_all) if self._events_all is not None else event_statistics["asset_event_count"],
            "duplicate_event_ids": event_statistics["duplicate_event_ids"],
            "resolved_identity_count": identity_count - len(unresolved),
            "unresolved_identity_count": len(unresolved),
            "unresolved_identities": unresolved,
            "reconciliation_warnings": [issue for issue in quality if not issue.get("resolved")],
            "orphaned_events": event_statistics["orphaned_events"],
            "latest_successful_import": (latest or {}).get("completed_at"),
            "source_hashes_available": True,
            "structural_status": "complete" if seasons and event_statistics["duplicate_event_ids"] == 0 else "incomplete",
            "status": "complete" if seasons and event_statistics["duplicate_event_ids"] == 0 and acquisition_complete else "incomplete",
            "status_scope": "Observed structural integrity and supported transaction-period acquisition; not proof of every historical ownership transition",
            "source_acquisition_status": 'complete_supported_transaction_scope' if acquisition_complete else 'partial_or_unavailable',
            "source_coverage": source_coverage,
        }
        return {**self._coverage_cache, "read_model": self.query_metrics()}

    def _event(
        self, row: dict[str, Any], asset_id: str, asset_type: str,
        event_type: str, status: str, *, parent_id: str | None = None,
        from_roster: object | None = None, to_roster: object | None = None,
        original_roster: object | None = None, from_franchise: str | None = None,
        to_franchise: str | None = None, suffix: str = "",
    ) -> HistoricalAssetEvent:
        source_league = self._source_league(row)
        missing = []
        occurred = row.get("occurred_at")
        if not occurred:
            missing.append("Source did not provide an occurrence timestamp.")
        return HistoricalAssetEvent(
            event_id=canonical_event_id(
                self.league_id, row["entity_type"], row["season"], row.get("week") or "",
                row["source_record_id"], suffix,
            ), asset_id=asset_id, asset_type=asset_type, event_type=event_type,
            event_status=status, season=int(row["season"]), week=row.get("week"),
            occurred_at=occurred, observed_at=row.get("retrieved_at") or occurred or "",
            source_league_id=source_league, parent_id=parent_id,
            from_franchise_id=from_franchise or franchise_id(self.league_id, from_roster),
            to_franchise_id=to_franchise or franchise_id(self.league_id, to_roster),
            original_franchise_id=franchise_id(self.league_id, original_roster),
            source_provider=row.get("provider") or "Sleeper",
            source_record_id=row["source_record_id"],
            provenance=(
                f"{row.get('provider') or 'Sleeper'}:{source_league}:{row['source_record_id']}",
                f"Historical record schema {row.get('schema_version') or 'unknown'}",
            ), completeness="complete" if not missing else "incomplete",
            missing_reasons=tuple(missing),
        )

    def _source(self, row: dict[str, Any]) -> dict[str, Any]:
        payload = row["payload"]
        return {
            "provider": row.get("provider"), "source_league_id": self._source_league(row),
            "source_record_id": row["source_record_id"], "retrieved_at": row.get("retrieved_at"),
            "observed_at": row.get("observed_at"), "schema_version": row.get("schema_version"),
            "timestamp_provenance": row.get("timestamp_provenance"),
            "importer_version": payload.get("importer_version") or IMPORTER_VERSION,
            "source_hash": payload.get("source_hash") or self._hash(payload),
            "availability": row.get("availability"),
        }

    def _source_league(self, row: dict[str, Any]) -> str:
        return str(row["payload"].get("source_league_id") or row["payload"].get("league_id") or self.league_id)

    def _draft_type(self, draft_id: object) -> str:
        draft = next((row["payload"].get("draft") or {} for row in self._records("draft") if row["source_record_id"] == str(draft_id)), {})
        return str((draft.get("type") or draft.get("settings", {}).get("type") or "rookie")).casefold()

    @staticmethod
    def _movement_type(transaction_type: str, action: str) -> str:
        if transaction_type == "trade":
            return "trade"
        if transaction_type == "waiver":
            return f"waiver_{action}"
        if transaction_type in {"commissioner", "commissioner_transaction"}:
            return f"commissioner_{action}"
        return f"free_agent_{action}"

    def _close_interval(self, active: dict[str, Any], event: dict[str, Any], status: str = "verified") -> OwnershipInterval:
        acquired = self._parse_time(active["event"].get("occurred_at"))
        disposed = self._parse_time(event.get("occurred_at"))
        return OwnershipInterval(
            asset_id=active["asset_id"], franchise_id=active["franchise_id"],
            acquisition_event_id=active["event"]["event_id"],
            acquired_at=active["event"].get("occurred_at"),
            disposition_event_id=event["event_id"], disposed_at=event.get("occurred_at"),
            duration_days=(disposed - acquired).days if acquired and disposed else None,
            season=active["event"]["season"], season_end_owner=False,
            source_event_ids=tuple([*active["sources"], event["event_id"]]),
            reconciliation_status=status,
        )

    def _positional_rank(self, player_id: str, totals: dict[str, float]) -> int | None:
        position = str(self.player_identity(player_id)["metadata"].get("position") or "")
        if not position:
            return None
        if self._identity_positions is None:
            self._identity_positions = self.store.identity_positions()
        current_players = self.current_data.get("players") or {}

        def candidate_position(candidate: str) -> str:
            current = current_players.get(candidate) or {}
            return str(
                current.get("position")
                or (self._identity_positions or {}).get(candidate)
                or ""
            )

        peers = [
            (candidate, value) for candidate, value in totals.items()
            if candidate_position(candidate) == position
        ]
        peers.sort(key=lambda item: (-item[1], item[0]))
        return next((index for index, item in enumerate(peers, 1) if item[0] == player_id), None)

    def _all_player_identities(self) -> list[dict[str, Any]]:
        player_ids = {
            str(row.get("player_id")) for entity in ("player_week", "draft_pick")
            for row in self._records(entity) if row.get("player_id")
        } | {str(player_id) for player_id in (self.current_data.get("players") or {})}
        return [self.player_identity(player_id) for player_id in sorted(player_ids)]

    @staticmethod
    def _settings_version(settings: dict[str, Any]) -> str:
        return "SLEEPER-SCORING-" + hashlib.sha256(
            repr(sorted(settings.items())).encode()
        ).hexdigest()[:12].upper()

    @staticmethod
    def _hash(payload: dict[str, Any]) -> str:
        return hashlib.sha256(repr(sorted(payload.items())).encode()).hexdigest()

    @staticmethod
    def _parse_time(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    @staticmethod
    def _pick_parts(pick_id: str) -> dict[str, str]:
        try:
            season, remainder = pick_id.removeprefix("PICK-").split("-R", 1)
            round_number, original = remainder.split("-ORIG", 1)
        except ValueError:
            return {}
        return {"season": season, "round": round_number, "original_roster": original}
