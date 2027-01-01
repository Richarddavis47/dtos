"""Compact League navigation and a prepared score preview."""
from html import escape
from urllib.parse import urlencode

from src.core.intelligence.season_calendar import matchup_calendar
from src.core.player_value_projection.sleeper_actuals import actual_display
from src.ui.design_system import DESIGN_SYSTEM_VERSION


def matchup_week_control(data, selected):
    calendar = matchup_calendar(data.get("league") or {}, data.get("week") or 1, data.get("nfl_state"))
    weeks = sorted(set(calendar.get("regular_season_weeks") or []) | {
        week for group in calendar.get("playoff_rounds") or [] for week in group
    } | {selected})
    index = weeks.index(selected)

    def arrow(label, symbol, target):
        if target is None:
            return f'<span class="league-week-unavailable" aria-hidden="true">{symbol}</span>'
        return f'<a href="/league?week={target}" aria-label="{label}, Week {target}">{symbol}</a>'

    previous = arrow("Previous matchup week", "‹", weeks[index - 1] if index else None)
    following = arrow("Next matchup week", "›", weeks[index + 1] if index + 1 < len(weeks) else None)
    return f'<nav class="league-week-control" aria-label="Matchup preview week">{previous}<strong>Week {selected}</strong>{following}</nav>'


def league_heading(control=""):
    return (f'<header class="league-heading" data-dtos-component="page-header" '
            f'data-design-system="{DESIGN_SYSTEM_VERSION}"><h1>League</h1>{control}</header>')


def matchup_preview(week, view, viewer, week_control, teams=()):
    from src.ui.league_board import mark
    all_href = f'/matchups?week={week}'
    identity, sides = next(iter(view.get("groups", {}).items()), (None, []))
    has_matchup = identity is not None and len(sides) == 2 and view.get("availability") == "available"
    all_action = '' if has_matchup else ' data-dtos-action="primary"'
    heading = (f'<div class="league-section-heading"><h2 id="league-matchup-title">Week {week} matchups</h2>'
               f'<a href="{all_href}"{all_action}>All matchups</a></div>')
    if not has_matchup:
        if not viewer:
            note = "Select your franchise to see its matchup here."
        elif not view["opponents_locked"]:
            note = "Playoff opponents are not confirmed for this week."
        elif any(row["roster_id"] == viewer for row in view.get("byes", [])):
            note = "Your franchise has a confirmed first-round bye."
        elif view["availability"] != "available":
            note = "Matchup evidence is unavailable for this week."
        else:
            note = "A matchup for your team has not been confirmed for this week."
        content = f'<p class="card">{note}</p>'
    else:
        from src.ui.round_score import round_headline
        state = view["states"][identity]
        label = {"pregame": "Projected points", "in-game": "Live score", "final": "Final score"}[state]
        scores, totals = [], []
        ordered = sorted(sides, key=lambda s: s.get("roster_id") != viewer)
        board = round_headline(view, ordered, state)
        for side in ordered:
            value = side[board[0]] if board else side["projection"] if state == "pregame" else side["actual"]
            totals.append(value)
            score = ('—' if value is None else f'{value:.2f}' if state == "pregame" else actual_display(value))
            missing = ''
            if value is None and state == 'pregame':
                missing = f'<small>Projection incomplete · {side["supported_slots"]}/{side["expected_slots"]} slots</small>'
            elif value is None:
                missing = '<small>Score unavailable</small>'
            name = escape(str(side["team"]))
            team = next((t for t in teams if t.get("roster_id") == side["roster_id"]), side)
            scores.append(f'<div>{mark(team)}<span><b>{name}</b><strong>{score}</strong>{missing}</span></div>')
        query = urlencode({"week": week})
        href = f'/matchups/{escape(identity, quote=True)}?{query}'
        future = '<small>Based on the source-listed lineup. Future submissions may change.</small>' if view["period"] == "future" else ''
        margin = ""
        if len(totals) == 2 and None not in totals:
            margin = f" · {totals[0] - totals[1]:+.2f}"
        qualifier = " · Week only" if view.get("round_weeks") else ""
        if board:
            label, qualifier, margin = board[1], "", " · " + board[2]
            future = f'<small>{board[3]}</small>' + future
        if view["period"] == "saved":
            qualifier += " · Saved week"
        content = (f'<div class="league-matchup-preview" data-game-state="{state}">'
                   f'<div class="lb-lights">{label}{qualifier}{margin}</div>'
                   f'<div class="league-score-pair">{scores[0]}<small>vs</small>{scores[1]}</div>{future}'
                   f'<a class="lb-open" data-dtos-action="primary" href="{href}">View matchup</a></div>')
    return f'<section class="league-matchup" aria-labelledby="league-matchup-title">{heading}{week_control}{content}</section>'
