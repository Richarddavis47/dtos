"""Offline cross-check for the accompanying Phase 7C CSV exports and evidence."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import csv,hashlib,json
root=Path(__file__).resolve().parent
def rows(name):
    with (root/(name+'.csv')).open(encoding='utf-8',newline='') as fp:
        return list(csv.DictReader(fp))
for line in (root/'SHA256SUMS').read_text().splitlines():
    sha,path=line.split('  ')
    assert Path(path).name==path
    assert hashlib.sha256((root/path).read_bytes()).hexdigest()==sha,path
study=rows('102-searches')
wn=rows('54-win-now')
assert len(set(r['key'] for r in study))==len(study)==102
assert len(wn)==54 and [r for r in study if r['designated']=='True']==wn
for k in ['published_capture','baseline','candidate']:
    print(k,{name:sum(int(row[k+'_'+name]) for row in study) for name in ('generated','evaluated','credible','primary','choice_count','provider_calls')})
    print('empty, designated empty',*[sum(r[k+'_empty']=='True' for r in panel) for panel in (study,wn)])
all_offers=rows('all-renderable')
changes=rows('changed-renderable')
review=rows('individual-review')
def identity(row):
    return row['key'],row['id'],row['status']
assert Counter(map(identity,review))==Counter(map(identity,changes))==Counter(identity(x) for x in all_offers if x['status']!='same')
print('offer changes',Counter(x['status'] for x in all_offers))
print('independent calls',Counter(x['independent'] for x in review))
for x in review:
    if x['key']=='2-club-2' and x['receive']=='Bryce Young':
        print('Buyer sends',x['send'],x['values'],x['effects'],x['weekly'],x['playoff'])
print('Reference assessments',Counter(x['class_after'] for x in rows('reference-universe')))
with ZipFile(root/'DTOS-2362-evidence.zip') as z:
    assert z.testzip() is None
    receipt=lambda name:json.loads(z.read('validation/'+name+'.json'))
    p=receipt('publication')
    assert p['immutable'] and not p['draft'] and p['main']==receipt('synchronization')['origin_main']
    assert p['tree']==receipt('preparation')['tree']==receipt('synchronization')['tree']
    for name in ['local-verified','host-canonical-verified']:
        result=receipt(name)
        assert result['candidate']==p['candidate'] and result['tree']==p['tree']
    def manifest(d):
        return sorted((r['name'],r['bytes'],r['sha256']) for r in d)
    assert manifest(p['attachments'])==manifest(receipt('preparation')['attachments'])==manifest(receipt('release-checksum-receipt')['assets'])
    print('Released',p['main'],p['tree'],len(p['attachments']),sum(r['bytes'] for r in p['attachments']))
print('Verified local files and release receipts. Check remote files and production separately.')
