"""League game samples from an immutable publication, without provider or account reads."""

from dataclasses import dataclass
from math import fsum

from src.core.player_value_projection.sleeper_actuals import (
    METHOD, SOURCE, actual_display, score_number, scoring_identity,
)


@dataclass(frozen=True)
class GameSample:
    season: str
    through: int
    weeks: tuple[int, ...]
    ppg: float
    # Completed, matched observations only. Never apportion an aggregate to weeks.
    games: tuple[tuple[int, float], ...] = ()
    unmatched: int = 0
    corrections: tuple[int, ...] = ()

    @property
    def detail(self):
        count = len(self.weeks)
        if not self.games:
            return f"{self.season} · {count} games · through Week {self.through}"
        source = "Sleeper scores"
        extra = f" · {self.unmatched} games without scores" if self.unmatched else ""
        if self.unmatched == 1:
            extra = " · 1 game without a score"
        return f"{self.season} · {count} games · through Week {self.through} · {source}{extra}"


def game_samples(data, ids=None):
    """Intersect game records and actuals by exact player, season and week.

    The NFL sample proves participation, even when an individual bonus component
    is absent. Only the selected league's completed results supply native points.
    Never mix sources, bridge generations, or infer participation from a score.
    """
    league = data.get("league") or {}
    pub = data.get("canonical_player_production") or {}
    scoring = data.get("scoring_settings") or league.get("scoring_settings")
    season = str(league.get("season"))
    lid = str(league.get("league_id") or "")
    end = pub.get("completed_week_boundary")
    if (not lid or not season.isdigit() or not scoring or type(end) is not int
            or not 1 <= end <= 18 or str(pub.get("league_id")) != lid
            or str(pub.get("season")) != season):
        return {}
    try:
        key = scoring_identity(scoring)
    except (ValueError, TypeError):
        return {}
    if key != pub.get("scoring_fingerprint"):
        return {}
    native = pub.get("sleeper_actuals") or {}
    if "sleeper_actuals" in pub:
        source = data.get("season_matchups") or {}
        completed = (league.get("settings") or {}).get("last_scored_leg")
        if (type(completed) is not int or not 1 <= completed <= 18
                or native.get("method_version") != METHOD or native.get("source") != SOURCE
                or native.get("league_id") != lid or str(native.get("season")) != season
                or native.get("scoring_fingerprint") != key or not native.get("source_generation")
                or str(source.get("league_id")) != lid or str(source.get("season")) != season
                or (not source.get("scoring_fingerprint")
                    and native.get("scoring_provenance") != "retained_atomic_league_context")
                or source.get("semantic_generation") != native["source_generation"]
                or source.get("scoring_fingerprint", key) not in (None, key)
                or native.get("reason")):
            return {}
    players = pub.get("players") or {}
    samples = {}
    for pid in (players if ids is None else ids):
        analysis = (players.get(pid) or {}).get("non_sleeper_analysis") or {}
        window = next((w for w in analysis.get("windows") or ()
                       if w.get("label") == "Season Average" and str(w.get("season")) == season), {})
        weeks = window.get("weeks") or ()
        if (not weeks or len(weeks) > 18 or not all(type(w) is int and 1 <= w <= end for w in weeks)
                or len(weeks) != window.get("observation_count") or len(set(weeks)) != len(weeks)):
            continue
        if not native:
            # Read-only compatibility with complete, pre-native analysis windows.
            points = score_number(window.get("fantasy_points"))
            if points is not None and window.get("scored_count") == len(weeks) and not window.get("missing_components"):
                samples[pid] = GameSample(season, end, tuple(sorted(weeks)), points)
            continue
        observations = (native.get("players") or {}).get(pid) or ()
        if len(observations) > 18:
            continue
        scores = {}
        corrections = set()
        for row in observations:
            w = row.get("week")
            if (type(w) is not int or w not in weeks or w > completed
                    or str(row.get("season")) != season or row.get("state") != "completed"):
                continue
            if w in scores or "conflicting_sleeper_scores" in (row.get("reasons") or ()):
                scores[w] = None
            else:
                scores[w] = score_number(row.get("points"))
            if row.get("corrected"):
                corrections.add(w)
        games = tuple((w, scores[w]) for w in sorted(scores) if scores[w] is not None)
        if games:
            covered = tuple(w for w, _ in games)
            samples[pid] = GameSample(season, min(end, completed), covered,
                fsum(v for _, v in games) / len(games), games, len(weeks) - len(games),
                tuple(w for w in covered if w in corrections))
    return samples


def scoring_ranks(data, samples, pid):
    """Competition rank by displayed PPG over the league's prepared results."""
    sample = samples.get(pid)
    if not sample or not sample.games:
        return {}
    catalog = data.get("players") or {}
    position = (catalog.get(pid) or {}).get("position")
    value = float(actual_display(sample.ppg))
    total = ahead = peers = higher = 0
    for key, row in samples.items():
        if not row.games or key not in catalog:
            continue
        better = float(actual_display(row.ppg)) > value
        total += 1
        ahead += better
        if position and catalog[key].get("position") == position:
            peers += 1
            higher += better
    result = {"Overall": (1 + ahead, total)} if total > 1 else {}
    if peers > 1:
        result[position] = (1 + higher, peers)
    return result


@dataclass(frozen=True)
class SeasonRank:
    position: str
    rank: int
    size: int
    points: str
    through: int
    season: str

    @property
    def detail(self):
        return (f"{self.position}{self.rank} of {self.size} measured · {self.points} pts · "
                f"{self.season} through Week {self.through}")


def season_ranks(data, samples):
    """Competition ranks in a partial pool, never infer a complete NFL leaderboard.

    Start with the publication, not franchise membership. Count one primary
    position per player. Require an actual for every recorded appearance,
    including zero and negative games. Pre-native averages cannot supply totals.
    """
    catalog = data.get("players") or {}
    groups = {}
    for pid, sample in samples.items():
        pos = (catalog.get(pid) or {}).get("position")
        if pos not in ("QB", "RB", "WR", "TE", "K", "DEF") or not sample.games or sample.unmatched:
            continue
        score = actual_display(fsum(value for _, value in sample.games))
        groups.setdefault((pos, sample.season, sample.through), []).append((float(score), pid, score))
    result = {}
    for (pos, season, through), pool in groups.items():
        if len(pool) < 2:
            continue
        previous = None
        for index, (total, pid, points) in enumerate(sorted(pool, reverse=True), 1):
            if total != previous:
                rank = index
            result[pid] = SeasonRank(pos, rank, len(pool), points, through, season)
            previous = total
    return result
