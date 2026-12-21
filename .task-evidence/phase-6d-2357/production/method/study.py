"""Disposable acceptance observations, isolated runtime, no remote writes."""
import os, re, time, json, gc, subprocess, secrets, tempfile, unittest, statistics, psutil
from pathlib import Path
from itertools import permutations
from urllib.parse import urlsplit
from unittest.mock import patch
from datetime import datetime,timezone
from time import perf_counter
from collections import Counter
from contextlib import contextmanager
import httpx
out=Path(os.getenv('DTOS_PHASE5_OUTPUT','/output'))
temp=Path(tempfile.mkdtemp())
for k,n in {'CACHE':'cache.json','PROJECTION_DB':'projections.sqlite3','METADATA_DB':'metadata.sqlite3','INTELLIGENCE_CHECKPOINT':'intelligence.sqlite3','FOIS_DB':'fois.sqlite3','HISTORY_DB':'retired.sqlite3','ACCOUNT_DB':'accounts.sqlite3'}.items():os.environ['DTOS_'+k+'_FILE']=str(temp/n)
os.environ.update(DTOS_DURABLE_HISTORY_REQUIRED='0',SLEEPER_BASE_URL='http://127.0.0.1:9/v1',DTOS_FIXTURE_ROOT=str(temp),DTOS_HISTORY_STORAGE_ROOT=str(temp),DTOS_SLEEPER_SEASON_CACHE_ROOT=str(temp/'seasons'))
import sys,logging
from copy import deepcopy
from services.trade_intelligence import generate_trade_workflow,evaluate_trade_request,build_trade_workspace
from src.core.projection_intelligence.service import ProjectionService
from src.core.intelligence.team_strength import prepare_for_data
from src.core.intelligence.trade_window import trade_deadline_passed
logging.disable(logging.WARNING)
root=Path('/scratch')
def get(n):return json.loads((root/n).read_text())
def store(n,a):(Path.cwd()/n).write_text(json.dumps(a,default=str))
def load(i):
 lg=get(f'{i}league'); orig=lg['settings']
 assert trade_deadline_passed(lg,15)
 # Isolated counterfactual: Deadline week, current roster and prices on a frozen schedule. No change to live systems.
 league=dict(league_id=f'offline-{i}',name=f'Format {i}',season='2026',status='in_season',sport='nfl',roster_positions=lg['roster_positions'],scoring_settings=lg['scoring_settings'],total_rosters=lg['total_rosters'],settings={**orig,'leg':orig['trade_deadline'],'last_scored_leg':orig['trade_deadline']-1})
 teams=[];players={};ledger=[]
 db=get('players')
 for r in get(f'{i}rosters'):
  rid=r['roster_id'];rows=[];s=r['settings'];starter=r['starters'] or []
  for k in r['players']:
   p=db[k]; players[k]=p
   st=starter.index(k) if k in starter else None
   slot='Starter' if st!=None else 'IR' if k in (r.get('reserve') or []) else 'Taxi' if k in (r.get('taxi') or []) else 'Bench'
   rows.append(dict(id=k,name=p['full_name'] if p.get('full_name') else k,position=p['position'],age=p.get('age'),team=p.get('team'),roster_slot=slot,starter=st!=None,starter_index=st,starter_slot=league['roster_positions'][st] if st!=None else None,status=p.get('status'),injury_status=p.get('injury_status'),fantasy_positions=p.get('fantasy_positions')))
  def val(k):return s[k]+s.get(k+'_decimal',0)/100 if k in s else None
  teams.append(dict(roster_id=rid,team_name=f'Club {rid}',owner=f'Manager {rid}',players=rows,picks_owned=[],wins=s.get('wins'),losses=s.get('losses'),ties=s.get('ties'),points_for=val('fpts'),points_against=val('fpts_against'),max_points=val('ppts'),value_membership_verified=True,sleeper_membership_verified=True))
 teams.sort(key=lambda t:t['roster_id'])
 assert [t['roster_id'] for t in teams]==list(range(1,len(teams)+1))
 moved=get(f'{i}picks')
 for t in teams:
  rid=t['roster_id']
  for y in range(2027,2030):
   for rd in range(1,orig['draft_rounds']+1):
    who={row['owner_id'] for row in moved if row['round']==rd and row['roster_id']==rid and int(row['season'])==y}
    assert len(who)<=1
    owner=next(iter(who),rid)
    pick=dict(season=y,round=rd,original_team=t['team_name'],original_roster_id=rid,current_owner_id=owner)
    teams[owner-1]['picks_owned'].append(pick);ledger.append(pick)
 data=dict(week=orig['trade_deadline'],league=league,players=players,teams=teams,market_data=get('market'),pick_ledger=ledger,traded_picks=moved,transactions=[])
 from src.core.valuation.normalization import prepare_market_normalization
 from src.core.intelligence.pick_context import publish_pick_context
 data.update(scoring_settings=lg['scoring_settings'],roster_positions=lg['roster_positions'],league_settings=league['settings'],season=2026)
 prepare_market_normalization(data['market_data'])
 # Freeze actual published standings and tier context independently of hypothetical timing.
 real=dict(data,league=dict(league,settings=orig),week=15)
 publish_pick_context(real)
 data['pick_ledger']=real['pick_ledger']
 return data
def prepare(i,d):
 pub=ProjectionService(temp/f'p{i}.sqlite3')
 raw={w:[r for r in get(f'proj{w}') if r['player_id'] in d['players']] for w in range(d['week'],19)}
 pub.publish_horizon(raw,data=d,league_id=f'offline-{i}',season=2026,current_week=d['week'])
 with patch('services.global_evidence.retained_global_evidence',return_value=None):prepare_for_data(pub,d)
 return pub
def trial(i):
 d=load(i);pub=prepare(i,d)
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
  t=time.time();ws=build_trade_workspace(d,1);print('ws',ws.keys(),round(time.time()-t,3),ws['competitive_windows'].get('1'),flush=True)
  print([(p.asset_id,p.trade_value,p.position) for p in ws['pools'][1]][:5],flush=True)
  target=max((p for p in ws['pools'][2] if p.kind=='player'),key=lambda p:p.trade_value or -1)
  for mode in ['trade_for','recommended','shop']:
   t=time.time()
   s=generate_trade_workflow(d,dict(workflow=mode,active_roster_id=1,asset_id=target.asset_id if mode=='trade_for' else ws['pools'][1][0].asset_id if mode=='shop' else None,strategy='WIN NOW'))
   store('trial'+mode,s)
   print(mode,s.get('count'),s.get('result_state'),round(time.time()-t,3),s.get('search_evidence',{}).get('full_evaluations'),flush=True)
if __name__=='__main__':trial(int(sys.argv[1]))
