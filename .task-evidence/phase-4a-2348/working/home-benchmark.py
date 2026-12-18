"""Paired Home route benchmark. Same disposable prepared publication and no provider IO."""
from pathlib import Path
from statistics import median, quantiles
from unittest.mock import patch
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from time import perf_counter_ns
import tracemalloc

from tests.test_home_visit_review import HomeVisitReviewTests
from routes.home import create_home_router

baseline = '4da85d2fde2af389d19c14f3830fc1d789a15192'
with tempfile.TemporaryDirectory() as tmp:
    source = Path(tmp) / 'released_home.py'
    source.write_bytes(subprocess.check_output(['git', 'show', f'{baseline}:routes/home.py']))
    spec = importlib.util.spec_from_file_location('released_home', source)
    released = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(released)

    def original(**kwargs):
        kwargs.pop('review_store')
        return released.create_home_router(**kwargs)

    def measure(router, reviewed):
        fixture = HomeVisitReviewTests()
        with patch('tests.test_home_visit_review.create_home_router', router):
            fixture.setUp()
        try:
            if os.getenv('DTOS_BENCHMARK_POPULATION') == 'large':
                data = fixture.states['100']['data']
                team = data['teams'][0]
                for index in range(200, 263):
                    asset = str(index)
                    data['players'][asset] = {'full_name': 'Disposable production-like asset '+asset, 'status':'Active'}
                    team['players'].append({'id':asset,'name':'Disposable production-like asset '+asset,'roster_slot':'Bench'})
                from datetime import timedelta
                from tests.test_home_visit_review import stamp
                for week in range(0,6):
                    data['season_transactions'][str(week)] = [dict(type='waiver',status='complete',
                        roster_ids=[2],transaction_id=f'fixture-{week}-{i}',adds={str(300+i):2}, drops={},
                        status_updated=stamp(fixture.now-timedelta(days=5-week, minutes=60))) for i in range(120)]
                data['transactions'] = data['season_transactions']['5']
            if reviewed:
                fixture.start()
            data = fixture.update()
            data['players']['101']['injury_status'] = 'Out'
            result = {}
            start = perf_counter_ns()
            response = fixture.request()
            result['first_ms'] = (perf_counter_ns() - start) / 1e6
            assert response.status_code == 200
            result['response_bytes'] = len(response.content)
            result['contains_change'] = 'Fixture running back’s availability changed' in response.text
            durations = []
            for _ in range(31):
                start = perf_counter_ns()
                assert fixture.request().status_code == 200
                durations.append((perf_counter_ns() - start) / 1e6)
            result.update(warm_median_ms=median(durations), warm_p95_ms=quantiles(durations, n=20)[18], warm_samples=len(durations))
            tracemalloc.start()
            for _ in range(8):
                assert fixture.request().status_code == 200
            result['python_traced_current'], result['python_traced_peak'] = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            with sqlite3.connect(fixture.store.path) as db:
                result['document_bytes'] = db.execute('SELECT coalesce(sum(length(cast(evidence AS BLOB))),0) FROM account_home_reviews').fetchone()[0]
            if reviewed:
                assert result['contains_change']
                assert result['document_bytes'] > 0
            return result
        finally:
            fixture.doCleanups()

    pairs = []
    for index in range(4):
        components = [('released', original, False), ('candidate', create_home_router, True)]
        if index % 2:
            components.reverse()
        pairs.append({key: measure(router, reviewed) for key, router, reviewed in components})
    print(json.dumps(dict(scope='TestClient and disposable prepared fixture; same chrome and stored source data; no provider calls',
        population=os.getenv('DTOS_BENCHMARK_POPULATION','small'), baseline=baseline, commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        tree=subprocess.check_output(['git','rev-parse','HEAD^{tree}'],text=True).strip(), profile=pairs), indent=2))
