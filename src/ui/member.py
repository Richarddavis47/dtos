"""Read-only account context. No Market preparation, synchronization or provider lookup."""
from html import escape

from services.personal_rankings import METHOD_LABELS, valuation_method
from src.core.accounts.personal_store import load_personal
from src.core.team_identity import membership_state
from src.ui.club import WORDMARK, crest
from src.ui.customer_experience import readable_time


def account_steps(title):
    steps = ('Create account', 'Connect Sleeper', 'Your leagues')
    brand = f'<div class="account-brand">{WORDMARK}</div>'
    if title not in steps:
        return brand
    names = ('Account', 'Sleeper', 'League')
    return brand + '<ol class="setup">' + ''.join(
        f'<li{" aria-current=\"step\"" if step == title else ""}>{i + 1} · {names[i]}</li>'
        for i, step in enumerate(steps)) + '</ol>'


def league_caption(member, manager):
    state = membership_state(member, manager)
    data = state.get('data') or {}
    league = data.get('league') or {}
    settings = league.get('settings') or {}
    parts = []
    if member.season:
        parts.append(str(member.season))
    if settings.get('best_ball') == 1:
        parts.append('Best Ball')
    if 'SUPER_FLEX' in (league.get('roster_positions') or data.get('roster_positions') or []):
        parts.append('Superflex')
    if state.get('last_sync'):
        parts.append('Last update · ' + readable_time(state['last_sync']))
    elif not data:
        parts.append('Update time not loaded')
    return escape(' · '.join(parts))


def account_card(context, team_name, manager, store):
    m = context.membership
    team = team_name or 'Team name not recorded'
    try:
        saved = load_personal(store, context.account_id, m.league_id, m.roster_id)
        pricing = ('Custom' if saved.get('mode') == 'custom' else 'Neutral') + ' · ' + METHOD_LABELS[valuation_method(saved)] if saved else 'No saved personal order'
    except ValueError:
        pricing = 'Review personal price coverage'
    goal = getattr(context, 'franchise_goal', None) or 'Review goal'
    return f"""
<section class="card member">
<div class="member-id">{crest(team)}<div><small>Active league: {escape(m.league_name or m.league_id)}</small>
<h2>Your team: <b>{escape(team)}</b></h2><span class="muted">{league_caption(m, manager)}</span></div></div>
<div class="account-actions"><a class="btn ds-action primary" data-dtos-action="primary" data-action-id="open-front-office" href="/">Open DTOS</a>
<a href="/account/leagues">Your leagues</a></div></section>
<section class="card"><h2>{escape(context.display_name)}</h2>
<p>Sleeper username: <b>{escape(context.sleeper_username or 'Connected account')}</b>
<br><small class="muted">DTOS hasn’t verified account ownership</small></p>
<nav class="member-links" aria-label="My DTOS">
<a href="/account/my-dtos">Custom Rankings <small>{escape(pricing)}</small></a>
<a href="/front-offices">Franchise strategy <small>{escape(goal)}</small></a>
<a href="/settings">League settings</a><a href="/settings?view=sync#sync-status">Sync status</a>
</nav></section>
<form class="signout" method="post" action="/account/logout"><input type="hidden" name="csrf_token" value="{escape(context.csrf_token)}"><button class="btn" type="submit">Log out</button></form>
"""
