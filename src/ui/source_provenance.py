"""Bounded presentation over prepared diagnostic facts; no solving or source reads."""
from src.ui import customer_experience as cx

from datetime import datetime
from html import escape

from src.core.projection_intelligence.sleeper_provider import source_update_time


def projection_timing_text(evidence):
    """Describe observation ages, not projection completeness or player ability."""
    states = {str(value).casefold() for value in evidence.get("projection_freshness") or []}
    parts = []
    if "fresh" in states:
        parts.append("Some projection observations are recent" if len(states) > 1 else "Projection observations are recent")
    if "aging" in states:
        parts.append("some are at least an hour old" if parts else "Projection observations are at least an hour old")
    if "stale" in states:
        parts.append("some are at least six hours old" if parts else "Projection observations are at least six hours old")
    if not states or states - {"fresh", "aging", "stale"}:
        parts.append("other update times are not verified" if parts else "Projection update times are not verified")
    return "; ".join(parts) + "."


def source_presentation(evidence, identity=None, *, now=None):
    """Keep complete original clocks separate from the short, qualified range."""
    from src.core.intelligence.roster_diagnostics import _now

    now = now or _now()
    original = list(
        dict.fromkeys(str(t) for t in evidence.get("source_observations") or [])
    )
    valid, display_clocks, unknown = [], [], 0
    for stamp in original:
        normalized = source_update_time(stamp)
        parsed = datetime.fromisoformat(normalized) if normalized else None
        if parsed is None:
            unknown += 1
        elif parsed > now:
            unknown += 1
            display_clocks.append((stamp, ' · Source reported a future time. DTOS could not verify it.'))
        else:
            valid.append(parsed)
            display_clocks.append((stamp, ''))
    scoped = evidence.get("freshness_source_scope") == "league_rosters_excluding_explicit_reserve_storage"
    parts = [
        "Projection updates: "
        + projection_timing_text(evidence).rstrip(".")
        + (" (this roster comparison)" if scoped else ""),
        f"{len(valid)} distinct source observation{'' if len(valid) == 1 else 's'}" + (" across the full publication" if scoped else ""),
    ]
    if valid:

        def label(value):
            local = value.astimezone(cx.EASTERN)
            return f"{local:%b %d, %Y} {cx.wall_clock(local)}"

        parts.append(
            "Observed " + label(valid[0])
            if len(valid) == 1
            else "Earliest " + label(min(valid)) + "; latest " + label(max(valid))
        )
    if unknown or not original:
        parts.append(
            ("Some source update times in the full publication cannot be verified; provenance is incomplete"
             if scoped else "Some source update times cannot be verified; provenance is incomplete")
        )
    if evidence.get("refresh", {}).get("retained_publication"):
        parts.append(
            "Using retained projection evidence; latest refresh did not complete"
        )
    if evidence.get("conclusion_state") != "current":
        parts.append("This comparison is provisional; freshness or player availability is not fully verified"
                     if evidence.get("conclusion_state") == "provisional" else
                     "A complete compatible lineup comparison cannot be verified")
    summary = (
        '<p class="diagnostic-source-summary">' + escape(" · ".join(parts)) + ".</p>"
    )
    # Keep exact timestamps available to keyboard and non-scripted clients.
    # No precision is discarded, even when a feed reports many per second.
    # In the advanced panel the first receipt is readable immediately.
    # Even a very large publication exposes only that one exact time at rest.
    groups = [f'<p>{cx.exact_time(stamp)}{note}</p>' for stamp, note in display_clocks[:1]]
    for start in range(1, len(display_clocks), 12):
        chunk = display_clocks[start:start + 12]
        rows = "".join("<li>" + cx.exact_time(stamp) + qualifier + "</li>" for stamp, qualifier in chunk)
        groups.append(f'<details><summary>Original times · {start + 1}–{start + len(chunk)}</summary><ul>{rows}</ul></details>')
    clocks = ''.join(groups)
    if unknown:
        summary_note = ('One recorded entry has no verified source update time.' if unknown == 1
                        else f'{unknown} recorded entries have no verified source update time.')
    else:
        summary_note = ''
    week = (identity or {}).get("week")
    context = f"<p>Sleeper projections for Week {week}.</p>" if type(week) is int else "<p>Sleeper projection evidence.</p>"
    limitations = "".join("<li>" + escape(str(note)) + "</li>" for note in evidence.get("limitations") or ())
    details = (
        '<details class="diagnostic-source-provenance"><summary>Detailed source provenance</summary>'
        + ("<p>Freshness for this roster comparison uses its eligible roster references. The full publication clocks below also include assets outside that comparison.</p>" if scoped else "")
        + "<p>Original source observations; retrieval and refresh attempts do not reset source age. Fresh before 1 hour; Aging from 1 hour; Stale from 6 hours.</p>"
        '<div style="max-height:24rem;overflow:auto;overflow-wrap:anywhere" tabindex="0" role="region" aria-label="Complete source observations">'
        + (
            clocks
            if clocks
            else "<p>No verified source observation time is recorded.</p>"
        )
        + '</div>' + (f'<p>{summary_note}</p>' if summary_note else '') + context
        + ("<h4>Limits of this lineup check</h4><ul>" + limitations + "</ul>" if limitations else "")
        + "</details>"
    )
    return summary, details
