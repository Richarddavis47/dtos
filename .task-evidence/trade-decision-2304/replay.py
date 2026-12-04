"""Replay exact known packages with current public evidence in a disposable store."""
import asyncio
from datetime import datetime, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
import sys
from importlib.util import module_from_spec, spec_from_file_location
if os.environ.get('DTOS_REPLAY_BASELINE') == '1':
    for qualified_name in ('src.core.intelligence.pick_context', 'src.core.data_platform.pick_quotes'):
        file = Path(__file__).resolve().parent / 'baseline-source' / (qualified_name.rsplit('.', 1)[-1] + '.py')
        spec = spec_from_file_location(qualified_name, file)
        module = module_from_spec(spec)
        sys.modules[qualified_name] = module
        spec.loader.exec_module(module)

from services.standings import record_fields
from services.trade_intelligence import build_trade_workspace, evaluate_trade_request, generate_trade_workflow
from src.core.data_platform.provider_activation import (
    DYNASTYPROCESS_IDS_URL, DYNASTYPROCESS_VALUES_URL, FANTASYCALC_URL, refresh_public_market,
)
from src.core.history_context.results import standing_points
from src.core.intelligence.pick_context import publish_pick_context
from src.core.intelligence.team_strength import prepare_for_data
from src.core.projection_intelligence.service import ProjectionService
from src.core.valuation.normalization import prepare_market_normalization

root = Path("/evidence")
read = lambda name: json.loads((root / (name + '.json')).read_text())
source_files = {
    FANTASYCALC_URL: 'fantasycalc-2qb.json',
    DYNASTYPROCESS_VALUES_URL: 'dynastyprocess.csv',
    DYNASTYPROCESS_IDS_URL: 'dynastyprocess-ids.csv',
}
async def market():
    transport = httpx.MockTransport(lambda request: httpx.Response(
        200, content=(root / source_files[str(request.url)]).read_bytes()))
    async with httpx.AsyncClient(transport=transport) as client:
        result = await refresh_public_market(client)
    prepare_market_normalization(result)
    return result

league = read('sleeper-league')
nfl = read('sleeper-nfl')
week = league['settings']['leg']
native_rosters = read('sleeper-rosters')
users = {row['user_id']: row for row in read('sleeper-users')}
catalog = read('sleeper-players')
names = {}
teams = []
for roster in native_rosters:
    rid = roster['roster_id']
    member = users.get(roster['owner_id']) or {}
    names[rid] = (member.get('metadata') or {}).get('team_name') or member.get('display_name') or f'Roster {rid}'
    players = []
    for player_id in roster['players']:
        row = catalog.get(player_id) or {}
        slot = ('IR' if player_id in (roster.get('reserve') or [])
                else 'Taxi' if player_id in (roster.get('taxi') or [])
                else 'Starter' if player_id in (roster.get('starters') or []) else 'Bench')
        players.append(dict(row, id=player_id, name=row.get('full_name') or player_id, roster_slot=slot))
    teams.append(dict(roster_id=rid, team_name=names[rid], players=players,
        starters=roster.get('starters') or [], **record_fields(roster['settings']),
        points_for=standing_points(roster['settings'], 'fpts'),
        points_against=standing_points(roster['settings'], 'fpts_against')))
native_picks = read('sleeper-picks')
owners = {(int(p['season']), p['round'], p['roster_id']): p['owner_id'] for p in native_picks}
picks = []
for year in range(2027, 2030):
    for rd in range(1, league['settings']['draft_rounds'] + 1):
        for rid in sorted(names):
            owner = owners.get((year, rd, rid), rid)
            picks.append(dict(season=year, round=rd, original_roster_id=rid, original_team=names[rid],
                              current_owner_id=owner, current_owner=names[owner], is_traded=owner != rid))
data = dict(league=league, season=league['season'], nfl_state=nfl, week=week,
    scoring_settings=league['scoring_settings'], roster_positions=league['roster_positions'],
    players=catalog, teams=teams, pick_ledger=picks, drafts=read('sleeper-drafts'),
    traded_picks=native_picks, market_data=asyncio.run(market()))
publish_pick_context(data)

def trace(evaluation):
    dimensions = evaluation['dimensions']
    sides = {}
    for side in ('active', 'partner'):
        row = dimensions['strategic_fit'][side]
        sides[side] = dict(strategy=row['manager_strategy'], production=row['production_evidence'],
            reserve=row['reserve_quality'], capital=row['future_capital'],
            capital_fit=row.get('capital_strategy_fit'), package=dimensions['package_quality'][side]['assessment'],
            adjustment=evaluation['package_adjustment'][side])
    return dict(values=evaluation['values'], recommendation=evaluation['recommendation'],
                search_eligible=evaluation['generated_trade_eligible'], reasons=evaluation['reason_codes'],
                plausibility=dimensions['counterparty_plausibility']['assessment'], sides=sides)

with TemporaryDirectory() as tmp:
    reader = ProjectionService(Path(tmp) / 'projections.sqlite3')
    observed = {w: [row for row in read(f'projection-week-{w}') if row['player_id'] in catalog] for w in range(13,18)}
    reader.publish_horizon(observed, data=data, league_id=league['league_id'], season=2026, current_week=week)
    with patch('services.global_evidence.retained_global_evidence', return_value=None):
        prepare_for_data(reader, data)
    workspace = build_trade_workspace(data, 1)
    asset_data = {a.asset_id: a for pool in workspace['pools'].values() for a in pool}
    offers = [('Bijan for Burrow and exact Runaway McBride third', ['9509'], ['6770', '2029-R3-2'], 'REBUILD'),
              ('Matched control without third', ['9509'], ['6770'], 'REBUILD'),
              ('Matched control Allen with no first', ['11566'], ['4984'], 'WIN NOW'),
              ('Matched control Burrow with no fourth', ['11566'], ['6770'], 'WIN NOW')]
    for pick_id, target in (('2029-R1-1', '4984'), ('2027-R4-1', '6770'), ('2027-R4-3', '6770'), ('2027-R4-7', '6770')):
        for strategy in ('REBUILD', 'WIN NOW', 'RETOOL'):
            offers.append(('Current ownership variant, historical original pick or goal unconfirmed',
                           ['11566', pick_id], [target], strategy))
    rows = []
    parkinson = asset_data.get('6865')
    if parkinson:
        for key, asset in asset_data.items():
            if key.startswith('2028-R1-') and asset.source_roster_id == parkinson.source_roster_id:
                offers.append(('Nix for an exact 2028 first and Parkinson; audit original pick not confirmed',
                               ['11563'], [key, '6865'], 'REBUILD'))
    for label, sent, received, strategy in offers:
        assets = [asset_data[asset] for asset in sent + received]
        partner_id = assets[-1].source_roster_id
        row = dict(case=label, sent=sent, received=received, strategy=strategy,
                   assets=[dict(id=a.asset_id, label=a.label, owner=a.source_roster_id, neutral_price=a.trade_value,
                                pick_market=a.pick_market_evidence, player_market=a.market_fact) for a in assets])
        if {a.source_roster_id for a in assets[:len(sent)]} != {1} or {a.source_roster_id for a in assets[len(sent):]} != {partner_id}:
            row['boundary'] = 'Current ownership does not support the historical package.'
        else:
            result = evaluate_trade_request(data, dict(active_roster_id=1, partner_roster_id=partner_id,
                assets_sent=sent, assets_received=received, strategy=strategy), workspace=workspace, projection_reader=reader)
            row.update(trace(result['evaluation']))
        rows.append(row)
    shops = []
    if os.environ.get('DTOS_REPLAY_SHOP') == '1':
        with patch('services.trade_intelligence._trade_projection_service', return_value=reader):
            for strategy in ('REBUILD',):
                output = generate_trade_workflow(data, dict(workflow='shop', asset_id='11563', active_roster_id=1,
                    strategy=strategy))
                shops.append(dict(strategy=strategy,state=output['result_state'],count=output['count'],
                    evaluated=output['search_evidence']['full_evaluations'], markets=[dict(partner=m['counterparty_roster_id'], returns=[
                        dict(sent=r['proposal']['assets_sent'], received=r['proposal']['assets_received'],
                             type=r['search_result_type'], **trace(r['evaluation'])) for r in m['returns']
                    ]) for m in output.get('markets', [])]))
print(json.dumps(dict(scope='Retained public Sleeper and FantasyCalc snapshot replay on the build 2304 candidate. Audit-time owner settings and captured exact offers were unavailable.',
    week=week, league_format='10-team Superflex PPR lineup with native scoring. Neutral Market FantasyCalc reference is 12-team Superflex PPR.',
    source=[dict(name=p.name, sha256=file_digest(p.open('rb'),'sha256').hexdigest(),
                 captured_at=datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat())
            for p in sorted(root.iterdir()) if p.is_file() and p.name != 'replay.py' and (p.name.startswith(('fantasycalc','dynastyprocess','sleeper','projection')))],
    pick_examples={key:dict(owner=asset_data[key].source_roster_id, tier=asset_data[key].projected_range,
                            label=asset_data[key].pick_tier_label, price=asset_data[key].trade_value,
                            quote=asset_data[key].pick_market_evidence)
                   for key in ('2028-R1-1','2028-R1-10','2029-R3-2','2027-R4-1','2027-R4-3','2027-R4-7')},
    prices={key:a.trade_value for key,a in asset_data.items() if key in {'9509','11566','11563','6770','4984'}},
    packages=rows, nix_shop=shops), indent=2))
