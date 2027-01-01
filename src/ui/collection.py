"""Compact record navigation for saved, historical and scoped league views."""
from html import escape

from src.ui.club import ROOT, crest, portrait

CSS = (ROOT / 'css' / 'collection.css').read_text(encoding='utf-8')


def record_heading(subject, period, *, icon='', note=''):
    description = f'<span>{escape(str(note))}</span>' if note else ''
    return (f'<header class="record-heading">{icon}<div><small>{escape(str(period))}</small>'
            f'<h2>{escape(str(subject))}</h2>{description}</div></header>')


def section_links(label, links):
    return (f'<nav class="section-links" aria-label="{escape(label)}">' + ''.join(
        f'<a href="{escape(href)}">{escape(text)}</a>' for text, href in links) + '</nav>')


def search_item(row):
    kind = str(row['result_type'])
    label = str(row['display_label'])
    url = str(row['canonical_url'])
    if kind == 'player':
        image = portrait(url.removeprefix('/players/'))
    elif kind in ('franchise', 'general_manager'):
        image = crest(label)
    else:
        image = '<span class="pick-emblem" aria-hidden="true">' + ('#' if kind == 'pick' else '⇄') + '</span>'
    from src.ui.intelligence_presentation import human_status
    status = human_status(row.get('historical_availability') or row.get('resolution_status'))
    period = str(row.get('relevant_season') or '')
    category = kind.replace('_', ' ').title()
    return (f'<li><a class="record-result" href="{escape(url)}">{image}<span><b>{escape(label)}</b>'
            f'<small>{escape(category)} · {escape(period)} {escape(status)}</small></span>'
            '<span aria-hidden="true">›</span></a></li>')
