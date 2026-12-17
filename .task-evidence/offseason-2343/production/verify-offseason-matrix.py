"""Matched prepared-league controls with independently specified expectations."""
from copy import deepcopy
import json
from pathlib import Path
from subprocess import check_output
from unittest.mock import patch

from services import offseason_plan as plan
from tests.test_offseason_plan import assessment, context, exact, model, portfolio, prepared

ROOT = Path(__file__).resolve().parent
source = json.loads((ROOT / 'source.json').read_text())
commit, tree = check_output(['git', '-C', '/workspace/dtos', 'rev-parse', 'HEAD', 'HEAD^{tree}'], text=True).split()
assert (commit, tree) == (source['candidate'], source['tree'])
controls = []


def observe(name, expected, actual, basis):
    assert actual == expected, (name, expected, actual)
    controls.append(dict(case=name, expected=expected, actual=actual, basis=basis, status='PASS'))


data = prepared()
ctx = context(data, assessment(window='Elite Contender', starters=('1a',)))
data['league']['roster_positions'] = ['QB', 'BN']
observe('Contender with one eligible QB', 'Compete while preparing a replacement', model(data, ctx)['direction'],
        'Removing the only QB leaves one required QB seat empty')
spare = data['teams'][0]['players'][3]
spare['position'] = 'QB'
data['players']['1d'].update(position='QB', fantasy_positions=['QB'], birth_date='2004-04-01')
observe('Contender adds a young eligible backup', 'Consider a championship push', model(data, ctx)['direction'],
        'One distinct legal backup fills the single tested QB seat')
ctx['goal'] = 'REBUILD'
observe('Owner Rebuild stays independent of selected direction', ['REBUILD', 'WIN NOW'],
        [ctx['goal'], model(data, ctx)['goal']], 'Independent fields in the same unchanged roster')
for class_, direction in [('Rebuilding', 'Build for future seasons'), ('Re-tooling', 'Consider a short retool')]:
    ctx['assessment'][1] = assessment(window=class_)
    observe(class_, direction, model(data, ctx)['direction'], 'Existing Competitive Window classification')

data = prepared()
ctx = context(data)
data['league']['status'] = 'post_season'
data['league']['settings']['last_scored_leg'] = 13
ctx['week'] = data['week'] = 14
with patch.object(plan, 'playoff_week', return_value={'state':'confirmed','week':14,'href':'/matchups?week=14'}):
    live = model(data, ctx)
    observe('Confirmed playoff work first', 'task:playoff', live['priorities'][0]['key'], 'Verified prepared playoff advancement')
    data['league']['settings']['best_ball'] = 1
    observe('Best ball playoff action', 'View the matchup', model(data, ctx)['priorities'][0]['action'],
            'Automatic best-ball lineup stays separate from manual lineup management')
observe('Closed trade after Week 13', ['future', 0], [live['window'][0], sum(r['trade'] is not None for r in live['targets'])],
        'Published last scored leg meets official deadline. Future-only target has no live Trade For action')
with patch.object(plan, 'playoff_week', return_value={'state':'eliminated','week':14}):
    observe('Verified elimination', 'eliminated', model(data, ctx)['phase'][0], 'Championship bracket records')
with patch.object(plan, 'playoff_week', return_value=None):
    observe('Unconfirmed postseason', 'postseason', model(data, ctx)['phase'][0], 'No eligible prepared advancement record')
    data['league']['status'] = 'complete'
    observe('Historical season complete', 'offseason', model(data, ctx)['phase'][0], 'Completed season with no observed separate draft')
    data['league']['status'] = 'pre_draft'
    observe('Established draft not started', 'pre_draft', model(data, ctx, rookie={'status':'pre_draft'})['phase'][0],
            'Published rookie draft status')
    rookie = {'status':'drafting','picks':[{'player_id':'new','roster_id':1}], 'progress':True}
    observe('Draft in progress plus pending assignment', ['draft', 1],
            [model(data,ctx,rookie=rookie)['phase'][0],model(data,ctx,rookie=rookie)['capacity']['draft_pending']],
            'One confirmed new rookie has no published active roster assignment')
    rookie['status'] = 'complete'
    active = model(data, ctx, rookie=rookie)
    observe('Draft complete retains conditional roster space', ['post_draft', 1],
            [active['phase'][0],active['capacity']['draft_pending']], 'Same published roster and distinct completed draft phase')
    observe('No draft record does not imply zero pending additions', None, model(data,ctx)['capacity']['draft_pending'],
            'Recorded selection evidence unavailable')

for size, best, scoring in ((10,False,{'rec':1}),(12,False,{'rec':1}),(10,True,{'rec':1}),(12,False,{'rec':1,'bonus_rec_te':0.5})):
    league = prepared(size,best=best)
    league['league']['scoring_settings'] = scoring
    settings = league['league']['settings']
    ctx = context(league)
    title = f"{size}-team {'best ball' if best else 'TE premium' if 'bonus_rec_te' in scoring else '1-QB' if size == 12 else 'Superflex'}"
    saved = deepcopy(league)
    first = model(league,ctx)
    after = model(league,ctx,choices={'player:1d':{'state':'protect'}})
    observe(title + ' role and price preservation', [('Review' if best else 'Shop'), 'Protect', 60, 60, 0, None],
            [next(p['label'] for p in first['players'] if p['pid']=='1d'),next(p['label'] for p in after['players'] if p['pid']=='1d'),
             next(p['value'] for p in first['players'] if p['pid']=='1d'), next(p['value'] for p in after['players'] if p['pid']=='1d'),
             *[x['value'] for x in first['targets']]], 'Independent reserve market 60. Peer QB quotes are a real zero and one missing. Fixture roster is unchanged.')
    assert league==saved
    active_before = len([p for p in ctx['team']['players'] if p['roster_slot'] in ('Starter','Bench')])
    slots_before = len([p for p in league['league']['roster_positions'] if p not in ('IR','TAXI')])
    observe(title + ' active space', slots_before-active_before, first['capacity']['room'], 'Count required positions and bench, exclude documented reserve and taxi players')

league = prepared(12)
ctx = context(league)
league['league']['roster_positions'] = ['QB']
base = model(league,ctx)
over = base['priorities'][0]
saved = {over['key']:{'state':'dismissed','condition':over['condition']}}
observe('Shallow active roster', -1,base['capacity']['room'],'Two actual active players, one slot')
observe('Preserve a dismissal', 'dismissed',model(league,ctx,choices=saved)['priorities'][0]['state'],'Same unresolved scope and condition')
league['league']['roster_positions'] += ['BN'] * 30
resolved = next(p for p in model(league,ctx,choices=saved)['priorities'] if p['key']==over['key'])
observe('Deep active roster resolves the concern', 'resolved', resolved['state'], '31 active slots and two active players')
league['league']['roster_positions'] = ['IR']
observe('Changed shortage returns despite prior dismissal', 'recommended', model(league,ctx,choices=saved)['priorities'][0]['state'],
        'The same task now has a new condition, with two players over the configured active limit')
completed = {over['key']:{'state':'done','condition':over['condition']}}
observe('Changed shortage reopens a completed priority', 'reopened', model(league,ctx,choices=completed)['priorities'][0]['state'],
        'The earlier shortage was recorded as completed, while the current shortage is materially different')

league = prepared()
ctx = context(league)
rounds = [exact(2027, 4, 1, 0), exact(2027, 4, 7, 17), exact(2028, 4, 1, 21)]
inventory = {'before':[r['key'] for r in rounds], 'seasons':[2027,2028], 'complete':True}
with patch.object(plan,'inventory_baseline',return_value=inventory),patch.object(plan,'future_pick_inventory',return_value=inventory):
    before = model(league,ctx,picks=rounds)
    observe('Two complete classes without a first', True, 'task:first' in {p['key'] for p in before['priorities']}, 'Three exact picks, all fourth-rounders')
    first = exact(2027,1,2,250)
    rounds.append(first)
    inventory['before'].append(first['key'])
    after = model(league,ctx,picks=rounds,choices={'pick:2027:1:2':{'state':'protect'}})
    observe('Acquired exact first updates flexibility', ['Protect', False, 4],
            [after['draft'][-1]['label'], 'task:first' in {p['key'] for p in after['priorities']},len(after['draft'])],
            'Round-one 2027 exact original franchise 2, plus three distinct fourths')
    observe('Spending only first explains both years', True, 'either of the next two' in after['draft'][-1]['cost'],
            'After surrendering the only first, remaining 2027 and 2028 rounds are both fourths')
    inventory['complete'] = False
    partial = model(league,ctx,picks=rounds)
    observe('Partial draft ledger cannot claim complete opportunity cost', False,
            'either of the next two' in partial['draft'][-1]['cost'], 'Unknown total exact pick ownership')

league = prepared()
ctx = context(league)
initial_portfolio = portfolio()
target = next(row for row in initial_portfolio['assets'] if row['pid']=='2a')
observe('Independently matched cost input', 0, target['value'], 'Verified zero fixture quote')
revised = deepcopy(initial_portfolio)
next(t for t in revised['assets'] if t['pid']=='2a')['value'] = 33
roll = plan.build(league,ctx,ctx['assessment'][1],[],revised,{'status':None},None,{})
observe('New Market evidence updates displayed quote', 33, next(t['value'] for t in roll['targets'] if t['pid']=='2a'),
        'Exactly one confirmed compatible quote changed from 0 to 33')
league['teams'][0]['players'].append(league['teams'][1]['players'][0])
observe('Conflicting ownership suppresses exact target link', None,
        plan.scenario_focus(league,1,{'offseason_player':'2a','offseason_side':'receive','offseason_partner':'2'}),
        'Same player assigned to two franchise rosters')

(ROOT/'offseason-matrix-original.json').write_text(json.dumps(dict(source=source,controls=controls,
               restrictions='Disposable prepared inputs and independent arithmetic. No provider calls or signed-in production action.'),indent=2)+'\n')
print(f'{len(controls)} matched Offseason Plan fixture controls passed.')
