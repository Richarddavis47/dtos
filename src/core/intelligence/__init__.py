"""Public unified intelligence platform API."""
from src.core.intelligence.cache import IntelligenceCache, intelligence_cache
from src.core.intelligence.confidence import UnifiedConfidence, calculate_confidence
from src.core.intelligence.context import IntelligenceContext, build_context
from src.core.intelligence.evidence import UnifiedEvidence
from src.core.intelligence.models import IntelligenceResult
from src.core.intelligence.orchestrator import IntelligenceOrchestrator, intelligence_orchestrator
from src.core.intelligence.recommendations import UnifiedRecommendation
from src.core.intelligence.registry import IntelligenceRegistry, intelligence_registry
from src.core.asset_intelligence import AssetContext
from src.core.front_office_intelligence import build_league_model
from src.core.trade_intelligence.bilateral import evaluate_bilateral
from src.core.trade_intelligence.capital_assessment import (
    TRADE_EVALUATION_POLICY_VERSION,
    pick_identity_errors as trade_pick_identity_errors,
    resolve_strategy as resolve_trade_strategy,
)
from src.core.trade_intelligence.engine.trade_generator import generate_proposals
from src.core.trade_intelligence.market import build_asset_pool
from src.core.trade_intelligence.market.positional_rank import apply_positional_ranks
from src.core.trade_intelligence.models import TradeAsset, TradeProposal
from src.core.trade_intelligence.lineup import _eligible as lineup_slot_eligible
from src.core.trade_intelligence.lineup import BENCH_SLOTS as lineup_bench_slots, eligible_positions as lineup_eligible_positions
from src.core.trade_intelligence.lineup import optimal_legal_lineup as optimal_legal_lineup
from src.core.trade_intelligence.lineup_memo import SearchLineupMemo
from src.core.trade_intelligence.market_balance import market_balance as trade_market_balance
from src.core.trade_intelligence.package_quality import package_blocks_recommendation
from src.core.trade_intelligence.roster_space import (
    active_player_ids as trade_active_player_ids,
    configured_active_slots as trade_configured_active_slots,
    pickup_ir_evidence,
    pickup_roster_space,
    prepared_capacity,
    roster_capacity,
    sleeper_membership_verified,
)
from src.core.trade_intelligence.evidence_context import (
    TradeEvidenceContext, build_trade_evidence_context, qualify_partner_explanation,
)

def evaluate_horizon_impact(data, proposal, service):
    """Public proposal-local projection boundary; core owns implementation."""
    from src.core.trade_intelligence.horizon_impact import evaluate_horizon_impact as evaluate
    return evaluate(data, proposal, service)


__all__ = ["AssetContext", "IntelligenceCache", "IntelligenceContext", "IntelligenceOrchestrator", "IntelligenceRegistry", "IntelligenceResult", "SearchLineupMemo", "TradeAsset", "TradeEvidenceContext", "TradeProposal", "TRADE_EVALUATION_POLICY_VERSION", "UnifiedConfidence", "UnifiedEvidence", "UnifiedRecommendation", "apply_positional_ranks", "build_asset_pool", "build_context", "build_league_model", "build_trade_evidence_context", "calculate_confidence", "evaluate_bilateral", "evaluate_horizon_impact", "generate_proposals", "intelligence_cache", "intelligence_orchestrator", "intelligence_registry", "lineup_slot_eligible", "lineup_bench_slots", "lineup_eligible_positions", "optimal_legal_lineup", "package_blocks_recommendation", "pickup_ir_evidence", "pickup_roster_space", "prepared_capacity", "roster_capacity", "qualify_partner_explanation", "resolve_trade_strategy", "sleeper_membership_verified", "trade_active_player_ids", "trade_configured_active_slots", "trade_market_balance", "trade_pick_identity_errors"]
