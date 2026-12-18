"""Canonical, read-only valuation universe assembled from current cached state."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Iterator

from app_metadata import BUILD_NUMBER, VERSION, deployment_metadata
from src.core.valuation.calibration import cached_market_facts
from src.core.valuation.observation_identity import observation_evidence
from src.core.valuation.quote_eligibility import exclusion_reason
from src.core.valuation.config import NORMALIZATION_VERSION, VALUATION_SCHEMA_VERSION
from src.core.valuation.models import CalibrationStatus
from src.core.valuation.normalization import normalize_cached_value, prepare_distribution
from src.core.valuation.trading_ease import TRADING_EASE_LIMIT

UNIVERSE_SCHEMA_VERSION = "1.0"
PROVIDER_NAMES = ("DTOS", "KTC", "FantasyCalc", "DynastyProcess")
LAYER_NAMES = (
    "market_value", "intrinsic_dtos_value", "league_adjusted_value",
    "contender_value", "rebuilder_value", "liquidity_score", "confidence_score",
    "risk_score", "age_curve_score", "provider_consensus", "future_value",
    "current_production_value",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _number(value: Any) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _layer(
    value: int | float | None,
    source: str,
    generated_at: str,
    confidence: int = 0,
    *,
    reason: str | None = None,
) -> dict[str, Any]:
    return {
        "value": value,
        "source": source,
        "version": VALUATION_SCHEMA_VERSION,
        "generated_at": generated_at,
        "confidence": max(0, min(100, confidence)),
        "availability": "available" if value is not None else "unavailable",
        "reason": None if value is not None else reason or "Insufficient DTOS evidence.",
        "limitations": [] if value is not None else [reason or "Insufficient DTOS evidence."],
    }


def _freshness(data: dict[str, Any], state: dict[str, Any], generated_at: str) -> dict[str, Any]:
    statuses = ((data.get("market_data") or {}).get("provider_status") or {})
    refreshes = [str(row.get("last_refresh")) for row in statuses.values() if isinstance(row, dict) and row.get("last_refresh")]
    failures = [name for name, row in statuses.items() if isinstance(row, dict) and row.get("enabled") and row.get("status") not in {"healthy", "waiting"}]
    sleeper_sync = state.get("last_sync") or data.get("players_fetched_at")
    age_hours = None
    if sleeper_sync:
        try:
            observed = datetime.fromisoformat(str(sleeper_sync).replace("Z", "+00:00"))
            observed = observed if observed.tzinfo else observed.replace(tzinfo=timezone.utc)
            age_hours = round(max(0.0, (datetime.now(timezone.utc) - observed.astimezone(timezone.utc)).total_seconds() / 3600), 2)
        except ValueError:
            age_hours = None
    delayed = age_hours is None or age_hours > 2
    status = "Partial" if failures else "Provider Delayed" if sleeper_sync and delayed else "Current" if sleeper_sync else "Unavailable"
    return {
        "dtos_version": VERSION,
        "build": BUILD_NUMBER,
        "commit": deployment_metadata()["commit"],
        "sleeper_sync_timestamp": sleeper_sync,
        "valuation_timestamp": generated_at,
        "provider_refresh_timestamp": max(refreshes) if refreshes else None,
        "generation_timestamp": generated_at,
        "current_status": status,
        "sleeper_data_age_hours": age_hours,
        "reasons": [f"Provider delayed or failed: {name}" for name in failures] or ([f"Sleeper data is {age_hours} hours old."] if sleeper_sync and delayed else [] if sleeper_sync else ["No successful Sleeper synchronization is available."]),
    }


def _owners(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for team in data.get("teams") or []:
        for player in team.get("players") or []:
            player_id = str(player.get("id") or "")
            if player_id:
                result[player_id] = {
                    "roster_id": int(team.get("roster_id") or 0),
                    "team_name": team.get("team_name"),
                    "owner": team.get("owner"),
                    "roster_slot": player.get("roster_slot"),
                }
    return result


def _provider_context(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, tuple[float, ...]]]:
    providers = ((data.get("market_data") or {}).get("providers") or {})
    distributions = {
        name: prepare_distribution(name, (
            row.get("value") for row in (providers.get(name) or {}).values()
            if isinstance(row, dict) and row.get("value") is not None
        ))
        for name in ("FantasyCalc", "DynastyProcess")
    }
    return providers, distributions


def _provider_rows(
    asset_id: str,
    providers: dict[str, Any],
    distributions: dict[str, tuple[float, ...]],
    provider_status: dict[str, Any],
) -> list[dict[str, Any]]:
    rows = []
    for name in PROVIDER_NAMES:
        source_name = "KeepTradeCut" if name == "KTC" else name
        raw = (providers.get(source_name) or {}).get(asset_id)
        raw = raw if isinstance(raw, dict) else {}
        raw_value = _number(raw.get("value"))
        normalized = None
        confidence = int(raw.get("confidence") or 0)
        if raw_value is not None and name in distributions:
            item = normalize_cached_value(name, raw, prepared_distribution=distributions[name], updated_at=raw.get("updated_at"), provider_confidence=confidence if raw.get("confidence") is not None else 70)
            normalized = item.normalized_value if item.confidence_score > 0 else None
            confidence = item.confidence_score
        status = provider_status.get(name) or provider_status.get(source_name) or {}
        rows.append({
            "provider": name,
            "raw_value": raw_value,
            "normalized_value": normalized,
            "provider_rank": raw.get("rank"),
            "provider_tier": raw.get("tier"),
            "format": raw.get("format"), "format_details": raw.get("format_details"),
            "last_updated": raw.get("updated_at") or status.get("last_refresh"),
            "confidence": confidence,
            "availability": "available" if raw_value is not None else str(status.get("status") or "unavailable"),
            "reason": exclusion_reason(name, raw) if raw_value is not None else status.get("reason") or "No current value is available for this asset.",
            "source_version": NORMALIZATION_VERSION,
        })
    return rows


def _comparison(intrinsic: int | None, market: int | None) -> dict[str, Any]:
    if intrinsic is None or market is None:
        return {"difference_percent": None, "difference_rank": None, "difference_tier": None, "comparison_status": "Unavailable"}
    difference = round((intrinsic - market) * 100 / max(abs(market), 1), 2)
    magnitude = abs(difference)
    status = "No Difference" if magnitude < 2 else "Minor" if magnitude < 10 else "Moderate" if magnitude < 25 else "Major" if magnitude < 50 else "Extreme"
    return {"difference_percent": difference, "difference_rank": None, "difference_tier": status, "comparison_status": status}


class ValuationUniverse:
    """One deterministic identity and valuation record per cached player or pick."""

    def __init__(self, data: dict[str, Any], state: dict[str, Any]) -> None:
        self.data = data
        self.state = state
        self.generated_at = _now()
        self.freshness = _freshness(data, state, self.generated_at)
        self.assets = self._build()
        self.by_id = {row["asset_id"]: row for row in self.assets}
        for row in self.assets:
            if row["asset_type"] == "player":
                self.by_id[str(row["identity"]["sleeper_id"])] = row

    def _build(self) -> list[dict[str, Any]]:
        return list(self.iter_assets())

    def _player_context(self) -> dict[str, dict[str, Any]]:
        """Retain the richest synchronized player row without changing identity."""
        result: dict[str, dict[str, Any]] = {}
        for team in self.data.get("teams") or []:
            for player in team.get("players") or []:
                player_id = str(player.get("id") or player.get("player_id") or "")
                if player_id:
                    result[player_id] = dict(player)
        return result

    def iter_assets(self) -> Iterator[dict[str, Any]]:
        """Yield canonical assets without retaining another complete universe."""
        players = self.data.get("normalized_players") or self.data.get("players") or {}
        relevance = self.data.get("relevant_player_universe") or {}
        member_ids = relevance.get("member_ids")
        if isinstance(member_ids, list):
            allowed = {str(player_id) for player_id in member_ids}
            players = {
                player_id: row for player_id, row in players.items()
                if str(player_id) in allowed
            }
        owners = _owners(self.data)
        player_context = self._player_context()
        providers, distributions = _provider_context(self.data)
        provider_status = ((self.data.get("market_data") or {}).get("provider_status") or {})
        consensus = cached_market_facts(self.data.get("market_data") or {}, (str(key) for key in players))
        for player_id, row in sorted(players.items(), key=lambda item: str(item[0])):
            if isinstance(row, dict):
                # Catalog identity/player facts win over roster-specific enrichment.
                merged = {**player_context.get(str(player_id), {}), **row}
                merged.setdefault("id", str(player_id))
                merged.setdefault("team", row.get("nfl_team") or row.get("team"))
                result = consensus.get(str(player_id))
                asset = self._player(
                    str(player_id), merged, owners.get(str(player_id)),
                    (result.value, result.confidence, CalibrationStatus(result.calibration_status)) if result else None, providers, distributions,
                    provider_status,
                )
                asset['market_observation_evidence'] = observation_evidence(
                    [(r.provider, (providers.get(r.provider) or {}).get(str(player_id)) or {}, r.normalized_value)
                     for r in result.providers_used] if result else [],
                    canonical_value=result.value if result else None)
                asset['market_fact'] = result.to_dict()
                for layer_name in ('market_value', 'provider_consensus'):
                    asset['layers'][layer_name].update(
                        generation=result.generation, freshness=result.freshness,
                        reason=result.unavailability_reason,
                        limitations=[result.unavailability_reason] if result.unavailability_reason else [])
                yield asset
        for row in sorted(
            self.data.get("pick_ledger") or [],
            key=lambda item: (
                int(item.get("season") or 0), int(item.get("round") or 0),
                int(item.get("original_roster_id") or 0),
            ),
        ):
            yield self._pick(row)

    @classmethod
    def streaming(cls, data: dict[str, Any], state: dict[str, Any]) -> ValuationUniverse:
        """Create only the lightweight context required for bounded iteration."""
        universe = object.__new__(cls)
        universe.data = data
        universe.state = state
        universe.generated_at = _now()
        universe.freshness = _freshness(data, state, universe.generated_at)
        return universe

    def _player(self, player_id: str, player: dict[str, Any], owner: dict[str, Any] | None, consensus: tuple[int | None, int, CalibrationStatus] | None, providers: dict[str, Any], distributions: dict[str, tuple[float, ...]], provider_status: dict[str, Any]) -> dict[str, Any]:
        from src.core.asset_intelligence import AssetContext, evaluate_player

        market, market_confidence, calibration = consensus or (None, 0, CalibrationStatus.INSUFFICIENT_DATA)
        position = str(player.get("position") or "").upper()
        status = str(player.get("status") or "Unknown")
        active = position in {"QB", "RB", "WR", "TE"} and status.casefold() not in {
            "inactive", "retired", "deceased",
        }
        report = None
        if active:
            from src.core.player_value_projection.canonical_production import bound_production_snapshot
            context = AssetContext(
                str((self.data.get("league") or {}).get("league_id") or "unknown"),
                int((owner or {}).get("roster_id") or 0),
                {},  # Global intrinsic quality does not depend on the selected league.
                canonical_production=bound_production_snapshot(self.data),
                canonical_projection=self.data.get("projection_intelligence"),
            )
            report = evaluate_player(player, context)
        # Neither legacy cached scalars nor the age/team proxy establish a
        # validated long-term intrinsic price. Preserve absence at this boundary.
        intrinsic = None
        contender = None
        rebuilder = None
        risk_score = None
        age_curve = None
        if report is not None:
            risk_score = int(report.risk.score)
            peak = {"QB": 29, "RB": 24, "WR": 26, "TE": 27}.get(position, 26)
            age = _number(player.get("age"))
            age_curve = None if age is None else max(10, min(95, round(80 - max(age - peak, 0) * 9 + max(peak - age, 0) * 2)))
        league_adjusted = None
        provider_rows = _provider_rows(player_id, providers, distributions, provider_status)
        provider_rows[0].update({"raw_value": None, "normalized_value": None,
            "confidence": 0, "availability": "unavailable",
            "reason": "DTOS is not an external Market provider; long-term intrinsic scalar is unvalidated."})
        available = [row for row in provider_rows if row["raw_value"] is not None]
        layers = {name: _layer(None, "Unavailable", self.generated_at) for name in LAYER_NAMES}
        layers.update({
            "market_value": _layer(market, "Provider consensus", self.generated_at, market_confidence),
            "intrinsic_dtos_value": _layer(intrinsic, "Intrinsic evidence profile", self.generated_at, reason="Long-term intrinsic scalar is not validated; Market price is separate."),
            "league_adjusted_value": _layer(league_adjusted, "League-adjusted intrinsic utility", self.generated_at, reason="Requires a supported utility model; unavailable intrinsic value cannot be substituted."),
            "contender_value": _layer(contender, "DTOS Brain near-term championship utility model", self.generated_at, report.core_values.redraft.confidence if report is not None else 0, reason="Near-term production and active-career evidence are insufficient."),
            "rebuilder_value": _layer(rebuilder, "DTOS Brain long-horizon retention model", self.generated_at, report.core_values.dynasty.confidence if report is not None else 0, reason="Long-horizon active-career evidence is insufficient."),
            "liquidity_score": _layer(None, "DTOS trading ease", self.generated_at, reason=TRADING_EASE_LIMIT),
            "risk_score": _layer(risk_score, "DTOS canonical risk evidence", self.generated_at, report.core_values.dynasty.confidence if report is not None else 0),
            "age_curve_score": _layer(age_curve, "DTOS position-specific longevity curve", self.generated_at, 70 if age_curve is not None else 0),
            "future_value": _layer(rebuilder, "DTOS Brain long-horizon retention model", self.generated_at, report.core_values.dynasty.confidence if report is not None else 0),
            "confidence_score": _layer(market_confidence, "Provider coverage and freshness", self.generated_at, market_confidence),
            "provider_consensus": _layer(market, "Canonical provider consensus", self.generated_at, market_confidence),
            "current_production_value": _layer(None, "Canonical current-season production", self.generated_at, reason="No prepared scoring/season boundary; raw metadata points are not substituted."),
        })
        prepared = self.data.get("canonical_player_production")
        production_context = None
        intrinsic_profile = {"intrinsic_value": None, "intrinsic_tier": None,
            "presentation": "evidence_profile_not_long_term_price",
            "demonstrated_quality": None, "sample_confidence": 0,
            "generation": None, "as_of": None,
            "reason": "Canonical reference production has not been prepared."}
        if prepared is not None:
            from src.core.player_value_projection.canonical_production import prepared_production_context
            from dataclasses import asdict
            production = prepared_production_context(
                prepared, league_id=str((self.data.get("league") or {}).get("league_id") or ""),
                player_id=player_id, data=self.data,
            )
            production_context = asdict(production)
            from src.core.valuation.player_methodology import assess_prepared_intrinsic
            quality = assess_prepared_intrinsic(prepared=prepared,
                league_id=str((self.data.get("league") or {}).get("league_id") or ""),
                player_id=player_id, position=position, age=_number(player.get("age")))
            components = {item.name: item.score for item in quality.components}
            intrinsic_profile.update({
                "demonstrated_quality": components.get("reference_production"),
                "latest_observed_usage": components.get("supporting_usage"),
                "usage_season": quality.usage_season,
                "longevity_context": components.get("position_lifecycle"),
                "sample_confidence": quality.confidence,
                "seasons": quality.seasons, "effective_games": quality.effective_games,
                "generation": prepared.get("generation"), "as_of": prepared.get("as_of"),
                "method_version": quality.method_version,
                "reason": "The available player information cannot establish a long-term price.",
                "limitations": quality.limitations,
            })
            season_window = next((window for window in production.windows if window.label == "Season Average"), None)
            points = season_window.fantasy_points if season_window is not None else None
            layers["current_production_value"] = _layer(
                points, "Sleeper actual points per completed-week score observation", self.generated_at,
                reason=('Unresolved Sleeper score evidence: ' + ', '.join(season_window.missing_components)
                        if season_window is not None and season_window.missing_components else
                        'Compatible completed-week Sleeper score observations are unavailable; previous seasons are not substituted.'),
            )
        name = player.get("name") or player.get("full_name") or " ".join(filter(None, (player.get("first_name"), player.get("last_name")))) or player_id
        return {
            "asset_id": f"player:{player_id}", "asset_type": "player",
            "identity": {"player_name": name, "position": player.get("position"), "nfl_team": player.get("nfl_team") or player.get("team"), "sleeper_id": player_id, "current_owner": owner, "free_agent": owner is None, "draft_pick_description": None, "year": None, "round": None, "projected_slot": None, "rookie_class": player.get("years_exp") == 0, "age": player.get("age"), "status": status},
            "layers": layers, "providers": provider_rows,
            "canonical_production": production_context,
            "intrinsic_evidence_profile": intrinsic_profile,
            "audit": {"provider_count": len(available), "provider_agreement": None, "missing_providers": [row["provider"] for row in provider_rows if row["raw_value"] is None], "data_age": self.freshness["provider_refresh_timestamp"], "confidence": market_confidence, "last_changed": max((row["last_updated"] for row in available if row["last_updated"]), default=None), "source_version": UNIVERSE_SCHEMA_VERSION, "inspection_ready": True, "calibration_status": calibration.value},
            "comparison": _comparison(intrinsic, market), "freshness": self.freshness,
        }

    def _pick(self, pick: dict[str, Any]) -> dict[str, Any]:
        from src.core.data_platform.pick_quotes import canonical_pick_market, pick_price_text
        from src.core.intelligence.pick_context import assess_pick_range
        pick = assess_pick_range(pick, league_id=str((self.data.get('league') or {}).get('league_id') or ''))

        season, round_number, original = int(pick.get("season") or 0), int(pick.get("round") or 0), int(pick.get("original_roster_id") or 0)
        asset_id = f"pick:{season}:{round_number}:{original}"
        evidence = canonical_pick_market({**pick, 'year': season, 'round': round_number}, self.data.get('market_data') or {})
        market = evidence['normalized_market_price']
        quote = evidence.get('quote') or {}
        confidence = quote.get('confidence', 0) if market is not None else 0
        layers = {name: _layer(None, "Unavailable", self.generated_at) for name in LAYER_NAMES}
        layers.update({
            "market_value": _layer(market, f"{quote.get('provider', 'Unavailable')} · {quote.get('pick_type', 'no quote')}", quote.get('source_updated_at'), confidence),
            "liquidity_score": _layer(None, "DTOS trading ease", self.generated_at, reason=TRADING_EASE_LIMIT),
            "confidence_score": _layer(confidence, "Pick Market evidence support", self.generated_at, confidence),
        })
        provider_rows = _provider_rows(asset_id, {}, {}, {})
        for provider_row in provider_rows:
            if provider_row.get('provider') == quote.get('provider') and market is not None:
                provider_row.update(raw_value=quote['value'], normalized_value=market,
                                    confidence=confidence, availability='available', reason=None,
                                    last_updated=quote.get('source_updated_at'))
        return {
            "asset_id": asset_id, "asset_type": "pick",
            "identity": {"player_name": None, "position": "PICK", "nfl_team": None, "sleeper_id": None, "current_owner": {"roster_id": int(pick.get("current_owner_id") or 0), "team_name": pick.get("current_owner")}, "free_agent": False, "draft_pick_description": f"{season} Round {round_number} ({pick.get('original_team') or f'Roster {original}'})", "year": season, "round": round_number, "projected_slot": pick.get("projected_slot"), "rookie_class": season, "status": "Owned"},
            "layers": layers, "providers": provider_rows, "pick_market_evidence": evidence,
            "market_observation_evidence": observation_evidence(
                [(quote.get('provider'), quote, market)] if market is not None else [], canonical_value=market),
            "pick_context": {"original_franchise": original, "current_owner": pick.get('current_owner_id'),
                             "projected_range": pick.get('projected_range', 'UNKNOWN'),
                             "range_confidence": pick.get('projected_range_confidence'),
                             "tier_label": pick.get('pick_tier_label'),
                             "price_label": pick_price_text(evidence) if pick.get('pick_tier_label') else None,
                             "exact_slot": pick.get('exact_slot') if pick.get('exact_slot_established') is True else None},
            "audit": {"provider_count": int(market is not None), "provider_agreement": None, "missing_providers": [], "data_age": quote.get('source_updated_at'), "confidence": confidence, "last_changed": quote.get('source_updated_at'), "source_version": UNIVERSE_SCHEMA_VERSION, "inspection_ready": True, "calibration_status": "partially_calibrated" if market is not None else "insufficient_data"},
            "comparison": _comparison(None, market), "freshness": self.freshness,
        }

    def status(self) -> dict[str, Any]:
        counts = {"players": sum(row["asset_type"] == "player" for row in self.assets), "picks": sum(row["asset_type"] == "pick" for row in self.assets), "total": len(self.assets)}
        audited_layers = (
            "market_value", "intrinsic_dtos_value", "contender_value",
            "rebuilder_value",
        )
        layer_coverage = {
            name: sum(
                (row["layers"].get(name) or {}).get("value") is not None
                for row in self.assets
            )
            for name in audited_layers
        }
        missing_reasons: dict[str, dict[str, int]] = {}
        for name in audited_layers:
            reasons: dict[str, int] = {}
            for row in self.assets:
                layer = row["layers"].get(name) or {}
                if layer.get("value") is None:
                    reason = str(layer.get("reason") or "Insufficient DTOS evidence.")
                    reasons[reason] = reasons.get(reason, 0) + 1
            missing_reasons[name] = reasons
        all_four = sum(all(
            (row["layers"].get(name) or {}).get("value") is not None
            for name in audited_layers
        ) for row in self.assets)
        return {
            "schema_version": UNIVERSE_SCHEMA_VERSION,
            "freshness": self.freshness,
            "counts": counts,
            "layer_coverage": {**layer_coverage, "all_four": all_four},
            "missing_layer_reasons": missing_reasons,
            "duplicate_identities": len(self.assets) - len({row["asset_id"] for row in self.assets}),
            "inspection_ready": all(row["audit"]["inspection_ready"] for row in self.assets),
            "relevant_player_universe": self.data.get("relevant_player_universe"),
        }

    def providers(self) -> dict[str, Any]:
        statuses = ((self.data.get("market_data") or {}).get("provider_status") or {})
        return {"freshness": self.freshness, "providers": [{"provider": name, **(statuses.get("KeepTradeCut" if name == "KTC" else name) or {}), "abstraction_version": UNIVERSE_SCHEMA_VERSION} for name in PROVIDER_NAMES]}

    def csv_bytes(self) -> bytes:
        stream = io.StringIO(newline="")
        fields = ["asset_id", "asset_type", "name", "position", "nfl_team", "sleeper_id", "owner", "status", *LAYER_NAMES, "current_status", "generated_at"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for asset in self.assets:
            identity = asset["identity"]
            writer.writerow({"asset_id": asset["asset_id"], "asset_type": asset["asset_type"], "name": identity["player_name"] or identity["draft_pick_description"], "position": identity["position"], "nfl_team": identity["nfl_team"], "sleeper_id": identity["sleeper_id"], "owner": (identity["current_owner"] or {}).get("team_name") if isinstance(identity["current_owner"], dict) else identity["current_owner"], "status": identity["status"], **{name: asset["layers"][name]["value"] for name in LAYER_NAMES}, "current_status": self.freshness["current_status"], "generated_at": self.generated_at})
        return stream.getvalue().encode("utf-8")
