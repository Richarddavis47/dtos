"""Accessible presentation of a prepared review, never a lineup submission."""
from src.ui import customer_experience as cx

from html import escape
from src.core.intelligence.lineup_review import timestamp
from src.ui.customer_experience import counted
from src.ui.intelligence_presentation import lineup_slot_label


def local_check_time(value):
    instant = timestamp(value)
    if instant is None:
        return "Not recorded"
    return (f'<time data-lineup-local-time datetime="{instant.isoformat()}">'
            f'{instant.astimezone(cx.EASTERN).strftime("%a %b %d")}, {cx.wall_clock(instant.astimezone(cx.EASTERN))}</time>')


def lineup_changes(review):
    """Summarize submitted players entering and leaving the verified lineup."""
    changes = review.get('changes') or ()
    incoming, outgoing = {}, {}
    for change in changes:
        start, sit = change.get('in') or {}, change.get('out') or {}
        if not start.get('player_id') or (sit.get('name') != 'Empty slot' and not sit.get('player_id')):
            return None
        incoming[start['player_id']] = start['name']
        if sit.get('player_id'):
            outgoing[sit['player_id']] = sit['name']
    return ([name for pid, name in incoming.items() if pid not in outgoing],
            [name for pid, name in outgoing.items() if pid not in incoming])


def lineup_change_text(review):
    pairs = lineup_changes(review)
    if not pairs or not pairs[0]:
        return ''
    starts, sits = pairs
    advice = 'Start ' + ', '.join(starts) + '.' + (' Move ' + ', '.join(sits) + ' to the bench.' if sits else '')
    conditional = [f"{change['in']['name']} is {change['availability']}"
                   for change in review['changes']
                   if change.get('availability') in ('questionable', 'doubtful')]
    if conditional:
        return '. '.join(conditional) + '. If cleared, ' + advice[0].lower() + advice[1:]
    if 0 < round(review.get('gain') or 0, 2) < 1:
        return 'Less than a point separates these lineups. ' + advice
    return advice


def forecast_result(opportunity):
    """Render a replay of one saved estimate, separately from the legal ceiling."""
    replay = opportunity.get('forecast_replay')
    if not replay:
        return ''
    difference = replay['difference']
    if difference == 0:
        return f"<p>On replay, the projected lineup tied the submitted starters at <b>{replay['scored']:.2f}</b>.</p>"
    direction = 'more' if difference > 0 else 'fewer'
    return (f"<p>On replay, the projected lineup scored <b>{replay['scored']:.2f}</b>, "
            f"{abs(difference):.2f} points {direction} than the submitted starters.</p>")


def _primary_panel(review, *, compact=False, board=''):
    if not review or review.get("state") == "no_improvement":
        return ""
    active = bool(review.get("actionable"))
    heading = {
        "absence_action": f"Week {review['week']} replacement available",
        "absence_context": f"Week {review['week']} submitted lineup context",
    }.get(review["state"], "Higher-projected lineup available" if active else "Lineup comparison")
    gain = review.get("gain")
    substitutions = lineup_changes(review) if active and review['state'] == 'actionable' else None
    optional = substitutions and substitutions[0] and not review.get('empty_slots')
    if optional and gain is not None and gain > 0:
        heading = f'{counted(len(substitutions[0]), "optional change")} could add {gain:.2f} projected points'
    elif substitutions and review.get('empty_slots'):
        heading = ('Fill an empty starting slot' if review['empty_slots'] == 1
                   else 'Fill your empty starting slots')
    points = (
        f"<p><b>+{gain:.2f} projected points</b> among supported players · Week {review['week']}.</p>"
        if gain is not None and gain > 0 and not optional
        else ""
    )
    if (
        gain is not None
        and gain > 0
        and review.get("baseline_kind") == "named_starter_subtotal"
    ):
        points += (
            f"<p>Compared with {review['baseline']:.2f} projected points from the named starters; "
            f"{counted(review['empty_slots'], 'empty starting slot')}. The points shown are for the named starters only.</p>"
        )
    changes = ""
    if active:

        def name(player):
            return escape(player["name"]) + (
                f" ({escape(player['position'])})" if player.get("position") else ""
            )

        steps = (
            "<ul>"
            + "".join(
                f"<li>{escape(lineup_slot_label(change['slot']))}: {name(change['in'])} instead of {name(change['out'])}.</li>"
                for change in review["changes"]
            )
            + "</ul>"
        )
        instruction = ("Make this change in Sleeper." if len(review['changes']) == 1
                       else "Make these linked moves together in Sleeper.")
        if timestamp(review.get('kickoff_deadline')):
            changes += (f'<p class="thq-lineup-deadline">First affected game locks '
                        f'{local_check_time(review["kickoff_deadline"])}.</p>')
        if compact:
            from src.ui.club import substitution_board
            changes += substitution_board(review, board)
        folded = compact and len(review["changes"]) > 3 and bool(lineup_change_text(review))
        if optional and not folded:
            label = ' class="club-reader"' if compact and gain and gain >= 1 else ''
            changes += f"<p{label}>{escape(lineup_change_text(review))}</p>"
        if not optional and not folded:
            changes += f"{steps}<p>{instruction}</p>"
        checked = local_check_time(review["observed_at"])
        totals = ''
        if review.get('baseline') is not None and review.get('suggested_projection') is not None and not review.get('empty_slots'):
            totals = (f"<p>Submitted starters: {review['baseline']:.2f} projected points. "
                      f"Suggested starters: {review['suggested_projection']:.2f} projected points.</p>")
        change_details = f'<h4>Exact slot changes</h4>{steps}<p>{instruction}</p>' if optional and not folded else ''
        summary = 'See exact slot changes' if optional and not folded else 'Projection checks and dates'
        changes += (
            f"<details><summary>{summary}</summary>{change_details}{totals}<p>Roster checked {checked}. Roster retrieved {cx.exact_time(review['observed_at'])}; projections prepared "
            f"{cx.exact_time(review['projection_observed_at'])}. These are retrieval/preparation times, not a guaranteed provider update time. "
            "Only supported player projections are compared. This alert expires at the first affected kickoff or when either check becomes 15 minutes old.</p></details>"
        )
    deadline = (
        f' data-review-until="{escape(review["valid_until"])}" data-review-checked-at="{escape(review["verified_at"])}"'
        if active
        else ""
    )
    return (
        f'<section class="lineup-review" data-lineup-review="{review["state"]}"{deadline} aria-label="Lineup review">'
        f"<h3>{heading}</h3>{points}<div data-review-current>"
        + (f"<p>{escape(review['reason'])}</p>" if not optional else f"<p>Week {review['week']} · Make any changes in Sleeper.</p>")
        + changes + '</div>'
        + ('<p data-review-expired role="status" aria-live="polite" hidden>This lineup check has expired. Reload to recheck game locks and evidence before changing your lineup.</p>' if active else '')
        + '<p><a class="button" href="https://sleeper.com/" rel="noopener noreferrer">Review in Sleeper</a></p></section>'
    )


def fallback_panel(fallback, *, heading="Lineup fallback"):
    if not fallback:
        return ""
    if not fallback.get("moves"):
        return f'<section class="lineup-review"><h3>{escape(heading)}</h3><p>{escape(fallback["reason"])}</p></section>'
    starter = escape(fallback["starter"])
    moves = fallback["moves"]
    def slot_name(slot):
        return escape("Superflex" if slot in {"SUPER_FLEX", "SUPERFLEX"} else slot)
    slot, backup, _ = moves[0]
    if len(moves) == 1:
        plan = f"<p>If {starter} is ruled out, {escape(backup)} can cover {slot_name(slot)}.</p>"
    else:
        plan = f"<p>If {starter} is ruled out, make these moves together.</p><ul>"
        plan += "".join(f"<li>{slot_name(slot)}: {escape(incoming)} in for {escape(outgoing)}.</li>"
                        for slot, incoming, outgoing in moves) + "</ul>"
    if any(slot in {"SUPER_FLEX", "SUPERFLEX"} for slot, _, _ in moves):
        plan += "<p>A Superflex slot can start a QB, RB, WR, or TE if eligible under your league rules.</p>"
    note = " A required game starts before the starter’s game. Waiting for final status could close this option." if fallback["earlier_game"] else ""
    return (
        f'<section class="lineup-review" data-lineup-review="fallback" data-review-until="{escape(fallback["valid_until"])}"'
        f' data-review-checked-at="{escape(fallback["verified_at"])}" aria-label="{escape(heading)}">'
        f'<h3>{escape(heading)}</h3><div data-review-current>{plan}'
        f'<p>Decide before {local_check_time(fallback["kickoff_deadline"])} game lock.{note} '
        f'Recheck by {local_check_time(fallback["valid_until"])}.</p></div>'
        '<p data-review-expired role="status" aria-live="polite" hidden>'
        'This fallback check has expired. Check Sleeper before making any lineup changes.</p>'
        '<p><a class="button" href="https://sleeper.com/" rel="noopener noreferrer">Review in Sleeper</a></p></section>'
    )


def lineup_recheck_panel(recheck, fallback):
    if not recheck:
        return fallback_panel(fallback)
    return (
        f'<div class="lineup-recheck" id="lineup-recheck" data-lineup-recheck-scope="{escape(recheck["scope"])}"'
        f' data-lineup-observed="{escape(recheck["observed_at"] or "")}"'
        f' data-lineup-has-fallback="{str(bool(fallback)).lower()}">'
        + fallback_panel(fallback)
        + '<div class="lineup-recheck-controls">'
        f'<p>Submitted lineup last checked: {local_check_time(recheck["observed_at"])}.</p>'
        '<button type="button" class="btn" data-lineup-recheck hidden>Recheck lineup</button>'
        '<p data-lineup-recheck-status role="status" tabindex="-1" hidden></p></div></div>'
    )


def review_panel(review, *, recheck=None, compact=False, board=''):
    review = review or {}
    return _primary_panel(review.get("absence") or review, compact=compact, board=board) + lineup_recheck_panel(recheck, review.get("fallback"))
