"""Small prepared reads and pure Home composition. No discovery or factories.

The selected goal scopes the assessment cache; objective diagnostics can be reused
across goals. Each family admits its own evidence, independently of Market.
"""
from datetime import datetime, timedelta, timezone
from math import isfinite

from services.team_trade_need import prepared_need
from services.team_assessment_presentation import positional_display_rows
from src.core.intelligence import intelligence_orchestrator
from src.core.intelligence.league_clock import saved_week
from src.core.intelligence.season_calendar import ACTIVE_LEAGUE_STATES, season_calendar
from src.core.intelligence.trade_window import planning_window
from src.core.intelligence.lineup_review import lineup_format
from src.core.intelligence.roster_diagnostics import prepared_diagnostics
from src.core.intelligence.team_strength import compatible_profile
from src.ui.intelligence_presentation import manager_points
from src.ui.customer_experience import counted
from src.ui.lineup_review import lineup_changes, lineup_change_text


def first_action(team, week, review, byes, items, *, now=None, format_='manual'):
    """Choose one action from evidence already admitted for this franchise."""
    from src.core.intelligence.lineup_review import timestamp
    now = now or datetime.now(timezone.utc)
    team_url = f'/teams/{team["roster_id"]}'
    lineup = []
    if format_ != 'manual':
        review = {}
    for plan, conditional in ((review.get('fallback') or {}, True), (review, False)):
        kickoff = timestamp(plan.get('kickoff_deadline'))
        expiry = timestamp(plan.get('valid_until'))
        if (kickoff is None or not now < kickoff <= now + timedelta(hours=48)
                or expiry is None or expiry <= now or plan.get('actionable') is False):
            continue
        if conditional and plan.get('starter'):
            title = 'Have a backup ready'
            reason = f'If {plan["starter"]} can’t play in Week {week}, check the backup plan and earliest kickoff.'
            if moves := plan.get('moves'):
                slot, incoming, _ = moves[0]
                slot = 'Superflex' if slot in {'SUPER_FLEX', 'SUPERFLEX'} else slot
                move = f'{incoming} can cover {slot}.' if len(moves) == 1 else f'The linked moves start with {incoming} at {slot}.'
                reason = f'If {plan["starter"]} can’t play in Week {week}, review the backup plan. {move}'
            if plan.get('earlier_game'):
                reason += ' Waiting for final status could cost you this backup.'
        elif not conditional and plan.get('actionable'):
            title = f'Check your Week {week} lineup'
            reason = ('A starting slot is empty and an eligible player can fill it.'
                      if plan.get('empty_slots') else
                      'An optional lineup change could add projected points before kickoff.')
            if changes := plan.get('changes'):
                fills = [change for change in changes if change['out']['name'] == 'Empty slot']
                change = (fills or changes)[0]
                slot = 'Superflex' if change['slot'] in {'SUPER_FLEX', 'SUPERFLEX'} else change['slot']
                swaps = lineup_changes(plan)
                if fills:
                    reason = f"The {slot} starting slot is empty. {change['in']['name']} can fill it before kickoff."
                elif swaps and swaps[0] and _number(plan.get('gain')) and plan['gain'] > 0:
                    title = f'{counted(len(swaps[0]), "optional change")} could add {plan["gain"]:.2f} projected points'
                    reason = lineup_change_text(plan)
                elif len(changes) > 1:
                    reason = f"Review the linked Week {week} lineup changes before the first affected game."
                else:
                    reason = f"{change['in']['name']} in for {change['out']['name']} at {slot} could add projected points."
        else:
            continue
        # A certain vacancy takes priority. Otherwise protect the first
        # expiring option, with confirmed projected points breaking a tie.
        vacancy = not conditional and bool(plan.get('empty_slots'))
        display = {}
        if not conditional and len(plan.get('changes') or ()) == 1 and not vacancy:
            # Show only a verified, stand-alone swap. Never attribute a
            # multi-slot gain to the first player in the optimizer output.
            move = plan['changes'][0]
            if all(move[side].get('player_id') for side in ('out', 'in')):
                display['lineup_pair'] = [
                    dict(name=move[side]['name'], player_id=str(move[side]['player_id']))
                    for side in ('out', 'in')
                ]
        lineup.append(((not vacancy, kickoff, conditional), dict(**display,
            title=title, reason=reason, action='Review lineup', href=team_url + ('#lineup-recheck' if conditional else '#lineup-action'),
            valid_until=min(kickoff, expiry).isoformat(), verified_at=now.isoformat(), kickoff_at=kickoff.isoformat(),
        )))
    if lineup:
        return min(lineup, key=lambda candidate: candidate[0])[1]

    # Account for an earlier bye first. A confirmed vacancy takes precedence
    # over a cover plan in the same week.
    for row in sorted(byes or (), key=lambda row: (row['week'], row['state'] != 'shortfall')):
        if not row.get('bye_starters') or row['week'] < week:
            continue
        week = row['week']
        affected = {str(pid) for _, pid in row['bye_starters']}
        names = [p.get('name') or p.get('full_name') for p in team.get('players') or []
                 if str(p.get('id')) in affected]
        if len(affected) <= 2 and len(names) == len(affected) and all(names):
            situation = ' and '.join(names) + (' is on bye.' if len(names) == 1 else ' are on bye.')
        else:
            situation = f'{len(affected)} starters are on bye.' if len(affected) > 1 else 'A starter is on bye.'
        title = f'Plan for Week {week} byes'
        if row['state'] == 'shortfall' and row.get('unfilled'):
            reason = situation + ' The lineup still needs ' + ', '.join(row['unfilled']) + ' cover.'
        elif row['state'] == 'covered' and row.get('moves'):
            title = f'Set your Week {week} lineup' if format_ == 'manual' else f'Review Week {week} depth'
            reason = situation + ' Your roster has enough eligible cover.'
        elif row['state'] == 'conditional' and row.get('moves'):
            reason = situation + ' Cover depends on player availability.'
        else:
            continue
        return dict(title=title, reason=reason,
                    action='Review bye plan', href=team_url + f'#bye-week-{week}')

    # A pick review can lead a rebuild when there is no prepared offer.
    # Keep an evaluated opportunity ahead of a general inventory review.
    priorities = {'need', 'offer'}
    if not any(item['family'] == 'offer' for item in items):
        priorities.add('capital')
    for families in (priorities, {'goal'}):
        chosen = next((item for item in items if item['family'] in families), None)
        if chosen:
            if chosen['family'] == 'goal':
                return dict(title='Choose your team goal', reason='Your goal helps guide trade suggestions.',
                            action=chosen['action'], href=chosen['href'])
            from src.ui.home_trade_opportunities import brief_text
            return dict(title=brief_text(chosen['title']), reason=brief_text(chosen['reason']),
                        action=chosen['action'], href=chosen['href'])
    return None


def prepared_first_action(data, roster_id, profile, reader, items):
    if saved_week(data):
        return None
    league = data.get('league') or {}
    format_ = lineup_format(league)
    team = next((t for t in data.get('teams') or [] if t.get('roster_id') == roster_id), None)
    if team is None:
        return None
    week = data.get('week')
    review, weeks, matchup, watch = {}, None, None, None
    window, _ = planning_window(league, week)
    if window == 'future':
        items = [item for item in items if item['family'] != 'offer']
    elif window == 'open' and league['settings']['trade_deadline'] == week:
        # A configured last week is not a verified hour of acceptance.
        offers = [dict(item, reason=f"Week {week} is the trade deadline. Check the cutoff in Sleeper. " + item['reason'])
                  for item in items if item['family'] == 'offer']
        items = offers + [item for item in items if item['family'] != 'offer']
    if league.get('status') in ACTIVE_LEAGUE_STATES and type(week) is int:
        from services.playoff_readiness import playoff_week
        period = playoff_week(data, roster_id)
        rounds = season_calendar(league, nfl_state=data.get('nfl_state')).get('playoff_rounds')
        if ((period and period['week'] == week and period['state'] in {'bye', 'eliminated'})
                or (rounds and week > rounds[-1][-1])):
            return first_action(team, week, {}, [], items, format_=format_)
        from services.matchup_season import season_week_view
        from src.core.intelligence.upcoming_byes import read_upcoming_byes
        if profile:
            weeks = read_upcoming_byes(profile, league, team, players_fetched_at=data.get('players_fetched_at'))
        if data.get('season_matchups') or (profile or {}).get('lineup_review_schedule'):
            view = season_week_view(data, week, reader, review_roster_id=roster_id)
            for matchup_id, sides in view['groups'].items():
                side = next((side for side in sides if side['roster_id'] == roster_id), None)
                if side is not None:
                    review, matchup = side.get('lineup_review') or {}, matchup_id
                    watch = side.get('open_watch') if not side.get('games_finished') else None
                    break
    absence = review.get('absence') if format_ == 'manual' else None
    if absence and absence['actionable']:
        return dict(title=f'Cover a Week {week} lineup absence', reason=absence['reason'],
                    action='Review lineup', href=f'/matchups/{matchup}?week={week}',
                    kickoff_at=absence.get('kickoff_deadline'),
                    valid_until=absence['valid_until'], verified_at=absence['verified_at'])
    priority = first_action(team, week, review, weeks, items, format_=format_)
    if watch and not (priority or {}).get('valid_until'):
        return watch
    if not absence:
        return priority
    if priority:
        return {**priority, 'context': f'Week {week}: {absence["reason"]}'}
    return dict(title=f'Week {week} lineup context', reason=absence['reason'],
                action='Review matchup', href=f'/matchups/{matchup}?week={week}')


def weekly_evidence_gap(diagnostic, week):
    if not diagnostic or not diagnostic.get('evidence', {}).get('calculation_supported'):
        return None
    if diagnostic.get('unsupported_slots'):
        slots = ', '.join(diagnostic['unsupported_slots'])
        return f'Week {week}: projected starting points are incomplete at {slots}. Check My Team for the affected slots.'
    if diagnostic.get('missing_projection_ids') and diagnostic.get('optimal_points') is not None:
        return (f'Week {week}: all starting slots have a projected option. Some eligible players have no projection, '
                'so DTOS can’t confirm every backup comparison.')
    return None


def prepared_evidence(data, roster_id, strategy, *, market_compatible=False):
    context = intelligence_orchestrator.context(data, roster_id, {'strategy': strategy})
    prefix = f'snapshot:{context.snapshot_key}:'
    result = intelligence_orchestrator.cache.peek(prefix + 'result_without_trade_opportunities')
    if result is None:
        result = intelligence_orchestrator.cache.peek(prefix + 'result')
    assessment = result.team_assessment if result else None
    if assessment and (assessment.league_id != context.league_id
                       or assessment.roster_id != roster_id
                       or assessment.generation != context.evidence_generation):
        assessment = None
    diagnostics = prepared_diagnostics(data, context.projection_snapshot)
    trade_need = prepared_need(data, roster_id, diagnostics) if diagnostics else None
    from services.franchise_outlook import franchise_outlook
    outlook = franchise_outlook(data, result, strategy=strategy) if assessment is not None else None
    own = ((diagnostics or {}).get('teams') or {}).get(str(roster_id))
    return {'league_id': context.league_id, 'roster_id': roster_id,
            'weekly_gap': weekly_evidence_gap(own, data.get('week')),
            'strategy': strategy if strategy in {'WIN NOW', 'REBUILD', 'RETOOL'} else '',
            'generation': context.evidence_generation, 'assessment': assessment, 'outlook': outlook,
            'market_compatible': market_compatible,
            'trade_need': trade_need,
            'diagnostics': diagnostics, 'strength': compatible_profile(data, context.projection_snapshot),
            'week': data.get('week'), 'league_name': context.league.get('name') or 'Selected league'}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def _item(key, family, title, reason, drawback, action, href, *, issues=(), details=(), **extra):
    return dict(key=key, family=family, title=title, reason=reason, drawback=drawback,
                action=action, href=href, issues=list(issues), details=list(details), **extra)


def select_insights(facts, attention, offers):
    """Deterministic family precedence, never a new numerical team score.

    Offer order is unchanged. Related production concerns travel inside an
    eligible offer only when its evaluator reports the same supported need.
    """
    rid, goal = facts['roster_id'], facts['strategy']
    team_url = f'/teams/{rid}'
    candidates = []
    diagnostics = facts.get('diagnostics') or {}
    own = (diagnostics.get('teams') or {}).get(str(rid)) or {}
    positions = positional_display_rows(own)
    trade_need = facts.get('trade_need') or {}
    profile = facts.get('strength') or {}
    week = facts.get('week')
    horizon = f' in Week {week}' if type(week) is int else ''
    for pos, d in positions.items():
        evidence = d.get('evidence') or own.get('evidence') or {}
        if not evidence.get('calculation_supported') or d.get('conclusion_state') == 'unavailable':
            continue
        provisional = d.get('conclusion_state') != 'current'
        qualifier = 'Provisional: ' if provisional else ''
        issue = f'position:{pos}'
        starter = d.get('starter_need')
        quality = d.get('quality_depth_need')
        if quality or d.get('resilience_need') or starter:
            title = (f'A supported {pos} addition could improve the lineup' if starter else
                     f'Review {pos} replacement points' if quality else
                     f'Review {pos} backup options') + horizon
            gain = d.get('add_one_gain')
            reason = d.get('base_reason') or 'Review the prepared starting-lineup and backup comparisons.'
            if starter and _number(gain) and gain > 0:
                reason = f'A comparable {pos} adds {manager_points(gain)} projected points to your best lineup.'
            elif starter and (d.get('add_one_supported_slots') or 0) > 0:
                reason = f'A comparable {pos} fills a starting slot with no supported projection.'
            elif quality and not starter:
                reason = f'Your projected {pos} replacements trail comparable backups in this league.'
            elif not starter:
                reason = f'Testing a {pos} starter absence leaves a starting slot without projected cover.'
            drawback = ('This is a current production gap, not evidence to buy an aging starter under REBUILD.'
                        if goal == 'REBUILD' else
                        'An upgrade has a Market and capital cost; this is not an endorsed trade.')
            handoff = not provisional and trade_need.get('position') == pos
            candidates.append(_item(issue, 'need', qualifier + title, reason, drawback,
                f'Explore {pos} trades' if handoff else 'Review replacement depth',
                trade_need['href'] if handoff else team_url + '#positional-depth', issues=[issue],
                priority=0 if handoff else 1 if starter and not provisional else 2 if not provisional else 3,
                details=[*own.get('limitations', []), *evidence.get('limitations', [])]))
        elif d.get('disjoint_reserve_ids') and any(_number(v) for v in d.get('observed_replacement_points') or []):
            # Useful reserve evidence is not permission to sell; use supported
            # removal scenarios, never headcount or an invented injury model.
            points = manager_points(min(v for v in d['observed_replacement_points'] if _number(v)))
            candidates.append(_item(issue, 'depth', qualifier + f'Review {pos} replacement points',
                f'If a {pos} starter is unavailable, the supported backups offer at least {points} projected replacement points under {facts["league_name"]} scoring in week {facts["week"]}.',
                'Having useful backups does not mean they are safe to trade. These scenarios do not cover simultaneous absences.',
                'Review removal costs', team_url + '#positional-depth', issues=[issue],
                details=own.get('limitations', [])))
    for pos, scoped in (own.get('presentation_positions') or {}).items():
        if (not scoped.get('starter_need') or not scoped.get('comparisons_supported')
                or scoped.get('conclusion_state') not in {'current', 'provisional'}
                or any(item['key'] == f'position:{pos}' for item in candidates)):
            continue
        qualifier = 'Provisional: ' if scoped['conclusion_state'] == 'provisional' else ''
        candidates.append(_item(f'position:{pos}', 'need', f'{qualifier}Review Week {facts["week"]} {pos}',
            f'A supported {pos} reference improves the projected lineup under your league rules.',
            'This is a weekly comparison. Review replacement evidence and the costs before changing your roster.',
            'Review positional depth', team_url + '#positional-depth', issues=[f'position:{pos}'], priority=3,
            details=[scoped['reason'], scoped['limitation'], *scoped.get('source_limitations', [])]))
    assessment = facts.get('assessment')
    capital = assessment.team.future_capital_evidence if assessment else {}
    capital_action = (facts.get('outlook') or {}).get('capital_action')
    if capital_action:
        capital_action = dict(capital_action)
        # Refresh display names only for exact records already admitted by the
        # independent inventory formatter. Pricing rows cannot add ownership.
        if (capital and capital.get('league_id') == facts['league_id']
                and capital.get('roster_id') == rid and capital.get('generation') == facts['generation']):
            labels = []
            for row in capital.get('picks', ()):
                pick = row.get('identity') or {}
                year, rnd = pick.get('year', pick.get('season')), pick.get('round')
                original, owner = pick.get('original_roster_id'), pick.get('current_owner_id')
                identity = f'{year} round {rnd} · original {original} · owner {owner}'
                if identity in capital_action.get('details', ()):
                    round_label = 'first' if rnd == 1 else f'round {rnd}'
                    labels.append(f"Recorded {year} {round_label} · {pick.get('original_team') or f'original franchise {original}'} · owned by your team")
            capital_action['reason'] = facts['outlook']['future'] + (' ' + '; '.join(labels[:2]) + '.' if labels else '')
        if not facts.get('market_compatible'):
            capital_action['drawback'] = 'Current pick pricing is unconfirmed. ' + capital_action['drawback']
        candidates.append(_item('capital', 'capital', **capital_action, issues=['capital']))
    elif not facts.get('outlook'):
        if (capital and capital.get('league_id') == facts['league_id']
                and capital.get('roster_id') == rid and capital.get('generation') == facts['generation']):
            picks = [p['identity'] for p in capital.get('picks', ())]
            firsts = [p for p in picks if p.get('round') == 1]
            if firsts:
                identities = [f"{p.get('year', p.get('season'))} first · {p.get('original_team') or 'Original franchise ' + str(p.get('original_roster_id'))} (original {p.get('original_roster_id')}) · owner {p.get('current_owner_id')}" for p in firsts]
                labels = [f"{p.get('year', p.get('season'))} first · {p.get('original_team') or 'original team name unavailable (see exact identity below)'} · owned by your team" for p in firsts]
                pricing = (f"Prepared assessment pricing covers {capital.get('priced_pick_count', 0)}/{len(picks)} owned picks. "
                           if facts.get('market_compatible') else 'Current pick pricing is unconfirmed; ownership inventory remains usable. ')
                candidates.append(_item('capital', 'capital', f'{len(firsts)} owned future first-round ' + ('pick' if len(firsts) == 1 else 'picks'),
                    '; '.join(labels[:2]) + (f'; {len(labels)-2} more exact firsts in Supporting evidence.' if len(labels)>2 else ''),
                    pricing + 'Unknown ranges are not guaranteed early picks; capital does not establish future success.',
                    'Review exact draft capital', team_url + '#draft-capital', issues=['capital'], details=identities))
    for event in attention:
        if not event.get('qualifies'):
            continue
        capital_item = next((c for c in candidates if c['family'] == 'capital'), None)
        if event.get('kind') == 'change_event' and capital_item is not None:
            capital_item['reason'] += ' ' + event['why']
            capital_item['details'].append(str(event.get('reference') or ''))
            continue
        candidates.append(_item(event['identity'], 'attention', event['title'], event['why'],
            event.get('confidence') or 'Coverage is not an outcome forecast.', 'Review evidence', event['href'],
            issues=['lineup_coverage'] if event.get('family') == 'team_lineup' else ['capital'],
            details=[str(event.get('reference') or ''), *map(str, event.get('related_weeks') or [])]))
    trade_items = []
    for offer in offers:
        e = offer.get('evaluation') or {}
        if (offer.get('exploration') or not e.get('generated_trade_eligible')
                or e.get('recommendation') not in {'SMASH ACCEPT', 'WORTH PURSUING'}
                or (e.get('market_evidence') or {}).get('availability') != 'full'
                or not offer.get('home_offer')
                or offer.get('home_assessment_strategy') != goal):
            continue
        reason = e.get('why_you_would_do_it') or e.get('dominant_reason')
        drawback = e.get('major_drawback') or '; '.join(e.get('major_risks') or e.get('major_limitations') or [])
        if not reason or not drawback:
            continue
        item = _item('offer:' + offer['home_offer'], 'offer', 'Consider this prepared trade', reason, drawback,
            'Explore / Edit · preview', f'/trades/create?front_office={rid}&home_offer={offer["home_offer"]}',
            offer=offer, roster_id=rid)
        # Only merge an evaluated, explicit need, not a guessed asset position.
        package = ((e.get('dimensions') or {}).get('roster_diagnostics') or {}).get('sides', {}).get('active', {})
        improvements = set()
        for pos, change in (package.get('positions') or {}).items():
            pre, post = change.get('pre') or {}, change.get('post') or {}
            if not all((d.get('evidence') or {}).get('calculation_supported') for d in (pre, post)):
                continue
            if any(pre.get(flag) and not post.get(flag) for flag in ('starter_need','resilience_need','quality_depth_need')):
                improvements.add(pos)
        for need in list(candidates):
            if need['family'] == 'need' and need['key'].split(':')[-1] in improvements:
                item['reason'] += ' ' + need['reason']
                item['drawback'] += ' ' + need['drawback']
                item['issues'] += need['issues']
                candidates.remove(need)
        trade_items.append(item)
    if not goal:
        candidates.append(_item('goal', 'goal', 'Choose a goal for strategic guidance',
            'DTOS cannot determine whether to contend, retool or rebuild from the available evidence. Choose your goal to guide trade suggestions.',
            'Market prices and projected starting-lineup points remain unchanged when you choose a goal.',
            'Choose your goal', team_url + '#my-team-strategy'))
    if assessment is None and not diagnostics and not profile:
        candidates.append(_item('preparation', 'preparation', 'Your roster analysis is not ready',
            'This week’s lineup and depth analysis is not ready for your league and selected goal. Open My Team to review what is available.',
            'Missing preparation is not evidence of roster weakness or a lack of opportunities. Opening My Team does not start a trade search or change your goal.',
            'Open My Team', team_url))
    precedence = {'WIN NOW': ['need', 'offer', 'attention', 'depth', 'capital', 'preparation'],
                  'REBUILD': ['capital', 'offer', 'attention', 'need', 'depth', 'preparation'],
                  'RETOOL': ['need', 'offer', 'depth', 'capital', 'attention', 'preparation'],
                  '': ['attention', 'goal', 'need', 'capital', 'depth', 'offer', 'preparation']}[goal]
    ordered = sorted(candidates + trade_items, key=lambda i: (precedence.index(i['family']), i.get('priority', 0)))
    selected, seen, concerns = [], set(), set()
    for item in ordered:
        if item['key'] in seen or (item['issues'] and set(item['issues']).issubset(concerns)):
            continue
        seen.add(item['key'])
        concerns.update(item['issues'])
        selected.append(item)
        if len(selected) == 4:
            break
    return selected
