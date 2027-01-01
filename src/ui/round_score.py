"""Scoreboard labels shared by Home, League, Schedule and Matchup."""


def round_headline(view, sides, state):
    weeks = view.get('round_weeks') or []
    if len(weeks) < 2 or len(sides) != 2:
        return None
    key = 'round_actual' if view['round_complete'] else 'round_to_date'
    if any(side.get(key) is None for side in sides):
        return None
    selected = view['week']
    title = 'Final round score' if view['round_complete'] else 'Combined round so far'
    label = f'{title} · Week {weeks.index(selected) + 1} of {len(weeks)}'
    a, b = (s[key] for s in sides)
    margin = f'Leading by {a-b:.2f}' if a > b else f'Trailing by {b-a:.2f}' if b > a else 'Level'
    if view['round_complete']:
        margin = f'{a-b:+.2f}' if a != b else 'Tied scores'
    rows = []
    for week in weeks:
        values = [next((r['actual'] for r in s['round_scores'] if r['week'] == week), None) for s in sides]
        if None not in values:
            x, y = values
            rows.append(f'Week {week} · {x:.2f} vs {y:.2f} · {x-y:+.2f}')
        elif week == selected and state == 'pregame':
            rows.append(f'Week {week} · awaiting scoring')
            first, other = (s.get('projection') for s in sides)
            if first is not None and other is not None:
                rows.append(f'Full-week projections · {first:.2f} vs {other:.2f}')
    return key, label, margin, '<br>'.join(rows)
