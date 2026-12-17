"""Compare a saved league with the shared Sleeper NFL clock without fetching on reads."""
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from src.core.intelligence.season_calendar import ACTIVE_LEAGUE_STATES

POLL_SECONDS = 300


@dataclass(frozen=True, slots=True)
class NFLClock:
    season: int
    week: int
    phase: str


@dataclass(frozen=True, slots=True)
class SavedWeek:
    viewed: int
    current: int

    @property
    def message(self):
        return f"You’re viewing Week {self.viewed}. Update your league to see Week {self.current}."


def _season(value):
    text = str(value or "")
    return int(text) if len(text) == 4 and text.isascii() and text.isdecimal() else None


def _clock(raw):
    if not isinstance(raw, dict):
        return None
    season = _season(raw.get("season"))
    week = raw.get("week")
    phase = raw.get("season_type")
    if season and type(week) is int and 0 <= week <= 23 and phase in {"pre", "regular", "post", "off"}:
        return NFLClock(season, week, phase)
    return None


_PHASE_ORDER = {"pre": 0, "regular": 1, "post": 2, "off": 3}
_publish_lock = Lock()
_observation: tuple[NFLClock, float] | None = None


def _order(clock):
    return clock.season, _PHASE_ORDER[clock.phase], clock.week


def publish_nfl_clock(raw):
    """An older response cannot roll back newer observations from another league."""
    global _observation
    clock = _clock(raw)
    if clock is not None:
        with _publish_lock:
            if _observation is None or _order(clock) >= _order(_observation[0]):
                _observation = clock, monotonic()


def nfl_clock_due():
    return _observation is None or monotonic() - _observation[1] >= POLL_SECONDS


def saved_week(data):
    league = data.get("league") or {}
    if league.get("sport") != "nfl" or league.get("status") not in ACTIVE_LEAGUE_STATES:
        return None
    season = _season(league.get("season"))
    viewed = data.get("week")
    if type(viewed) is not int or not 1 <= viewed <= 18:
        return None
    # Older caches may already label the publication with the newer NFL week
    # while their league records still describe an earlier leg.
    settings = league.get("settings") or {}
    leg, scored = settings.get("leg"), settings.get("last_scored_leg")
    corroborated_rollover = type(leg) is int and type(scored) is int and scored == leg and viewed == leg + 1
    if type(leg) is int and 1 <= leg < viewed and not corroborated_rollover:
        viewed = leg
    observed = _observation
    clocks = (_clock(data.get("nfl_state")), observed[0] if observed else None)
    clock = max((clock for clock in clocks if clock and clock.season == season), key=_order, default=None)
    if clock and clock.phase in {"regular", "post"} and viewed < clock.week <= 18:
        return SavedWeek(viewed, clock.week)
    return None
