"""Bounded presentation helpers. No evidence acquisition or qualification."""
from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo


EASTERN = ZoneInfo("America/New_York")


def _clock(raw):
    return datetime.fromisoformat(raw.removesuffix(" UTC") + "+00:00" if raw.endswith(" UTC") else raw.replace("Z", "+00:00"))


def eastern_day(value):
    """Calendar labels keep bare days. Only instants cross day boundaries."""
    raw = str(value or "").strip()
    try:
        if len(raw) == 10:
            return date.fromisoformat(raw).isoformat()
        clock = _clock(raw)
        if clock.tzinfo is None:
            return clock.date().isoformat()
        return clock.astimezone(EASTERN).date().isoformat()
    except (ValueError, TypeError, OverflowError):
        return "Date unavailable"


def wall_clock(clock: datetime, *, seconds=False, fraction=False) -> str:
    """Portable 12-hour display. Never infer a zone from the host."""
    suffix = "AM" if clock.hour < 12 else "PM"
    value = f"{clock.hour % 12 or 12}:{clock.minute:02}"
    if seconds:
        value += f":{clock.second:02}"
        if fraction and clock.microsecond:
            value += f".{clock.microsecond:06}"
    zone = clock.tzname() if clock.tzinfo is not None else None
    return f"{value} {suffix} {zone or '(timezone not recorded)'}"


def exact_time(value):
    """Keep the original instant machine-readable, including fractional seconds."""
    raw = str(value or "").strip()
    label = readable_time(value)
    if label == "Time not recorded":
        return label
    if len(raw) > 10:
        clock = _clock(raw)
        if clock.tzinfo is not None:
            local = clock.astimezone(EASTERN)
            label = f"{local.date()} {wall_clock(local, seconds=True, fraction=True)}"
    return f'<time datetime="{escape(raw)}">{escape(label)}</time>'


def readable_time(value: object) -> str:
    """Format a supplied clock without inventing precision or a timezone."""
    raw = str(value or '').strip()
    if not raw:
        return 'Time not recorded'
    try:
        if len(raw) == 10:
            day = date.fromisoformat(raw)
            return f'{day:%b} {day.day}, {day.year}'
        clock = _clock(raw)
        if clock.tzinfo is not None:
            clock = clock.astimezone(EASTERN)
        return f'{clock:%b} {clock.day}, {clock.year} · {wall_clock(clock)}'
    except (ValueError, TypeError, OverflowError):
        return 'Time not recorded'


def source_details(body: str, *, summary: str = 'Calculations and sources') -> str:
    """Wrap already escaped renderer HTML; never inspect a private payload."""
    return ('<details class="cx-evidence"><summary>' + escape(summary)
            + '</summary><div class="cx-evidence-body">' + body + '</div></details>')


def plain_reason(value: object) -> str:
    """Translate explicit implementation phrases, preserving the actual gap.

    Callers must escape the returned text. Preserve the original in source detail.
    Never apply this to an API contract, qualification code or numerical value.
    """
    text = str(value or '')
    for before, after in (
        ('Review the acquisition-price relationship and available evidence; long-term intrinsic improvement is unavailable.',
         'Compare the Market cost and available lineup evidence. A long-term value forecast is not available.'),
        ('No supporting factor crossed the unified evidence boundary.',
         'No single finding provides enough support for a move.'),
        ('No measured counterargument crossed the unified evidence boundary.',
         'No additional risk was identified.'),
        ('The evidence does not establish an additional drawback.', 'No additional risk was identified.'),
        ('Supported dimensions are published separately; no ambiguous overall grade is manufactured.',
         'DTOS shows individual strengths separately; an overall grade is not calculated for this evidence.'),
        ('Compatible league/week/scoring projection publication unavailable.',
         'Projections are not ready for this league, week and scoring.'),
        ('compatible prepared publication', 'league data for this week'),
        ('compatible projection publication', 'projections for this league and week'),
        ('Canonical Market', 'Market value'),
        ('canonical Market', 'Market value'),
        ('Insufficient FOIS history', 'More past results are needed to assess this.'),
        ('insufficient_fois_history', 'More past results are needed to assess this.'),
        ('Source-qualified', 'From matching records'),
        ('Optimal legal lineup', 'Best projected lineup'),
        ('optimal legal lineup', 'best projected lineup'),
        ('legal replacement production', 'projected points from eligible backups'),
        ('SUPER_FLEX', 'Superflex'),
        ('Optimal legal-lineup production falls', 'Projected points from the best lineup fall'),
        ('Optimal legal-lineup production improves', 'Projected points from the best lineup rise'),
        ('excluded from usable cover', 'excluded from backup options'),
        ('Excluded from usable cover', 'Excluded from backup options'),
        ('disjoint reserve cover', 'different eligible backups'),
        ('No legitimate bilateral construction clears the current constraints.',
         'No offers met the requirements for both teams in this search.'),
        ('Useful replacement production declines without a material supported starter gain or Market compensation.',
         'Projected points from eligible backups fall without a meaningful starting-lineup gain or Market value to offset the loss.'),
        ('Useful replacement production changes', 'Projected points from eligible backups change'),
        ('legal-replacement production falls', 'projected points from eligible backups fall'),
        ('legal-replacement production improves', 'projected points from eligible backups improve'),
        ('legal-replacement production declines', 'projected points from eligible backups decline'),
        ('legal-replacement production', 'projected points from eligible backups'),
    ):
        text = text.replace(before, after)
    return text


def trade_verdict(value: str) -> str:
    """Keep developer verdict codes out of server-rendered customer views."""
    return {
        'COUNTERPARTY LIMITED': 'Difficult sell',
        'HARD INVALID': 'Offer needs changes',
        'NOT EXECUTABLE': 'This trade can’t go through',
        'MISSING REQUIRED EVIDENCE': 'More information needed',
        'ANALYSIS GOAL REQUIRED': 'Choose a goal',
        'STRATEGICALLY POOR': 'Poor fit for the goal',
        'UNRESOLVED': 'Still unclear',
    }.get(value, value)


def counted(number: int, singular: str) -> str:
    """Format a count for a regular noun supplied by the view."""
    return f"{number} {singular}" + ("" if number == 1 else "s")
