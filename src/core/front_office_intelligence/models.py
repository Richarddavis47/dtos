"""Explainable Front Office Intelligence contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from src.core.asset_intelligence import Evidence
from src.core.competitive_window import CompetitiveWindowContract
from src.core.decision_engine import TeamDecision


@dataclass(frozen=True)
class ActivityProfile:
    level: str
    trades: int
    waivers: int
    adds: int
    drops: int
    draft_assets: int
    evidence: tuple[Evidence, ...]
    observed_activity: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AssetPreference:
    label: str
    strength: str
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class FrontOfficeReport:
    roster_id: int
    owner_name: str
    team_name: str
    executive_summary: str
    competitive_window: CompetitiveWindowContract
    philosophies: tuple[str, ...]
    negotiation_style: str
    activity: ActivityProfile
    asset_preferences: tuple[AssetPreference, ...]
    strengths: tuple[str, ...]
    constraints: tuple[str, ...]
    confidence: int
    evidence: tuple[Evidence, ...]
    decision: TeamDecision
    front_office_evidence: dict[str, Any] | None = None


@dataclass(frozen=True)
class NegotiationForecast:
    opening_recommendation: str
    expected_counter: str
    acceptance_probability: int | None
    walk_away_point: str
    alternative_structures: tuple[str, ...]
    fallback_targets: tuple[str, ...]
    notes: tuple[str, ...]
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class CompatibilityReport:
    first_roster_id: int
    second_roster_id: int
    score: int
    difficulty: str
    shared_interests: tuple[str, ...]
    conflicting_priorities: tuple[str, ...]
    best_trade_themes: tuple[str, ...]
    bilateral_trades: int
    forecast: NegotiationForecast
    evidence: tuple[Evidence, ...]

    # Presentation evidence is recipient-specific. The legacy score remains
    # an input to the existing Trade evaluator.
    first_needs: tuple[str, ...] = ()
    second_needs: tuple[str, ...] = ()
    first_matches: tuple[str, ...] = ()
    second_matches: tuple[str, ...] = ()
    roster_coverage_complete: bool = False
    first_leads: tuple[str, ...] = ()
    second_leads: tuple[str, ...] = ()

    @property
    def discovery_score(self) -> int | None:
        matches = len(self.first_matches) + len(self.second_matches)
        return min(100, 40 + 15 * matches) if self.roster_coverage_complete and matches else None

    def discovery_payload(self) -> dict[str, Any]:
        score = self.discovery_score
        difficulty = None if score is None else 'Favorable' if score >= 75 else 'Workable'
        return asdict(self) | {
            'score': score, 'difficulty': difficulty,
            'score_basis': 'recipient-specific current roster fit' if score is not None else None,
        }


@dataclass(frozen=True)
class RelationshipEdge:
    first_roster_id: int
    second_roster_id: int
    bilateral_trades: int
    compatibility_score: int


@dataclass(frozen=True)
class LeagueFrontOfficeModel:
    reports: dict[int, FrontOfficeReport]
    compatibilities: dict[tuple[int, int], CompatibilityReport]
    relationships: tuple[RelationshipEdge, ...]

    def compatibility(self, first: int, second: int) -> CompatibilityReport:
        key = tuple(sorted((first, second)))
        if first == second or key not in self.compatibilities:
            raise ValueError("Compatibility requires two available Front Offices.")
        return self.compatibilities[key]
