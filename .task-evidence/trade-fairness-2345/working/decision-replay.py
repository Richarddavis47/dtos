from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
from services.trade_calculator import balance_trade_market
from services.trade_intelligence import evaluate_trade_request, generate_trade_workflow
from tests.test_trade_package_adjustment import TradePackageAdjustmentTests, PICK
from tests.test_trade_calculator import CalculatorTests
from src.core.trade_intelligence.models import TradeProposal

@contextmanager
def initialize(cls):
    fixture = cls()
    fixture.setUp()
    try:
        yield fixture
    finally:
        fixture.doCleanups()


def facts(evaluation):
    return {**{k: evaluation.get(k) for k in ('market_evidence', 'values', 'package_adjustment',
                                             'generated_trade_eligible', 'recommendation', 'reason_codes', 'legal')},
            'decision': {k: evaluation['decision_context'].get(k) for k in ('final_decision', 'package_fairness', 'verdict_change', 'strategy')},
            'trade_week': {side: evaluation['lineup_impact'][side]['delta'] for side in ('active','partner')},
            'loop': {side: {k: p[k] for k in ('manager_strategy','production_evidence','capital_strategy_fit') if k in p}
                     for side,p in evaluation['dimensions']['strategic_fit'].items() if isinstance(p,dict)},
            'plausibility': evaluation['dimensions']['counterparty_plausibility']}

cases = {}
with initialize(TradePackageAdjustmentTests) as fixture:
    for name, sent, received in [('A-original', ['nix', 'young', PICK], ['burrow', 'skattebo']),
        ('A-extra-RB', ['nix', 'young', PICK, 'active-rb'], ['burrow', 'skattebo']),
        ('A-Burrow-only', ['nix', 'young', PICK], ['burrow'])]:
        cases[name] = facts(fixture.evaluate(sent, received))
    search = fixture.search()
    cases['A-discovery-admission'] = {'count':search['count'], 'full_evaluations':search['search_evidence']['full_evaluations'],
                                     'evaluated_package': search['near_misses'][0]['proposal']}
    with patch('services.trade_intelligence._trade_projection_service', return_value=fixture.projections):
        balance = balance_trade_market(fixture.data, dict(active_roster_id=1, partner_roster_id=2, strategy='WIN NOW',
            required_incoming_asset='burrow', assets_sent=['nix','young'], assets_received=['burrow','skattebo']))
    def outcome(rows):
        return [{'proposal': r['proposal'], 'difference': r['balance_adjustment']['suggested']['difference'],
                 'qualified': r['evaluation']['generated_trade_eligible'], 'blocker': r.get('blocker_type')}
                for r in rows]
    cases['A-balance-add-exact-third'] = {key: outcome(balance[key]) for key in ('results','near_misses','other_trade_ideas')}
    fixture.data['teams'][1]['strategy'] = 'REBUILD'
    cases['A-supported-partner-rebuild'] = facts(fixture.evaluate())
    del fixture.data['teams'][1]['strategy']
    for pid, amount in [('nix', 450), ('young', 497), ('burrow', 746), ('skattebo', 358)]:
        fixture.change_player(pid, value=amount)
    fixture.publish()
    quote=fixture.data['market_data']['pick_quotes']['FantasyCalc'][0]
    quote['value']=207*12
    quote['normalization_reference'].update(raw_value=float(207*12),normalized_value=207)
    cases['A-later-audit-prices'] = facts(fixture.evaluate())
with initialize(TradePackageAdjustmentTests) as fixture:
    replacements = {'active-rb':('Bijan Robinson','RB',829,21,21),'active-qb':('Kirk Cousins','QB',317,8,8),
                    'burrow':('Joe Burrow','QB',745,30,27),'partner-qb':('Josh Allen','QB',858,33,28)}
    fixture.players.update(replacements)
    for team in fixture.data['teams']:
        for asset in team['players']:
            if asset['id'] in replacements:
                asset.update(name=replacements[asset['id']][0],full_name=replacements[asset['id']][0])
                fixture.data['players'][asset['id']].update(name=asset['name'],full_name=asset['name'])
    replacement={'id':'fixture-replacement','name':'Replacement RB','full_name':'Replacement RB',
                 'position':'RB','status':'Active','roster_slot':'Bench'}
    fixture.data['players'][replacement['id']]=replacement.copy()
    fixture.data['teams'][0]['players'].append(replacement.copy())
    fixture.players[replacement['id']]=('Replacement RB','RB',100,18,18)
    pick='2029-R3-2'
    fixture.data['teams'][1]['picks_owned']=[{'year':2029,'round':3,'original_roster_id':2,'current_owner_id':2}]
    fixture.publish()
    quote=fixture.data['market_data']['pick_quotes']['FantasyCalc'][0]
    quote.update(year=2029,value=2400)
    quote['normalization_reference'].update(raw_value=2400.,normalized_value=200)
    for strategy in ('WIN NOW','RETOOL','REBUILD',None):
        for name, sent, received in [('B',['active-rb'],['burrow']),('B-third',['active-rb'],['burrow',pick]),
                                     ('C',['active-rb'],['partner-qb']),('D',['active-qb'],['partner-qb'])]:
            out=evaluate_trade_request(fixture.data,dict(active_roster_id=1,partner_roster_id=2,strategy=strategy,
                                       assets_sent=sent,assets_received=received),projection_reader=fixture.projections)
            cases[f'{name}-{strategy}']=facts(out['evaluation'])
    fixture.data['league']['roster_positions']=['QB','RB','BN','BN','BN','BN']
    fixture.data['league'].update(status='in_season')
    fixture.data['league']['settings'].update(best_ball=0, disable_trades=0, trade_deadline=13, trade_review_days=0)
    fixture.publish()
    cases['C-conventional-1QB'] = facts(fixture.evaluate(['active-rb'], ['partner-qb']))
    def pinned_premium_exchange(active, partner, outgoing, incoming, **options):
        sent=next(a for a in outgoing if a.asset_id=='active-rb')
        received=next(a for a in incoming if a.asset_id=='partner-qb')
        return (TradeProposal(active,partner,(sent,),(received,),'one-for-one'),)
    with patch('services.trade_intelligence._trade_projection_service', return_value=fixture.projections), \
        patch('services.trade_intelligence.generate_proposals', side_effect=pinned_premium_exchange):
        search=generate_trade_workflow(fixture.data, dict(workflow='trade_for', asset_id='partner-qb',
                                                        active_roster_id=1, strategy='WIN NOW'))
    cases['C-open-discovery-admission']={'full_evaluations':search['search_evidence']['full_evaluations'],
        'results':[r['proposal'] for r in search['results']], 'qualifications':[r['evaluation']['generated_trade_eligible'] for r in search['results']]}
with initialize(CalculatorTests) as fixture:
    cases['balance-standard'] = {
        name: [{"proposal":row['proposal'],"verdict":row['evaluation']['decision_context']['final_decision'],
                "market":row['balance_adjustment'],"package":row['evaluation']['package_adjustment']}
               for row in rows] for name,rows in fixture.balance().items()
        if name in ('results','near_misses','other_trade_ideas')}
with initialize(TradePackageAdjustmentTests) as fixture:
    fixture.change_player('nix', value=450)
    fixture.change_player('young', value=497)
    fixture.change_player('burrow', value=746)
    fixture.change_player('skattebo', value=358)
    fixture.publish()
    quote=fixture.data['market_data']['pick_quotes']['FantasyCalc'][0]
    quote.update(value=2484)
    quote['normalization_reference'].update(raw_value=2484.,normalized_value=207)
    with patch('services.trade_intelligence._trade_projection_service',return_value=fixture.projections):
        out=balance_trade_market(fixture.data,dict(active_roster_id=1,partner_roster_id=2,strategy='WIN NOW',
                        required_incoming_asset='burrow',assets_sent=['nix','young',PICK],assets_received=['burrow','skattebo']))
    cases['balance-A']={k:out[k] for k in ('state','count','search_evidence','results','near_misses','other_trade_ideas')}
source=dict(head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),observed=datetime.now(timezone.utc).isoformat(),
            scope='Controlled canonical price and Sleeper-shaped projection replay. Names and documented audit prices are inputs, other roster facts are synthetic.',cases=cases)
Path(sys.argv[1]).write_text(json.dumps(source,indent=2)+'\n')
