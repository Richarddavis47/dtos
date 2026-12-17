"""Canonical, rebuildable Step 7 Market Trend contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from math import isfinite
from typing import Any

TREND_SCHEMA_VERSION = "market-trend-1"
TREND_METHOD_VERSION = "sparse-event-market-trend-3"
COMPACT_TREND_FIELDS = (
    "asset_id",
    "direction",
    "magnitude",
    "magnitude_band",
    "horizon",
    "confidence",
    "checkpoint_count",
    "as_of",
    "schema_version",
    "method_version",
    "comparison_reasons",
    "comparison_scope",
    "comparison_start_at",
    "comparison_end_at",
    "current_qualification",
    "comparison_units",
)


def has_comparable_movement(trend: dict[str, Any], asset_id: str) -> bool:
    """Recognize a dated canonical Market-points difference, including zero."""
    value = trend.get("magnitude")
    return bool(
        isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)
        and asset_id and trend.get("asset_id") == asset_id and not trend.get("comparison_reasons")
        and trend.get("comparison_units") == "0-1000"
        and trend.get("comparison_start_at") and trend.get("comparison_end_at")
    )


class TrendDirection(str, Enum):
    RISING = "rising"
    FALLING = "falling"
    STABLE = "stable"
    VOLATILE = "volatile"
    INSUFFICIENT = "insufficient_evidence"
    NOT_COMPARABLE = "not_comparable"


@dataclass(frozen=True)
class TrendCheckpoint:
    observation_id: str
    observed_at: str
    value: float
    confidence: int
    reason_codes: tuple[str, ...] = ()
    provider_count: int = 0
    related_asset_ids: tuple[str, ...] = ()
    providers: tuple[str, ...] = ()
    value_scale: str | None = None
    comparison_status: str = "withheld"


@dataclass(frozen=True)
class LeagueLiquidity:
    league_id: str
    transaction_count: int
    recent_transaction_count: int
    ownership_turnover_count: int
    distinct_franchises: int
    last_transaction_at: str | None
    confidence: str
    availability: str


@dataclass(frozen=True)
class MarketTrend:
    asset_id: str
    current_value: float | None
    as_of: str
    direction: TrendDirection
    magnitude: float | None
    magnitude_band: str
    horizon: str | None
    confidence: str
    confidence_score: int
    evidence_coverage: str
    checkpoint_count: int
    latest_checkpoint_age_days: int | None
    observed_high: float | None
    observed_low: float | None
    volatility: float | None
    volatility_band: str
    milestones: dict[str, dict[str, Any]] = field(default_factory=dict)
    event_context: tuple[dict[str, Any], ...] = ()
    checkpoints: tuple[TrendCheckpoint, ...] = ()
    league_liquidity: LeagueLiquidity | None = None
    provenance: dict[str, Any] = field(default_factory=dict)
    comparison_reasons: tuple[str, ...] = ()
    comparison_scope: str = "unavailable"
    comparison_start_at: str | None = None
    comparison_start_value: float | None = None
    comparison_end_at: str | None = None
    comparison_end_value: float | None = None
    current_qualification: str | None = None
    comparison_units: str | None = None
    comparison_providers: tuple[str, ...] = ()
    schema_version: str = TREND_SCHEMA_VERSION
    method_version: str = TREND_METHOD_VERSION

    def public(self, *, compact: bool = False, include_comparison_values: bool = False) -> dict[str, Any]:
        result = asdict(self)
        result["direction"] = self.direction.value
        if compact:
            fields = COMPACT_TREND_FIELDS
            if include_comparison_values:
                fields += ("comparison_start_value", "comparison_end_value")
            return {key: result[key] for key in fields}
        return result
