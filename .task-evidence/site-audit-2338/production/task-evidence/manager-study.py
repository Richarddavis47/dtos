"""Run on each exact checkout as a separate process in the 2 GiB test container."""
import sys, time, tracemalloc, gc, json, resource, statistics, tempfile, os, socket
from unittest.mock import patch
from pathlib import Path
from dataclasses import asdict
sys.path.insert(0,os.getcwd())
temp=tempfile.TemporaryDirectory()
for var in ('CACHE','METADATA_DB','HISTORY_DB','FOIS_DB','ACCOUNT_DB','PROJECTION_DB','INTELLIGENCE_CHECKPOINT'):
    os.environ['DTOS_'+var+'_FILE']=str(Path(temp.name)/var)
os.environ['DTOS_FIXTURE_ROOT']=temp.name
from app_metadata import BUILD_NUMBER
from tests.test_history_intelligence import HistoricalIntelligenceTests
from src.core.fois.engine import FOISEngine
from src.core.fois.facts import FOISFacts,TradeFact,SeasonResult,WaiverFact,DraftFact
from services.manager_seasons import season_sample
from components.manager_seasons import season_panel
after=BUILD_NUMBER==2338
if after:
    from components.manager_report import card
    from components.manager_findings import peer_view
    from services.manager_report import current_results,comparisons

fixture=HistoricalIntelligenceTests()
folder=Path(__file__).resolve().parent
def grade(rid,lid):
    manager=str(rid)
    facts=FOISFacts(lid,f"root:franchise:{rid}",manager,
        tuple(SeasonResult(y,8,6,5-i,playoff=True,league_size=10) for i,y in enumerate((2023,2024,2025))),
        trades=tuple(TradeFact('t'+str(i),2025,None,process_score=60,partner_id='p') for i in range(3)),
        drafts=(DraftFact("d",2025,7,None),),waivers=(WaiverFact("w",2025,None,faab_bid=0),),
        gm_id=f"root:gm:{manager}",gm_name=f"Manager {manager}")
    return FOISEngine().evaluate(facts,generated_at="2026-01-15T17:30:00Z")

def exercise(single):
    data=fixture.sample(single, True)
    lid=str(data["league"]["league_id"])
    data["league"]["root_league_id"]="root"
    for t in data["teams"]:t["owner_id"]=str(t["roster_id"])
    selected=6 if single else 2
    team=next(t for t in data["teams"] if t["roster_id"]==selected)
    scores=tuple(grade(t['roster_id'],lid) for t in data["teams"])
    s=next(score for score in scores if score.owner_id==str(selected))
    scores_text=json.dumps([asdict(score) for score in scores],sort_keys=True,default=str)
    no=lambda s:False
    def read():
        if not after:
            return season_panel(data,selected),None
        current=current_results(data,team)
        return (card(data,s,comparisons(scores,no)[s.gm_id],current,False)+season_panel(data,selected,sample=current['sample']),
                peer_view(data,scores,no,lid,"results","current",selected))
    def usage():return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
    with patch.object(socket.socket,"connect",side_effect=AssertionError("provider request")) as network:
        read()
        gc.collect()
        tracemalloc.start()
        start=usage()
        initial=tracemalloc.get_traced_memory()[0]
        html,peers=read()
        size=len(html.encode())
        board=len((peers or "").encode())
        if after:
            assert ("29.00 (+17.00)" if single else "27.00 (+15.00)") in html
        del html,peers
        for i in range(30):read()
        gc.collect()
        finish,peak=tracemalloc.get_traced_memory()
        tracemalloc.stop()
        retained=usage()-start
        times=[]
        for i in range(30):
            a=time.perf_counter_ns()
            read()
            times.append((time.perf_counter_ns()-a)/1e6)
    return dict(teams=len(scores),rid=selected,build=BUILD_NUMBER,profile_fragment_bytes=size,board_bytes=board,
        derived_score_records_bytes=len(scores_text.encode()),all_scores=[sc.overall_score for sc in scores],
        categories=[c.normalized_score for c in s.category_scores],
        conditional_form="1QB + K and DEF" if single else "Superflex",
        median_ms=statistics.median(times),timings_ms=times,provider_connects=network.call_count,
        peak_python_delta_bytes=peak-initial,retained_python_delta_bytes=finish-initial,rss_delta_bytes=retained,
        process_high_water_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
try:
    cases=[exercise(False),exercise(True)]
    assert not any(c['provider_connects'] for c in cases)
    if after:
        before=json.loads((folder/"before-manager-study.json").read_text())
        for base,case in zip(before,cases):
            assert case["all_scores"]==base["all_scores"] and case["categories"]==base["categories"]
    (folder/(("after" if after else "before")+"-manager-study.json")).write_text(json.dumps(cases,indent=2))
    print(BUILD_NUMBER,"matched activity, scores and grade inputs",[(r['teams'],r['median_ms']) for r in cases])
finally:
    fixture.doCleanups()
    temp.cleanup()
