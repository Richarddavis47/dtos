"""My Team acquisition possibilities, kept separate from offer qualification."""
from html import escape
from src.ui.club import portrait
from src.ui.player_actions import player_action


def render_targets(result, rid):
    rows, reason = result
    body = f'<p>{escape(reason)}</p>' if reason else (
        '<p>Best starting lineup with each player added separately, before giving anything up. '
        'Based on available Sleeper projections, assuming timely processing and player availability. '
        'These are targets, not evaluated offers.</p>')
    for row in rows:
        label, url = player_action(row['ownership'], row['pid'], rid)
        price = row['price']
        value = f'Neutral Market {price:g}' if price is not None else 'No compatible Neutral Market price'
        slot = row['slot'].replace('SUPER_FLEX', 'Superflex').replace('_', ' ')
        body += (f'<article class="thq-pick"><div><b>{portrait(row["pid"])}{escape(row["name"])} · +{row["gain"]:.2f} pts</b>'
                 f'<small>Week {row["week"]} · {escape(slot)} · {row["before"]:.2f} → {row["after"]:.2f}</small>'
                 f'<small>{escape(row["ownership"]["label"])} · {value}</small>'
                 f'<a class="thq-action" href="{escape(url)}">{label} {escape(row["name"])}</a></div></article>')
    return f'<section class="thq-section" id="win-now-targets"><h2>Win-now targets</h2>{body}</section>'
