"""Reproducible, disposable matched inputs. Uses no owner records or external sources."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import json, time, statistics, gc, os, resource, tempfile
from app_metadata import BUILD_NUMBER
from services import season_review as review, franchise_planning as plan
from tests.test_season_performance import fixture
from src.core.intelligence.season_calendar import matchup_calendar
from src.core.intelligence.lineup_review import METHOD
from src.core.fois.process_execution import compact_fois_input
from components.front_office_planning import season

after = BUILD_NUMBER == 2332
assert BUILD_NUMBER in (2331,2332)
if after:
    from services.weekly_lineups import capture_week
def rss():
    return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
def serialized(value):
    return json.dumps(value,separators=(',',':'))
def elapsed(t):
    return round((time.perf_counter()-t)*1000,3)
root=Path('/evidence/task-evidence')
src=json.loads((root.parent/'source.json').read_text())
result=dict(tree=src['tree' if after else 'baseline_tree'],build=BUILD_NUMBER,examples=[],fixture_only=True,
    start_rss=rss(),memory_limit=int(Path('/sys/fs/cgroup/memory.max').read_text()))
assert result['memory_limit']==2147483648
for size,best in [(10,False),(12,False),(10,True)]:
    one=size==12
    slots=['QB','RB','RB','WR','WR','WR','TE','FLEX','FLEX']+(['K','DEF'] if one else ['SUPER_FLEX','FLEX'])
    roles=[p if p not in ('FLEX','SUPER_FLEX') else 'RB' for p in slots]
    extra=['K' if one else 'QB']+['TE']*4+['RB']*6+['WR']*7+['RB','WR']
    data=fixture()
    league=data['league']
    league.update(league_id='league-1',roster_positions=slots+['BN']*18+['IR','TAXI'])
    settings=league['settings']
    settings.update(num_teams=size,playoff_week_start=14,playoff_teams=6,trade_deadline=13,trade_review_days=0,disable_trades=0,best_ball=int(best))
    data['teams']=[]
    data['players']={}
    data['season_matchups'].update(league_id=league['league_id'],weeks={})
    weeks=data['season_matchups']['weeks']
    data['team_strength']=dict(league_id=league['league_id'],season='2026',lineup_review_schedule=dict(method=METHOD,season=2026,games={}))
    for rid in range(1,size+1):
        players=[]
        for j,pos in enumerate(roles+extra):
            pid=str(1000*rid+j)
            data['players'][pid]=dict(player_id=pid,full_name=f'Fixture starter {rid}-{j}',team='DAL',position=pos)
            players.append(dict(id=pid,team='DAL',position=pos,roster_slot='Starter' if j<11 else 'IR' if j==29 else 'Taxi' if j==30 else 'Bench'))
        data['teams'].append(dict(roster_id=rid,team_name=f'Club {rid}',players=players,points_for=0,max_points=0))
    samples=[]
    for week in range(1,14):
        settings.update(leg=week,last_scored_leg=week-1)
        data['week']=week
        reference=matchup_calendar(league,week,None)['reference']
        data['season_matchups']['calendar_reference']=reference
        data['team_strength']['calendar_reference']=reference
        time0=datetime(2026,9,8,12,tzinfo=timezone.utc)+timedelta(weeks=week-1)
        data['team_strength']['lineup_review_schedule']['games'][f'{week}:DAL']=dict(reference='disposable-kickoff',kickoff=(time0+timedelta(days=2)).isoformat())
        rows=[]
        for team in data['teams']:
            ids=[p['id'] for p in team['players']]
            rows.append(dict(roster_id=team['roster_id'],matchup_id=(team['roster_id']+1)//2,players=ids,starters=ids[:11],points=0))
        weeks[str(week)]=dict(availability='available',observed_at=time0.isoformat(),rows=rows)
        t=time.perf_counter()
        if after:
            with patch("services.global_evidence._current_schedule",{}):
                capture_week(data,(time0+timedelta(hours=1)).isoformat())
        samples.append(elapsed(t))
        for row,team in zip(rows,data['teams']):
            rid=team['roster_id']
            points=(165 if week<13 else 171.44) if rid==1 else (100 if rid<=7 or rid==8 and week==13 else 200)
            scores=[points-90]+[10]*9+[0]+[20]+[-1]*17+[90,80]
            assert len(scores)==len(row['players'])
            row.update(points=points,players_points=dict(zip(row['players'],scores)),starters_points=scores[:11])
            team['points_for']=round(team['points_for']+points,2)
            team['max_points']=round(team['max_points']+points+40,2)
    data['teams'][0].update(points_for=2151.44,max_points=2714.10,wins=8,losses=5,ties=0)
    settings.update(last_scored_leg=13,leg=14)
    league.update(status='post_season')
    data.update(week=14)
    data['season_matchups']['calendar_reference']=matchup_calendar(league,14,None)['reference']
    archive=serialized(data)
    t=time.perf_counter()
    data=json.loads(archive)
    restore=elapsed(t)
    assert 'lineup_evidence' not in compact_fois_input(data)['season_matchups']
    times=[]
    for repeat in range(6):
        t=time.perf_counter()
        report=review.review(data,1)
        times.append(elapsed(t))
    ctx=plan.league_context(data,1)
    moves=report['opportunities']
    assert report['average']==2151.44/13 or abs(report['average']-2151.44/13)<1e-8
    if size==10:assert report['peer_record']['wins']==79 and report['peer_record']['losses']==38
    if after:
        comparison=review.season_totals(ctx,1)
        assert (comparison['percent'],comparison['difference'])==(79.27,562.66)
        assert len(report['slots'])>=6
        assert len(moves)==(0 if best else 13)
        if moves:
            # In 1-QB the extra kicker replaces a 10 point kicker.
            # In Superflex a QB replaces a 10 point RB which can move to FLEX for a zero.
            for m in moves:
                assert m['gain']==(10 if one else 20), m
                assert m['forecast_gain'] is None
    entry=dict(teams=size,best_ball=best,format='1-QB K DEF' if one else 'Superflex',season_points=2151.44,max_pf=2714.10,all_play=[report['peer_record'][k] for k in ('wins','losses','ties')],regular_weeks=13,bench_weeks=len(moves),forecast_weeks=sum(m['forecast_gain'] is not None for m in moves),first_move=moves[0] if moves else None,
        starter_group_weeks={k:v['weeks'] for k,v in report.get('slots',{}).items()},registered_roster_size=31,initial_ms=times[0],repeat_median_ms=statistics.median(times[1:]),sample_ms=times,archive_bytes=len(archive),receipts_bytes=len(serialized(data['season_matchups']['lineup_evidence'])) if after else 0,json_restore_ms=restore,median_week_capture_ms=statistics.median(samples) if after else None,rss_after=rss())
    if after:entry['official']=comparison
    result['examples'].append(entry)
    del ctx,report,archive,data,moves,weeks
    gc.collect()
    entry['rss_post_gc']=rss()
result.update(peak_process=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,cgroup_peak=int(Path('/sys/fs/cgroup/memory.peak').read_text()))
print(json.dumps(result,indent=2))
(root/('candidate-replay.json' if after else 'baseline-replay.json')).write_text(json.dumps(result,indent=2)+'\n')
