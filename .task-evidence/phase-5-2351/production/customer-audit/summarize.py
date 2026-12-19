from pathlib import Path
import collections, json, re
base=Path(__file__).resolve().parent.parent
c=base/'customer-audit'/'capped'
read=lambda file:json.loads(file.read_text())
data=read(c/'navigation.json')
routes=collections.defaultdict(list)
phrases=collections.defaultdict(list)
for entry in data['route_samples']:
 routes[entry['path']].append(entry['dom_ms'])
 for item in set(entry['markers']+entry['detail_context']):
  if entry['path'] not in phrases[item]:phrases[item].append(entry['path'])
assert len(routes)==18 and len(data['route_samples'])==72 and all(len(a)==4 for a in routes.values())
latency={'source':read(base/'source.json'),'scope':'Disposable prepared samples, Chromium loopback. DOMContentLoaded end. First A, first B, return to A and different account C. Times include rendering and scheduling. Not a live latency target.','dom_ms':routes,'activation_response_ms':[r['ms'] for r in data['requests'] if r['path'].endswith('/activate')],'process_rss_first_max_end':[data['process_rss'][0],max(data['process_rss']),data['process_rss'][-1]],'actual_memory':read(c/'resource.json'),'detail_sections':sum(e['detail_count'] for e in data['route_samples']),'marker_contexts':dict(sorted(phrases.items()))}
tests=[json.loads(l)['test'] for l in (base/'local-canonical/tests.jsonl').read_text().splitlines() if '"event": "stop"' in l]
assert len(tests)==latency['source']['expected_test_count']
for name,record in [('navigation-summary',latency),('test-index',{'scope':'Module-level execution index with repetitions. The authoritative local and hosted logs retain all test names. Groups can overlap product requirements.','modules':dict(sorted(collections.Counter(n.removeprefix('tests.').split('.')[0] for n in tests).items()))})]:
 (c.parent/(name+'.json')).write_text(json.dumps(record,indent=2)+'\n')
