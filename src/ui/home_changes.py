"""Compact private Home review, with a deliberate form action."""

from html import escape

from src.ui.customer_experience import readable_time


def _item(row):
    return (f'<li><strong>{escape(row["title"])}</strong>'
            f'<p>{escape(row["detail"])}</p><small>{escape(readable_time(row["date"]))}</small> '
            f'<a class="ds-action" href="{escape(row["href"], quote=True)}">{escape(row["action"])}</a></li>')


def markup(*, previous=None, items=(), limitations=(), form=None, message=None):
    title = ('<section class="card home-change-review" id="home-what-changed" aria-labelledby="home-change-title">'
             '<style>.home-change-review{overflow-wrap:anywhere}.home-change-review h2{margin-top:0}'
             '.home-change-review ul{padding-inline-start:20px;margin:10px 0}'
             '.home-change-review li~li{margin-top:12px}.home-change-review li p{margin:3px 0}'
             '.home-change-review li small{color:var(--muted)}.home-change-review .ds-action{min-height:44px}'
             '.home-change-review summary{min-height:44px;align-content:center;cursor:pointer}</style>'
             '<h2 id="home-change-title">What’s changed since your last visit</h2>')
    if previous:
        title += f'<p>Since your review on {escape(readable_time(previous))}.</p>'
    if message:
        title += f'<p>{escape(message)}</p>'
    if items:
        title += '<ul>' + ''.join(_item(row) for row in items[:3]) + '</ul>'
        if len(items) > 3:
            title += (f'<details><summary>See more changes ({len(items)-3})</summary><ul>'
                      + ''.join(_item(row) for row in items[3:]) + '</ul></details>')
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
