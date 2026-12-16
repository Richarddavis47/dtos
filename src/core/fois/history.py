"""Adapter from canonical Historical Memory records to FOIS Results facts."""
from __future__ import annotations

from collections import defaultdict
from time import perf_counter
from typing import Any

from src.core.history_context.store import CanonicalHistoryStore as HistoricalStore


def _positive_int(value: Any) -> int | None:
    """Return a positive integer identity or explicit unavailability."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def load_results_history(
    store: HistoricalStore,
    league_id: str,
    *,
    metrics: dict[str, Any] | None = None,
    checkpoint_reader: Any = None,
) -> dict[str, dict[str, Any]]:
    """Build provider-free FOIS histories from immutable cached evidence."""
    from src.core.intelligence_memory import intelligence_checkpoint_store
    from src.core.intelligence_memory.checkpoint_flight import checkpoint_read_flight

    if checkpoint_reader is not None:
        return _load_results_history(
            store, league_id, metrics=metrics, checkpoint_reader=checkpoint_reader,
        )
    with checkpoint_read_flight(intelligence_checkpoint_store) as reader:
        result = _load_results_history(store, league_id, metrics=metrics, checkpoint_reader=reader)
        if metrics is not None:
            metrics["checkpoint_flight"] = reader.metrics()
    return result


def _load_results_history(
    store: HistoricalStore, league_id: str, *,
    metrics: dict[str, Any] | None = None, checkpoint_reader: Any,
) -> dict[str, dict[str, Any]]:
    started = perf_counter()
    _, standings = store.records(league_id, "season_standing", limit=10_000)
    _, playoffs = store.records(league_id, "playoff_result", limit=1_000)
    _, matchups = store.records(league_id, "matchup", limit=100_000)
    _, identities = store.records(league_id, "franchise_identity", limit=10_000)
    _, league_seasons = store.records(league_id, "league_season", limit=1_000)
    playoff_by_season = {
        int(row["season"]): row["payload"]
        for row in playoffs
        if row.get("season") is not None
    }
    league_size = {
        int(row["season"]): int(row["payload"].get("total_rosters") or 0) or None
        for row in league_seasons
        if row.get("season") is not None
    }
    league_status = {
        int(row["season"]): str(row["payload"].get("status") or "").casefold()
        for row in league_seasons
        if row.get("season") is not None
    }
    completed_seasons = {
        season for season, status in league_status.items() if status == "complete"
    }
    base_history_ms = round((perf_counter() - started) * 1000, 3)
    numeric_placement_seasons: set[int] = set()
    owners: dict[str, set[str]] = defaultdict(set)
    owner_by_roster_season: dict[tuple[str, int], str | None] = {}
    for row in identities:
        roster_id = str(row["payload"].get("sleeper_roster_id") or "")
        owner_id = str(row["payload"].get("owner_id") or "")
        if roster_id and owner_id:
            owners[roster_id].add(owner_id)
            if row.get("season") is not None:
                key = (roster_id, int(row["season"]))
                if key in owner_by_roster_season and owner_by_roster_season[key] != owner_id:
                    # Conflicting observations do not prove a handover time.
                    # Never choose an owner by record iteration order.
                    owner_by_roster_season[key] = None
                else:
                    owner_by_roster_season[key] = owner_id
    records: dict[tuple[str, int], list[int]] = defaultdict(lambda: [0, 0])
    for row in matchups:
        payload = row["payload"]
        if payload.get("postseason_context") or row.get("season") is None:
            continue
        season = int(row["season"])
        winner = payload.get("winner")
        loser = payload.get("loser")
        if winner is not None:
            records[(str(winner), season)][0] += 1
        if loser is not None:
            records[(str(loser), season)][1] += 1
    histories: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"seasons": [], "trades": [], "drafts": []}
    )
    expected = len(league_size)
    for row in standings:
        payload = row["payload"]
        season = int(row["season"])
        roster_id = str(payload.get("roster_id") or "")
        if not roster_id.isdigit() or int(roster_id) < 1:
            # Historical Memory can contain provider evidence that is valid for
            # other consumers but is not a usable franchise standing. FOIS must
            # not let that optional evidence block canonical application startup.
            continue
        playoff = playoff_by_season.get(season, {})
        placements = {}
        for raw_place, raw_roster in (playoff.get("placements") or {}).items():
            place = _positive_int(raw_place)
            roster = _positive_int(raw_roster)
            if place is not None and roster is not None:
                placements[place] = roster
                numeric_placement_seasons.add(season)
        finish_by_roster = {roster: place for place, roster in placements.items()}
        roster_number = int(roster_id)
        playoff_finish = finish_by_roster.get(roster_number)
        # Canonical history records qualification independently of placement:
        # a bye recipient or an unresolved placement is still a participant.
        # Preserve the older payload only where the canonical field is absent.
        def participants(key: str, legacy_key: str | None = None) -> set[int]:
            values = playoff.get(key)
            if values is None and legacy_key is not None:
                values = playoff.get(legacy_key)
            return {parsed for value in values or ()
                    if (parsed := _positive_int(value)) is not None}

        qualified = participants("qualified_roster_ids")
        semifinalists = participants("semifinal_roster_ids", "final_four_roster_ids")
        finalists = participants("championship_roster_ids")
        matchup_wins, matchup_losses = records[(roster_id, season)]
        histories[roster_id]["seasons"].append({
            "season": season,
            "wins": payload.get("wins"),
            "losses": payload.get("losses"),
            "finish": payload.get("rank"),
            "playoff_finish": (
                str(playoff_finish) if playoff_finish is not None else None
            ),
            "championship": _positive_int(playoff.get("champion_roster_id")) == roster_number,
            "rebuilding": False,
            "league_size": league_size.get(season),
            "playoff": roster_number in qualified or playoff_finish is not None,
            "final_four": roster_number in semifinalists,
            "championship_game": roster_number in finalists or playoff_finish in {1, 2},
            "matchup_wins": matchup_wins if matchup_wins + matchup_losses else None,
            "matchup_losses": matchup_losses if matchup_wins + matchup_losses else None,
            "complete": (
                season in completed_seasons
                if league_status.get(season)
                else row.get("availability") not in {"incomplete", "unavailable"}
            ),
        })
        histories[roster_id].setdefault("owner_by_season", {})[str(season)] = (
            owner_by_roster_season.get((roster_id, season))
        )
    _, trades = store.records(league_id, "trade", limit=100_000)
    from src.core.gm_behavioral_intelligence.diagnostics import _movement_evidence
    from src.core.gm_behavioral_intelligence.negotiation import quarterback_format
    from src.core.data_platform.normalization.birth_dates import historical_age

    # A small identity cache is local to this existing preparation only.
    from functools import lru_cache
    @lru_cache(maxsize=512)
    def player_identity(asset_id):
        row = store.identity_for_provider_id(asset_id) or {}
        return row.get("metadata") or {}

    qb_formats = {int(row["season"]): quarterback_format(row["payload"].get("roster_positions"))
                  for row in league_seasons if row.get("season") is not None}

    from src.core.intelligence_memory import intelligence_checkpoint_store
    from src.core.intelligence_memory.fois import fois_process_evidence
    trade_checkpoints: dict[str, list[Any]] = defaultdict(list)
    for checkpoint in intelligence_checkpoint_store.checkpoints(
        league_id=league_id, limit=10_000,
    ):
        if checkpoint.related_event_id:
            trade_checkpoints[str(checkpoint.related_event_id)].append(checkpoint)
    # Step 4 is the canonical no-hindsight decision-evidence boundary.  Build it
    # once in this background history adapter and pass only its bounded results
    # forward; request-time consumers never replay or scan raw history.
    from src.core.historical_franchise_state import HistoricalFranchiseStateService
    from src.core.historical_intelligence import (
        HistoricalEventType, HistoricalIntelligenceService,
    )
    from src.core.historical_transaction_intelligence import (
        HistoricalTransactionIntelligenceService,
    )
    history_intelligence = HistoricalIntelligenceService(
        store, checkpoint_reader=checkpoint_reader,
    )
    transaction_intelligence = HistoricalTransactionIntelligenceService(
        history_intelligence, HistoricalFranchiseStateService(history_intelligence),
    )
    step4 = {}
    step4_started = perf_counter()
    try:
        step4_events = history_intelligence.events_for_league(
            league_id, event_type=HistoricalEventType.TRADE,
        )[:1000]
    except ValueError:
        step4_events = ()
    for event in step4_events:
        try:
            step4[event.source_record_id] = transaction_intelligence.evaluate_trade(
                league_id, event.event_id,
            )
        except (KeyError, ValueError):
            # Invalid canonical history stays explicit through the legacy
            # unavailable evidence below; it is never fabricated or zero-filled.
            continue
    step4_ms = round((perf_counter() - step4_started) * 1000, 3)
    process_scores = {
        "strong_process": 90.0, "sound_process": 80.0,
        "defensible_optional": 65.0, "questionable_process": 40.0,
        "poor_process": 20.0,
    }
    outcome_scores = {
        "strong_positive_outcome": 90.0, "positive_outcome": 75.0,
        "mixed_neutral": 50.0, "negative_outcome": 25.0,
        "strong_negative_outcome": 10.0,
    }
    for row in trades:
        payload = row["payload"]
        season = int(row.get("season") or 0)
        transaction_id = str(row["source_record_id"])
        process = fois_process_evidence(trade_checkpoints.get(transaction_id, ()))
        checkpoints = tuple(trade_checkpoints.get(transaction_id, ()))
        roster_values: dict[str, float] = defaultdict(float)
        definitive = tuple(
            checkpoint for checkpoint in checkpoints
            if checkpoint.provenance_type.definitive_process_evidence
            and checkpoint.market_value is not None
        )
        for checkpoint in definitive:
            if checkpoint.roster_id is not None:
                roster_values[str(checkpoint.roster_id)] += float(checkpoint.market_value)
        _, movements, complete_terms, _ = _movement_evidence(payload)
        for roster_id in payload.get("roster_ids") or ():
            partners = [
                str(value) for value in payload.get("roster_ids") or ()
                if str(value) != str(roster_id)
            ]
            evaluation = step4.get(transaction_id)
            franchise_id = f"{league_id}:franchise:{roster_id}"
            side = next((
                item for item in evaluation.sides
                if item.franchise_id == franchise_id
                or item.franchise_id.rsplit(":", 1)[-1] == str(roster_id)
            ), None) if evaluation is not None else None
            process_classification = (
                side.process.classification.value if side is not None else None
            )
            outcome_classification = (
                side.outcome.classification.value if side is not None else None
            )
            additions = payload.get("adds") or {}
            removals = payload.get("drops") or {}
            incoming_players = tuple(sorted(
                str(asset_id) for asset_id, owner in additions.items()
                if str(owner) == str(roster_id)
            )) if isinstance(additions, dict) else ()
            outgoing_players = tuple(sorted(
                str(asset_id) for asset_id, owner in removals.items()
                if str(owner) == str(roster_id)
            )) if isinstance(removals, dict) else ()
            incoming_picks, outgoing_picks = [], []
            for pick in payload.get("draft_picks") or ():
                if not isinstance(pick, dict):
                    continue
                pick_id = "PICK-{season}-R{round_number}-ORIG{original}".format(
                    season=pick.get("season") or season,
                    round_number=pick.get("round") or "?",
                    original=pick.get("roster_id") or pick.get("original_roster_id") or "?",
                )
                if str(pick.get("owner_id")) == str(roster_id):
                    incoming_picks.append(pick_id)
                if str(pick.get("previous_owner_id")) == str(roster_id):
                    outgoing_picks.append(pick_id)
            def positions(asset_ids):
                result = []
                for asset_id in asset_ids:
                    position = player_identity(asset_id).get("position")
                    if position:
                        result.append(str(position))
                return tuple(sorted(result))
            def ages(asset_ids):
                known = (historical_age(player_identity(asset_id), row.get("occurred_at"))[0]
                         for asset_id in asset_ids)
                return tuple(age for age in known if age is not None and 16 <= age <= 55)

            window = None
            if side is not None:
                window_dimension = next((
                    item for item in side.process.dimensions
                    if item.name == "competitive_window_fit"
                ), None)
                if window_dimension is not None and window_dimension.evidence_available:
                    marker = "was "
                    text = window_dimension.explanation
                    if marker in text:
                        window = text.split(marker, 1)[1].rstrip(".")
            week = int(row.get("week") or 0)
            phase = None if row.get("week") in (None, "") else "offseason" if week == 0 else "early_season" if week <= 6 else "midseason" if week <= 12 else "late_season"
            histories[str(roster_id)]["trades"].append({
                "transaction_id": transaction_id,
                "season": season,
                "occurred_at": row.get("occurred_at"),
                "strategically_productive": None,
                "market_overpay_percent": None,
                "championship_outlook_delta": None,
                "partner_id": partners[0] if len(partners) == 1 else None,
                "owner_id": owner_by_roster_season.get((str(roster_id), season)),
                "process_evidence": {**process, "historical_process_dimensions": [
                    {"name": item.name, "assessment": item.assessment,
                     "evidence_available": item.evidence_available,
                     **({"evidence_week": item.evidence_week, "evidence_reason": item.evidence_reason,
                         "source_references": item.source_references,
                         "before_points": item.before_points, "after_points": item.after_points}
                        if item.name == "lineup_impact" else {})}
                    for item in side.process.dimensions
                ] if side is not None else None},
                # Process grading has one evidence-admission boundary. A legacy
                # priced subset cannot bypass Step 4's compatibility decision.
                "process_score": process_scores.get(process_classification) if side is not None else None,
                "outcome_score": outcome_scores.get(outcome_classification),
                "process_classification": process_classification,
                "process_confidence": side.process.confidence.value if side is not None else None,
                "outcome_classification": outcome_classification,
                "outcome_confidence": side.outcome.confidence.value if side is not None else None,
                "outcome_maturity": side.outcome.maturity if side is not None else None,
                "history_generation": evaluation.history_generation if evaluation is not None else None,
                "market_generation": evaluation.market_generation if evaluation is not None else None,
                "evidence_references": evaluation.evidence_references if evaluation is not None else (),
                "incoming_asset_ids": incoming_players + tuple(sorted(incoming_picks)),
                "outgoing_asset_ids": outgoing_players + tuple(sorted(outgoing_picks)),
                "incoming_asset_types": tuple("player" for _ in incoming_players) + tuple("pick" for _ in incoming_picks),
                "outgoing_asset_types": tuple("player" for _ in outgoing_players) + tuple("pick" for _ in outgoing_picks),
                "incoming_positions": positions(incoming_players),
                "outgoing_positions": positions(outgoing_players),
                "known_incoming_value": side.process.known_incoming_value if side is not None else None,
                "known_outgoing_value": side.process.known_outgoing_value if side is not None else None,
                "market_coverage_ratio": side.process.market_coverage_ratio if side is not None else None,
                "market_comparable": side.process.market_comparable if side is not None else False,
                "market_unavailable_reason": side.process.market_unavailable_reason if side is not None else "historical_market_comparison_unavailable",
                "competitive_window_at_trade": window,
                "season_phase": phase,
                "package_terms_complete": complete_terms and not any(
                    kind == "faab" and str(roster_id) in (sender, receiver)
                    for kind, _, sender, receiver, _ in movements
                ),
                "incoming_ages": ages(incoming_players) if complete_terms else (),
                "outgoing_ages": ages(outgoing_players) if complete_terms else (),
                "quarterback_format": qb_formats.get(season),
            })
    _, draft_picks = store.records(league_id, "draft_pick", limit=100_000)
    from src.core.historical_intelligence.price_admission import checkpoint_reason
    def price_context(checkpoint):
        return (checkpoint.provider, checkpoint.market_context_id, checkpoint.normalization_version,
                checkpoint.value_concept, checkpoint.comparison_identity)

    def decision_market_references(asset_ids, occurred_at, *, details=False):
        # Only reference existing canonical evidence. No provider requests,
        # payload copies, current-value fallback, or synthesized timestamps.
        from datetime import datetime
        try:
            boundary = datetime.fromisoformat(str(occurred_at).replace("Z", "+00:00"))
            if boundary.tzinfo is None:
                return ()
        except ValueError:
            return ()
        references = []
        for asset_id in sorted(set(str(value) for value in asset_ids if value)):
            checkpoint = history_intelligence.nearest_market_checkpoint(asset_id, str(occurred_at))
            if checkpoint is None or checkpoint_reason(checkpoint, occurred_at):
                continue
            try:
                observed = datetime.fromisoformat(checkpoint.occurred_at.replace("Z", "+00:00"))
                if observed.tzinfo is None or observed > boundary:
                    continue
            except ValueError:
                continue
            references.append({'asset_id': asset_id, 'reference': checkpoint.checkpoint_id,
                               'observed_at': checkpoint.occurred_at,
                               'value': checkpoint.normalized_value,
                               'context': price_context(checkpoint)}
                              if details else checkpoint.checkpoint_id)
        return tuple(references)

    for row in draft_picks:
        payload = row["payload"]
        roster_id = str(payload.get("roster_id") or "")
        if not roster_id:
            continue
        histories[roster_id]["drafts"].append({
            "draft_id": str(payload.get("draft_id") or row["source_record_id"]),
            "season": int(row.get("season") or 0),
            "pick_number": payload.get("pick_no"),
            "player_id": payload.get("player_id") or row.get("player_id"),
            "draft_start_at": payload.get("draft_start_at"),
            "value_over_expected": None,
            "owner_id": owner_by_roster_season.get((roster_id, int(row.get("season") or 0))),
            "occurred_at": row.get("occurred_at"),
            "decision_time_market_references": decision_market_references(
                (payload.get("player_id") or row.get("player_id"),), row.get("occurred_at")),
        })
    _, transactions = store.records(league_id, "transaction", limit=100_000)
    for row in transactions:
        payload = row["payload"]
        # The canonical transaction stream also contains trades and unsuccessful
        # claims. Neither is an executed waiver/free-agent decision.
        if payload.get("type") not in {"waiver", "free_agent"} or payload.get("status") != "complete":
            continue
        season = int(row.get("season") or 0)
        transaction_id = str(row["source_record_id"])
        roster_ids = {
            str(value) for value in payload.get("roster_ids") or () if value is not None
        }
        roster_ids.update(str(value) for value in (payload.get("adds") or {}).values())
        roster_ids.update(str(value) for value in (payload.get("drops") or {}).values())
        waiver_budget = payload.get("waiver_budget") or ()
        for roster_id in roster_ids:
            histories[roster_id].setdefault("waivers", []).append({
                "transaction_id": transaction_id,
                "season": season,
                "value_created": None,
                "faab_efficiency": None,
                "meaningful": bool(payload.get("adds") or payload.get("drops") or waiver_budget),
                "owner_id": owner_by_roster_season.get((roster_id, season)),
                "occurred_at": row.get("occurred_at"),
                "adds": tuple(sorted(str(asset) for asset, owner in (payload.get("adds") or {}).items()
                                     if str(owner) == roster_id)),
                "drops": tuple(sorted(str(asset) for asset, owner in (payload.get("drops") or {}).items()
                                      if str(owner) == roster_id)),
                "transaction_type": payload.get("type"),
                "faab_bid": (payload.get("settings") or {}).get("waiver_bid"),
                "decision_time_market_references": decision_market_references(
                    [asset for mapping in (payload.get("adds") or {}, payload.get("drops") or {})
                     for asset, owner in mapping.items() if str(owner) == roster_id],
                    row.get("occurred_at")),
            })
    for roster_id, history in histories.items():
        from src.core.fois.decision_evaluators import evaluate_decision
        from src.core.fois.decision_context import roster_context, draft_alternatives
        from src.core.historical_intelligence import CheckpointDirection
        from datetime import datetime
        for category, key in (('drafting', 'drafts'), ('waivers', 'waivers')):
            for decision in history.get(key) or ():
                assets = (decision.get('player_id'),) if category == 'drafting' else (*decision['adds'], *decision['drops'])
                alternatives = draft_alternatives(decision, draft_picks) if category == 'drafting' else ()
                market = decision_market_references((*assets, *(row['asset_id'] for row in alternatives)), decision.get('occurred_at'), details=True)
                context = roster_context(transaction_intelligence.states, league_id, roster_id, decision)
                # A later same-concept Market observation supports only Market
                # development, not realized NFL production or overall quality.
                # Report the actual elapsed horizon; do not score newer decisions
                # negatively for lacking a later observation.
                outcome_rows = []
                acquired = {str(value) for value in ((decision.get('player_id'),) if category == 'drafting' else decision['adds']) if value}
                for baseline in market:
                    if baseline['asset_id'] not in acquired:
                        continue
                    later = history_intelligence.nearest_market_checkpoint(
                        baseline['asset_id'], decision['occurred_at'], direction=CheckpointDirection.AFTER)
                    if (later is None or checkpoint_reason(later, later.occurred_at)
                            or price_context(later) != baseline['context']):
                        continue
                    later_at = datetime.fromisoformat(later.occurred_at.replace('Z', '+00:00'))
                    decision_at = datetime.fromisoformat(decision['occurred_at'].replace('Z', '+00:00'))
                    outcome_rows.append({'asset_id': baseline['asset_id'],
                        'dimension': 'later_observed_market_change',
                        'change': later.normalized_value - baseline['value'],
                        'horizon_days': (later_at - decision_at).total_seconds() / 86400,
                        'as_of': later.occurred_at,
                        'reference': later.checkpoint_id, 'baseline_reference': baseline['reference']})
                outcome = None
                if outcome_rows:
                    outcome = {'decision_id': decision.get('transaction_id') or decision.get('draft_id'),
                               'league_id': league_id, 'reference': tuple(row['reference'] for row in outcome_rows),
                               'as_of': max(outcome_rows, key=lambda row: row['horizon_days'])['as_of'],
                               'assessment': outcome_rows}
                decision['decision_evaluation'] = evaluate_decision(
                    {**decision, 'league_id': league_id}, category,
                    market=market, outcome=outcome, alternatives=alternatives, roster_assessment=context)
        from src.core.fois.coverage import decision_coverage
        history['decision_coverage'] = decision_coverage(history)
        history["seasons"].sort(key=lambda row: row["season"])
        history["ownership_changes"] = max(0, len(owners[roster_id]) - 1)
        history["expected_seasons"] = expected
        placement_seasons = completed_seasons if league_status else set(league_size)
        placement_expected = len(placement_seasons)
        placement_available = len(
            numeric_placement_seasons & placement_seasons
        )
        history["placement_seasons_available"] = placement_available
        history["placement_seasons_expected"] = placement_expected
        history["placement_completeness"] = round(
            placement_available / placement_expected * 100, 2,
        ) if placement_expected else 0.0
    if metrics is not None:
        transaction_metrics = transaction_intelligence.health()
        state_metrics = transaction_intelligence.states.metrics()
        total_ms = round((perf_counter() - started) * 1000, 3)
        metrics.update({
            "base_history_ms": base_history_ms,
            "step4_evaluation_ms": step4_ms,
            "front_office_history_aggregation_ms": round(
                total_ms - base_history_ms - step4_ms, 3,
            ),
            "total_history_ms": total_ms,
            "step4_evaluations_loaded": len(step4),
            "step4_evaluations_recomputed": int(
                transaction_metrics.get("evaluations") or 0
            ),
            "step4_evaluations_reused": int(
                transaction_metrics.get("cache_hits") or 0
            ),
            "step3_reconstructions": int(
                state_metrics.get("reconstructions") or 0
            ),
            "derived_cache_hits": int(state_metrics.get("cache_hits") or 0),
            "source_record_queries": int(
                state_metrics.get("source_record_queries") or 0
            ),
            "provider_calls": 0,
            "raw_history_scans": 0,
        })
    return dict(histories)
