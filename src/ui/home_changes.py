"""Compact private Home review, with a deliberate form action."""

from html import escape

from src.ui.customer_experience import readable_time


def _item(row, data, mark):
    from src.ui.club import portrait
    pid = row.get('player_id')
    player = ((data or {}).get('players') or {}).get(pid) or {}
    info = ' · '.join(str(player[k]) for k in ('position', 'team') if player.get(k))
    category = {'market': 'Market', 'standings': 'League', 'lineup': 'Lineup', 'activity': 'Activity',
                'offers': 'Trade', 'picks': 'Draft'}.get(row['kind'], 'Update')
    icon = portrait(pid) if pid else mark
    return (f'<li><a class="hq-change" href="{escape(row["href"], quote=True)}" data-kind="{row["kind"]}">'
            f'{icon}<span><small>{category} · {escape(readable_time(row["date"]))}</small>'
            f'<strong>{escape(row["title"])}</strong> {escape(info)}'
            f'<span>{escape(row["detail"])}</span><small>{escape(row["action"])} ›</small></span></a></li>')


def markup(*, previous=None, items=(), limitations=(), form=None, message=None, data=None, mark=''):
    title = ('<section class="card home-change-review" id="home-what-changed" aria-labelledby="home-change-title">'
             '<h2 id="home-change-title">What’s changed since your last visit</h2>')
    if previous:
        title += f'<p>Since your review on {escape(readable_time(previous))}.</p>'
    if message:
        title += f'<p>{escape(message)}</p>'
    if items:
        title += '<ul>' + ''.join(_item(row, data, mark) for row in items[:3]) + '</ul>'
        if len(items) > 3:
            title += (f'<details><summary>See more changes ({len(items)-3})</summary><ul>'
                      + ''.join(_item(row, data, mark) for row in items[3:]) + '</ul></details>')
    if limitations:
        title += '<p>Limited comparison for: ' + escape(', '.join(limitations)) + '.</p>'
    if form:
        hidden = ''.join(f'<input type="hidden" name="{key}" value="{escape(value, quote=True)}">'
                         for key, value in form.items())
        button = 'Mark changes reviewed' if previous else 'Start tracking changes'
        explanation = ('This saves the league evidence shown here for your next comparison.'
                       if previous else 'Save today’s league evidence as your first comparison point.')
        title += (f'<form method="post" action="/api/home/review-changes">{hidden}'
                  f'<p>{explanation}</p><button class="btn" type="submit">{button}</button></form>')
    return title + '</section>'
