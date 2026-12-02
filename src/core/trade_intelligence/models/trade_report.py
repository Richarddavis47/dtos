"""Immutable trade opportunity and dossier contracts."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from src.core.asset_intelligence import Evidence
from src.core.competitive_window import CompetitiveWindowContract


class TradePriority(str, Enum):
    URGENT = "Urgent"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    FUTURE_WATCH = "Future Watch"


class TradeType(str, Enum):
    CHAMPIONSHIP_PUSH = "Championship Push"
    REBUILD = "Rebuild"
    VALUE_ARBITRAGE = "Value Arbitrage"
    AGE_SWAP = "Age Swap"
    PICK_ACQUISITION = "Pick Acquisition"
    DEPTH_UPGRADE = "Depth Upgrade"
    ELITE_CONSOLIDATION = "Elite Consolidation"
    ROSTER_BALANCE = "Roster Balance"
    MARKET_EXPLOIT = "Market Exploit"
    SELL_HIGH = "Sell High"
    BUY_LOW = "Buy Low"


@dataclass(frozen=True)
class TradeAsset:
    asset_id: str
    kind: str
    label: str
    position: str | None
    dynasty_value: int | None
    redraft_value: int | None
    market_value: int | None
    team_fit_value: int | None
    risk: int
    source_roster_id: int
    trade_value: int | None = None
    liquidity_score: int = 50
    confidence_score: int = 60
    calibration_status: str = "partially_calibrated"
    original_roster_id: int | None = None
    current_owner_id: int | None = None
    season: int | None = None
    round: int | None = None
    projected_range: str | None = None
    projected_range_confidence: str | None = None
    exact_slot: str | None = None
    age: float | None = None
    positional_rank: str | None = None
    pick_market_evidence: dict[str, Any] | None = None
    pick_tier_label: str | None = None
    pick_price_label: str | None = None
    market_fact: dict[str, Any] | None = None


@dataclass(frozen=True)
class TradeProposal:
    active_roster_id: int
    partner_roster_id: int
    assets_sent: tuple[TradeAsset, ...]
    assets_received: tuple[TradeAsset, ...]
    package_type: str


@dataclass(frozen=True)
class PartnerReport:
    roster_id: int
    team_name: str
    owner_name: str
    compatibility_score: int
    difficulty: str
    negotiation_complexity: str
    complementary_needs: tuple[str, ...]
    historical_trades: int
    evidence: tuple[Evidence, ...]
    negotiation_style: str = "Neutral default — insufficient trade history"
    acceptance_likelihood: int | None = None
    expected_counter: str = "No evidence-supported counter pattern is available."
    forecast_notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class TradeImpact:
    current_outlook: int | None
    future_outlook: int | None
    roster_balance: int
    positional_depth: int
    asset_value: int | None
    risk: int
    opportunity_cost: int | None
    market_efficiency: int | None
    championship_outlook: int | None
    evidence: tuple[Evidence, ...]
    limitations: tuple[str, ...]


@dataclass(frozen=True)
class NegotiationPlan:
    opening_offer: str
    minimum_offer: str
    maximum_offer: str
    likely_counter: str
    walk_away_point: str
    fallback_offer: str
    alternative_targets: tuple[str, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class TradeRecommendation:
    title: str
    summary: str
    trade_type: TradeType
    priority: TradePriority
    confidence: int
    expected_value: int | None
    acceptance_likelihood: int | None
    evidence: tuple[Evidence, ...]
    recommendation_status: str = "accepted"
    reason_code: str | None = None


@dataclass(frozen=True)
class TradeDossier:
    proposal: TradeProposal
    partner: PartnerReport
    recommendation: TradeRecommendation
    impact: TradeImpact
    negotiation: NegotiationPlan
    executive_summary: str
    strengths: tuple[str, ...]
    weaknesses: tuple[str, ...]
    risks: tuple[str, ...]
    why_active_improves: str
    why_partner_improves: str
    why_realistic: str
    why_now: str
    competitive_window: CompetitiveWindowContract
    historical_context: dict[str, Any] | None = None
    market: Any = None
