from pathlib import Path
import csv,datetime,hashlib,io,json,os,re,shutil,subprocess,sys,time,urllib.request,urllib.error,zipfile
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit,ImageReader
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
repo='Richarddavis47/dtos'
merge='9b552ef8969ab43379f795087f26ec1cafed8f1a'
tree='dee529236d2f172389cd34f7353cfed3af0250db'
candidate='e4000ee2eb1025b0f8b3363ed0bc52f000b63071'
previous='1e35cd76176bbe3781e00a741c2252ea4b6e4af5'
guard='185794d3350c4a4c32c4463222fa25cf13247c0e'
branch='evidence/2368-final'
path='.task-evidence/phase-8c-2368/production/final'
folder=Path('review')
root=folder/path
ev=Path('receipts')
ev.mkdir()
assert os.environ.get('GITHUB_REF')=='refs/heads/evidence/2368-verification' and os.environ['GITHUB_REPOSITORY']==repo
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def h(b):return hashlib.sha256(b).hexdigest()
def run(*args,cwd=None):
 return subprocess.check_output([str(a) for a in args],cwd=cwd).decode().strip()
def api(q):return json.loads(run('gh','api','repos/'+repo+'/'+q))
def dump(f,data):f.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def git(*a):return run('git',*a,cwd=folder)
def read(f):return json.loads(f.read_text())
def download(p,auth=False):
 cmd=['gh','api','repos/'+repo+'/'+p,'-H','Accept: application/octet-stream'] if auth else ['curl','-sfL','--retry','2',p]
 if auth and p.startswith('actions/'):cmd=cmd[:3]
 for i in range(3):
  out=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  if not out.returncode:return out.stdout
  time.sleep(3)
 raise RuntimeError('Download failed for '+p+' '+str(re.findall(r'HTTP [0-9]+',out.stderr.decode(errors='ignore'))))
def seal(p):
 dest=p/'SHA256SUMS'
 dest.write_text(''.join(h(f.read_bytes())+'  '+f.name+'\n' for f in sorted(p.iterdir()) if f.is_file() and f!=dest))
def table(n):
 with (ev/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def verify_remote():
 assert api('git/ref/heads/main')['object']['sha']==merge
 assert api('git/commits/'+merge)['tree']['sha']==api('git/commits/'+candidate)['tree']['sha']==tree
 pr=api('pulls/458')
 assert pr['merged'] and pr['head']['sha']==candidate and pr['merge_commit_sha']==merge
 tag=api('git/ref/tags/v1.22.153')['object']
 assert tag['type']=='tag' and api('git/tags/'+tag['sha'])['object']['sha']==merge
 rel=api('releases/tags/v1.22.153')
 assert rel['immutable'] and rel['id']==504619801 and not rel['draft'] and rel['target_commitish']==merge
 old=api('releases/tags/v1.22.152')
 assert old['immutable'] and old['target_commitish']==previous and len(old['assets'])==23
 return pr,rel
pr,rel=verify_remote()
print('Verified immutable release and rollback')
run('gh','auth','setup-git')
run('git','init','-q',folder)
git('remote','add','origin','https://github.com/'+repo+'.git')
git('fetch','-q','--no-tags','--depth=1','origin','main:refs/remotes/origin/main','refs/pull/458/head:refs/pull/458/head','refs/tags/v1.22.153:refs/tags/v1.22.153')
git('checkout','-q','-b','main','origin/main')
assert git('rev-parse','HEAD')==git('rev-parse','v1.22.153^{commit}')==merge
assert git('rev-parse','HEAD^{tree}')==git('rev-parse','refs/pull/458/head^{tree}')==tree
assert git('rev-parse','refs/pull/458/head')==candidate and not git('status','--porcelain') and not git('diff','--exit-code',candidate,'HEAD')
root.mkdir(parents=True,exist_ok=True)
def save(name,data):
 dump(ev/name,data)
 shutil.copyfile(ev/name,root/name)
workflow=[]
for op,rid in [('prepare',52858402104),('publish',52859439554)]:
 w=api('actions/runs/'+str(rid))
 assert w['head_sha']==guard and w['conclusion']=='success' and w['actor']['login']=='Richarddavis47' and w['event']=='workflow_dispatch'
 art,=[a for a in api(f'actions/runs/{rid}/artifacts')['artifacts'] if a['name']==f'guarded-release-2368-{op}-{rid}']
 data=download('actions/artifacts/'+str(art['id'])+'/zip',True)
 assert h(data)==art['digest'].split(':')[-1]
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  assert z.testzip() is None
  cert=json.loads(z.read('publication.json'))
  assert json.loads(z.read('outcome.json'))==dict(candidate=candidate,publisher=guard,passed=True,operation=op)
  assert cert['operation']==op and cert['tree']==tree and cert['publisher']==guard and cert['candidate']==candidate
  assert cert['release_id']==rel['id'] and cert['main']==(merge if op=='publish' else previous)
  if op=='prepare':expected=cert['attachments']
  else:
   assert cert['attachments']==expected and cert['immutable']
   smoke=json.loads(z.read('production-smoke.json'))
   assert smoke['readiness']['deployment']['commit']==merge
   dump(ev/'publisher-smoke.json',[{k:r[k] for k in ('path','status')} for r in smoke['reads']])
  save(op+'-certificate.json',cert)
  workflow.append(dict(operation=op,run=rid,started=w['run_started_at'],finished=w['updated_at'],result=w['conclusion'],artifact_sha256=h(data)))
assert workflow[0]['finished']<"2026-12-30T23:09:53Z"<pr['merged_at']<=workflow[1]['started']
assert len(expected)==len(rel['assets'])==23
want={r['name']:(r['bytes'],r['sha256']) for r in expected}
assert want=={a['name']:(a['size'],a['digest'].split(':')[-1]) for a in rel['assets']}
assert sum(s for s,_ in want.values())==519510572
save('draft-rehash.json',dict(at='2026-12-30T23:09:53.675772+00:00',verified=23,run=52858402104,attachments=expected,method='Pre-merge independent CLI download and hash receipt reconstructed from the successful receipt summary and identical certified manifest following a workstation disconnect.'))
verified=[]
for row in sorted(rel['assets'],key=lambda t:t['size']):
 n=row['name'];b=download('releases/assets/'+str(row['id']),True)
 assert (len(b),h(b))==want[n],n
 if n=='SHA256SUMS':
  assert {k:v for v,k in (line.split() for line in b.decode().splitlines())}=={k:d for k,(_,d) in want.items() if k!=n}
 if n=='Customer-Experience.zip':
  assert h(b)=='dda23fcd4fae6649a5029d43c07be3975171bcba9d97c764e972f08a4371de5d'
  Path('original.zip').write_bytes(b)
 if n=='SCOUT_HANDOFF.md':(root/n).write_bytes(b)
 if n=='Prior-attempts.zip':
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   for k in ['verified-external-originals.json','publisher-transport-original.log']:
    (ev/k).write_bytes(z.read(k))
   shutil.copyfile(ev/'verified-external-originals.json',root/'verified-external-originals.json')
 verified.append(dict(name=n,bytes=len(b),sha256=h(b)))
 print('Rehashed',n,len(b),flush=True)
 del b
save('release-checksum-receipt.json',dict(immutable=True,independently_verified=len(verified),deployed_commit=merge,assets=verified,verified_at=now()))
static=['css/my-team.css','fonts/outfit.woff2','js/home-opportunities.js','js/my-team-sections.js','js/eastern-time.js','js/strategy_session.js','css/contextual_navigation.css','js/trade_workspace.js']
responses=[]
for route in ['/health/ready','/health/live','/welcome','/account/sign-in','/api/my-dtos','/api/inspect/live/teams']+['/static/'+x for x in static]:
 req=urllib.request.Request('https://dtos.onrender.com'+route,headers={'Cache-Control':'no-cache'})
 try:res=urllib.request.urlopen(req,timeout=30)
 except urllib.error.HTTPError as e:res=e
 record=dict(route=route,status=res.status,at=now())
 assert res.status==(401 if route.startswith('/api') else 200),(route,res.status)
 b=res.read()
 if route=='/health/ready':
  a=json.loads(b)
  assert a['status']=='ready' and a['build']==2368 and a['version']=='1.22.153' and a['deployment']['commit']==merge
 if route.startswith('/static/'):
  assert b==(folder/route[1:]).read_bytes()
  record.update(sha256=h(b),size=len(b))
 responses.append(record)
save('production-live-reads.json',dict(deployment='dep-dcqouks9v7es73e4dif0',merged=merge,checks=responses))
print('Production probes and eight assets verified')


# Recover the original scoped measurements, never regenerate application expectations.
screens={}
with zipfile.ZipFile('original.zip') as z:
 assert z.testzip() is None
 records=json.loads(z.read('recovery-manifest.json'))
 assert records['source']['candidate']==candidate and records['source']['tree']==tree
 required=set('preservation.csv interactions.csv executions.csv paired.csv paired.json performance.csv visual-review.csv goff-2367.csv goff-2368.csv post-2360.csv study.json capacity.json keyboard-samples.json CLUB_DESIGN.md'.split())
 checks=set('source.json local-verified.json host-canonical-verified.json hosted-artifacts-verified.json validation-runs.json resource-comparison-verified.json final-harness-byte-check.json focused-ready.json data-focus-ready.json fixture-isolation-ready.json harness-contract-ready.json manual-visual-review-ready.json candidate-changed-paths.txt reviewed-visual-diff-regions.json'.split())
 for item in records['files']:
  k=item['name'];n=Path(k).name
  if k in checks or k.startswith('phase-8c/') or n in required or '/captures/236' in k:
   b=z.read(k)
   assert h(b)==item['sha256'] and len(b)==item['bytes']
   if k in checks or n in required:(ev/n).write_bytes(b)
   if n in required:(root/n).write_bytes(b)
   if n.endswith('.png'):
    for build in ('2367','2368','presentation'):
     if '/'+build+'/' in k:screens[build+'/'+n]=b
 print('Recovered',len(screens),'screens. Missing auxiliary files',sorted(n for n in required if not (ev/n).exists()),flush=True)
 if not (root/'CLUB_DESIGN.md').exists():shutil.copyfile(folder/'docs/CLUB_DESIGN.md',root/'CLUB_DESIGN.md')
 assert (ev/'source.json').exists() and (ev/'source.json').read_bytes()==z.read('source.json')
 assert (root/'CLUB_DESIGN.md').read_bytes()==(folder/'docs/CLUB_DESIGN.md').read_bytes()
 assert (root/'SCOUT_HANDOFF.md').read_bytes()==z.read('SCOUT_HANDOFF.md')
for f,n,m in [('preservation.csv',936,144),('interactions.csv',1052,160)]:
 a=table(f)
 assert len(a)==n and sum(i['scope_8c']=='8C' for i in a)==m
assert len(table('performance.csv'))==121 and all(i['overflow']=='0' and i['expensive'] in ('','0') for i in table('performance.csv')+table('paired.csv'))
assert all(i['local_stops']==i['hosted_stops'] and i['tree']==tree for i in table('executions.csv'))
assert sum(int(i['local_stops']) for i in table('executions.csv'))==5182
for f,k in [('local-verified.json','all_local_gates_passed'),('host-canonical-verified.json','all_gates_passed')]:
 item=read(ev/f)
 assert item[k] and item['candidate']==candidate and item['tree']==tree and item['tests']==5182 and 0<item['kernel_peak']<2147483648
assert read(ev/'capacity.json')['taxi']==[5,6] and read(ev/'capacity.json')['active']==read(ev/'capacity.json')['limit']==26
for n in ('2367','2368'):
 assert all(r['eligible']=='False' and r['verdict']=='HOLD YOUR QB' for r in table('goff-'+n+'.csv'))
checks=[]
for run_spec in read(ev/'validation-runs.json')['runs']:
 w=api('actions/runs/'+str(run_spec['id']))
 assert w['head_sha']==candidate and w['conclusion']=='success'
 jobs=api('actions/runs/'+str(w['id'])+'/jobs?per_page=100')['jobs']
 for job_name in run_spec['jobs']:
  job,=[j for j in jobs if j['name']==job_name]
  assert job['head_sha']==candidate and job['conclusion']=='success'
  checks.append(dict(job=job_name,id=job['id'],started=job['started_at'],completed=job['completed_at'],run=w['id'],result='success'))
assert len(checks)==13
save('current-checks.json',dict(candidate=candidate,tree=tree,jobs=checks,guarded_runs=workflow))
refs='https://raw.githubusercontent.com/'+repo+'/37c51efbccd316b85e4dea399e283ea4c3fa65e4/.task-evidence/phase-8b/owner/'
lookup={k:v for v,k in (i.split() for i in download(refs+'SHA256SUMS').decode().splitlines() if i.strip())}
for name in ('home','team','lineup','changes','picks','depth'):
 n=name+'-390.png'
 b=download(refs+'shots/'+n)
 assert h(b)==lookup['shots/'+n]
 screens['8B/'+n]=b
with zipfile.ZipFile(root/'DTOS-2368-screens.zip','w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
 for n,b in sorted(screens.items()):z.writestr(n,b)
 z.writestr('SHA256SUMS',''.join(h(b)+'  '+n+'\n' for n,b in sorted(screens.items())))
print('Verified',len(screens),'controlled and reference images',flush=True)


fontdir=Path('/usr/share/fonts/truetype/dejavu')
pdfmetrics.registerFont(TTFont('Body',str(fontdir/'DejaVuSans.ttf')))
pdfmetrics.registerFont(TTFont('Bold',str(fontdir/'DejaVuSans-Bold.ttf')))
def rect(c,x,y,w,ht,col):
 c.setFillColor(HexColor(col));c.rect(x,y,w,ht,fill=1,stroke=0)
def label(c,x,y,txt,size,col,font='Body'):
 c.setFont(font,size);c.setFillColor(HexColor(col));c.drawString(x,y,txt)
def picture(c,name,x,y,width,height):
 b=ImageReader(io.BytesIO(screens[name]))
 w,ht=b.getSize()
 scale=min(width/w,height/ht)
 c.drawImage(b,x+(width-scale*w)/2,y+(height-ht*scale),scale*w,scale*ht,mask='auto')
slides=[
 ('home','home','Act on the strongest signal','The first action comes from the current priority. The tie is a projection. The fixture has no recent sync receipt, so that warning stays visible.','Matchup and next steps now share the first view. The 8B examples use different players. Check for the real deadline and risk.'),
 ('roster','team','Find your players first','Search and grouped starters are immediately accessible. Three complete rows fit here. Outlook and depth have their own shortcuts.','The search field takes space. Putting players ahead of the full analysis still brings the first row up 99 pixels.'),
 ('lineup','changes','One change, four moves','The player with uncertain availability is marked in the change. The combined 5.80 points depend on the entire legal lineup.','Compare 75.50 with 81.30. A long chain pushes the last action down, keeping the dependency and fallback ahead of it.'),
 ('submitted','lineup','Keep the submission intact','Actual submitted starters are separate. PPG uses scored games in this league. PROJ is a weekly estimate.','The proposed assignment never overwrites the actual one. Expand the explanation for the scoring sample.'),
 ('depth','depth','Who enters the lineup?','A legal reshuffle lets London enter if Young is lost. The loss is 5.80. London is not the backup quarterback.','The single-absence result comes before routine coverage. Multiple absence costs cannot simply be added together.'),
 ('picks','picks','Keep each pick distinct','Year, round, original franchise and current holder stay together. An unsupported price remains unavailable.','Two first-round selections can have different origins. Shopping depends on rights. A traded-away selection remains identifiable.'),
 ('ledger',None,'Trace a transfer','The league ledger separates current transfers from older and unconfirmed records. The team view provides holdings.','8B had no direct ledger. Production groups transfers by year and round while retaining the supporting record.'),
 ('space',None,'Separate roster limits','Active, IR and taxi are separate. A missing limit needs confirmation. Later selections can be traded without consuming immediate space.','8B had no direct planner. This page applies the shared system to controls that were absent from the preview.'),
 ('plan',None,'See the effect first','The modeled trade moves active use from 23 of 25 to 22 of 25. Loading a preview into Calculator can replace its draft.','The result begins at 273 pixels instead of 933. Both outgoing assets stay in the plan and the preview sends no transaction.')]
gallery=Canvas(str(root/'DTOS-2368-phone-gallery.pdf'),pagesize=(414,896))
gallery.setTitle('DTOS 2368 | Team workspace phone review')
green='#51F982'
def start(n,title):
 rect(gallery,0,0,414,896,'#060709')
 label(gallery,17,861,'DTOS   /   TEAM WORKSPACE',12,green,'Bold')
 label(gallery,323,861,'8C   •   %02d'%n,13,'#ABB7C0')
 label(gallery,17,821,title,21,'#FFFFFF','Bold')
def caption(text,y):
 lines=simpleSplit(text,'Body',13,380)
 assert len(lines)<=6
 for i,line in enumerate(lines):label(gallery,17,y-18*i,line,13,'#DADEE4')
def end():
 label(gallery,17,18,'2368    /    CHROMIUM    /    DISPOSABLE EXAMPLES',10,'#98ACB7')
 gallery.showPage()
for idx,(name,ref,title,takeaway,note) in enumerate(slides):
 start(1+idx*2,title)
 caption(takeaway,793)
 picture(gallery,'2368/'+name+'-390.png',15,42,384,664)
 end()
 start(2+idx*2,'Compare  /  '+dict(roster='My Team',plan='Trade preview',space='Roster space',ledger='Pick ledger').get(name,name.title()))
 caption('The previous page shows build 2368 at 390px.',788)
 label(gallery,16,738,'BEFORE   /   2367',11,'#CAD5DE','Bold')
 label(gallery,214,738,'REFERENCE   /   8B' if ref else 'AFTER   /   2368',11,green,'Bold')
 picture(gallery,'2367/'+name+'-390.png',15,256,184,470)
 picture(gallery,'8B/'+ref+'-390.png' if ref else '2368/'+name+'-390.png',214,256,184,470)
 label(gallery,17,222,'What to check',18,green,'Bold')
 caption(note,194);caption('The before and after use prepared examples. The approved preview has its own illustrative data.',87)
 end()
for i,(title,detail,examples) in enumerate([
 ('Find a player','Search by name or position. If an image fails, check that identity and every team action remain accessible.',['2368/filtered-390.png','2368/fallback-390.png']),
 ('When space is tight','On the smallest viewport the decision may take a scroll. Try opening details and returning with Back.',['2368/home-320.png','2368/lineup-320.png'])]):
 start(19+i,title);caption(detail,790)
 for n,k in enumerate(examples):
  if k in screens:picture(gallery,k,15+199*n,210,184,480)
 if i==1:
  for n,k in enumerate(['roster','picks']):picture(gallery,'2368/'+k+'-320.png',15+199*n,48,184,280)
 else:caption('The fixed bar keeps its footprint on keyboard blur. A narrow search viewport still needs scrolling. Please check this on a physical iPhone.',155)
 end()
gallery.save()

def reportpdf(md):
 c=Canvas(str(root/'DTOS-2368.pdf'),pagesize=(595,842))
 c.setTitle('DTOS 8C | Production redesign and verification')
 def newpage():
  rect(c,0,788,595,54,'#0A1414')
  label(c,39,807,'DTOS   /   TEAM WORKSPACE',14,green,'Bold')
  label(c,440,807,'8C   •   BUILD 2368',11,'#FFFFFF','Bold')
  label(c,40,23,'PRODUCTION REVIEW     /     DTOS v1.22.153',9,'#395663')
  label(c,525,23,'%02d'%c.getPageNumber(),10,'#395663')
  return 754
 y=newpage()
 for line in md.strip().splitlines():
  if not line.strip():continue
  n=len(line)-len(line.lstrip('#'))
  font='Bold' if n else 'Body'
  size={1:21,2:15,3:12,0:10.5}[n]
  content=re.sub(r'\[([^\]]+)\]\(https://[^)]+\)',r'\1',line.strip('# '))
  lines=simpleSplit(content,font,size,508)
  ht=1.4*size
  if y-ht*len(lines)-(44 if n else 0)<43:
   c.showPage();y=newpage()
  for s in lines:
   label(c,40,y,s,size,'#006043' if n else '#152B35',font)
   y-=ht
  y-=8
 c.showPage();c.save()


# The temporary workspace disappeared mid-check. Repeat the merged smoke only.
tmp=Path('isolated')
tmp.mkdir()
for f in ('requirements.txt','requirements-validation.txt'):shutil.copyfile(folder/f,tmp/f)
image='python@sha256:c6f0b5b3a167963de3cc7cd97fe1a5d07105c8d27f47507ab31d648b533b05c7'
if subprocess.run(['docker','pull',image],stdout=subprocess.DEVNULL).returncode:image='mirror.gcr.io/library/'+image
(tmp/'Dockerfile').write_text('FROM '+image+'''
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements.txt requirements-validation.txt /build/
RUN python -m pip install --no-cache-dir -r /build/requirements-validation.txt
WORKDIR /app
''')
run('docker','build','-q','-t','merged-2368',tmp)
(tmp/'check.py').write_text('''import os,sys,subprocess,json
from pathlib import Path
def controls():
    return {n:Path('/sys/fs/cgroup',n).read_text().strip() for n in ['memory.max','memory.swap.max','cpu.max','memory.peak','memory.events']}
if __name__=="__main__":
    assert list(controls().values())[:3]==['2147483648','0','200000 100000']
    for key, name in {"CACHE":"cache.json", "PROJECTION_DB":"projections.sqlite3","METADATA_DB":"metadata.sqlite3","INTELLIGENCE_CHECKPOINT":"intelligence.sqlite3","FOIS_DB":"fois.sqlite3","HISTORY_DB":"retired.sqlite3","ACCOUNT_DB":"accounts.sqlite3"}.items():
        os.environ["DTOS_" + key + "_FILE"] = '/fixture/'+name
    os.environ.update(DTOS_DURABLE_HISTORY_REQUIRED="0",SLEEPER_BASE_URL="http://127.0.0.1:9/v1",SLEEPER_LEAGUE_ID="1804000000000000000",DTOS_FIXTURE_ROOT="/fixture",DTOS_SLEEPER_SEASON_CACHE_ROOT="/fixture/sleeper-season-cache",DTOS_HISTORY_STORAGE_ROOT="/fixture")
    from tools.validation import generate_sanitized_market_fixture as seed
    seed.ASSET_COUNT=250
    data=seed._cache(Path('/fixture/cache.json'))
    seed.seed_fixture_projection(data,Path('/fixture/projections.sqlite3'))
    seed._canonical_history_fixture(Path('/fixture'))
    subprocess.run([sys.executable,'-m','tools.validation.run_http_validation'],check=True)
    os.environ.update(DTOS_AUTH_REQUIRED="true",DTOS_BACKGROUND_START_DELAY="90")
    from fastapi.testclient import TestClient
    from dtos_app import app
    from app_metadata import VERSION,BUILD_NUMBER
    assert VERSION=='1.22.153' and BUILD_NUMBER==2368
    with TestClient(app) as c:
        for name in ('/health/ready','/health/live','/welcome'):
            result=c.get(name)
            assert result.status_code==200
            if name.endswith('/ready'):
                assert result.json()['build']==BUILD_NUMBER and result.json()['version']==VERSION
    result=controls()
    assert 'oom 0' in result['memory.events'] and 'oom_kill 0' in result['memory.events']
    print('PROOF='+json.dumps(result))
''')
(folder/'.validation').mkdir(exist_ok=True)
r=subprocess.run(['docker','run','--rm','--init','--memory=2g','--memory-swap=2g','--cpus=2','--network=none','-v',str(folder.absolute())+':/app:ro','-v',str(tmp.absolute())+':/check:ro','--tmpfs','/tmp:rw,size=9663676416,mode=1777','--tmpfs','/fixture:rw,size=9663676416,mode=1777','--tmpfs','/app/.validation:rw,size=536870912,mode=1777','-e','HOME=/tmp','-e','PYTHONPATH=/app','merged-2368','python','/check/check.py'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
if r.returncode:print(r.stdout[-1500:]);raise RuntimeError('Merged HTTP and startup')
save('merged-startup.json',dict(merge=merge,passed=True,execution='Isolated merged application startup and HTTP checks in GitHub Actions after workstation loss',resources=json.loads(next(l[6:] for l in r.stdout.splitlines() if l.startswith('PROOF=')))))
print('Independently started merged main and passed HTTP checks')


render_data=json.loads("{\"deployment\":\"dep-dcqouks9v7es73e4dif0\",\"startTime\":\"2026-12-30T23:10:11.465438Z\",\"endTime\":\"2026-12-30T23:16:16Z\",\"live\":\"2026-12-30T23:11:44.652061Z\",\"counts\":{\"requests5xx\":0,\"appError\":0,\"exceptions\":0,\"readyProbe\":0},\"complete\":true}")
save('render-log-summary.json',render_data)
final_branch='feat/v1.22.153-phase-8c'
def feature():
 return git('ls-remote','origin','refs/heads/'+final_branch)
verify_remote()
if feature():
 assert feature()==candidate+'\trefs/heads/'+final_branch and pr['head']['ref']==final_branch
 run('gh','api','-X','DELETE','repos/'+repo+'/git/refs/heads/'+final_branch)
assert not feature()
save('synchronization.json',dict(head=merge,origin_main=merge,tree=tree,candidate=candidate,merged_at=pr['merged_at'],published_at=rel['published_at'],tag=rel['tag_name'],immutable=True,rollback=previous,feature_branch_removed=True,execution='Clean recovery checkout before report creation. Disconnected workstation status unknown.',verified_at=now()))
md="# DTOS • Team workspace\n\nPhase 8C • v1.22.153 • build 2368 • [Pull request 458](https://github.com/Richarddavis47/dtos/pull/458)\n\n## Owner verdict\n\nThe new My Team opens on the searchable roster, the lineup explains who changes slots together, and the planner puts the effect of a hypothetical move above the form. These are the clearest improvements. The tradeoffs are extra rendering work, less room while the phone keyboard is up, and a longer path to the last lineup action when several players change slots. Start with the phone gallery. Its real application screens use disposable teams and controlled football inputs. The reference screen examples use their own illustrative data. They do not describe a customer's account.\n\n## Production identity\n\n[Application](https://dtos.onrender.com) · [Immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.153) · [All 23 changed files](https://github.com/Richarddavis47/dtos/pull/458/files)\n\n- Production, main and tag target are [9b552ef8969ab43379f795087f26ec1cafed8f1a](https://github.com/Richarddavis47/dtos/commit/9b552ef8969ab43379f795087f26ec1cafed8f1a).\n- Validated candidate e4000ee2eb1025b0f8b3363ed0bc52f000b63071 on feat/v1.22.153-phase-8c. The tree shared by the PR head and merged code is dee529236d2f172389cd34f7353cfed3af0250db.\n- Render deployment dep-dcqouks9v7es73e4dif0 went live at 23:11:44 UTC on December 30, 2026.\n- The immutable rollback reference is [v1.22.152, build 2367](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.152) at 1e35cd76176bbe3781e00a741c2252ea4b6e4af5, tree a91cf36266543069389f23be3986546bc1bef4e6.\n\n## How the experience changes\n\n### Home and navigation\n\nThe five primary destinations, league switcher, account access and contextual Back sit in the signed-in shell. On a phone the bottom navigation reserves scroll clearance including safe areas. On desktop the destinations move to the header. A long league label folds to two lines until opened. Links, authorization, deep links, history and secondary menus stay with the server and page scripts. Public welcome and account examples matched the previous standing images at all four sizes.\n\nHome leads with the existing priority, material risk and explicit action. Compact team identities and matchup scores support that decision. Actual and projected states remain distinct. A tie is a tie. An uncertain, offseason or unsupported matchup can be absent. The sample with a projected tie has prepared lineup evidence but lacks a sync receipt. Its warning remains visible. A page view never substitutes for starting tracking or marking a review. History, stale writes, first visits, switching teams and account changes keep their original protections.\n\n### Players and depth\n\nMy Team exposes Roster, Lineup, Byes and Picks, with Players, Outlook, Depth and applicable Targets and Space shortcuts. Search matches name or position. The return path retains the team and section. Player identity, assignment, status and scores stay separate. Supported identities use the existing image path. The fixed image box retains a silhouette when a portrait is missing or broken. Public demo restrictions remain. Headshots depend on the permitted external source.\n\nDepth leads with the football consequence when supported. In the prepared example, removing Young allows London to enter through a legal lineup reshuffle. That costs 5.80 weekly points. Calling London the backup quarterback would be misleading. Single-absence costs cannot be added together. Missing peer data limits the comparison without preventing access to team sections. The mixed starter/reserve case and league-depth routes remain covered.\n\n### Lineup\n\nThe change board shows the actual submission and suggested legal configuration side by side. It prioritizes the first affected kickoff and associates conditions with the affected player. In a controlled three-change example the +3.80 belongs to the combined move. The gallery shows another case where one personnel change requires four assignments. The projection rises from 75.50 to 81.30. The combined +5.80 depends on availability. If that player cannot play, recheck before using the group. No individual contribution is inferred by division or by ignoring slot dependencies.\n\nThe PPG column uses the existing season average of available completed NFL games scored under the applicable league rules. League, scoring fingerprint, season, distinct weeks, completed boundary and sample counts must agree. Missing scoring components cannot establish a valid average. The disclosure gives the sample and cutoff. A partial season is possible. A roster appearance alone cannot prove a game played. PROJ is the applicable weekly forecast. An unsupported value is a dash. Verified zeroes and negatives are numbers.\n\nActual and suggested starters, the bench, reserves, linked moves, eligibility and locks retain their own evidence. Best Ball scoring cannot be graded as a manager's start or sit choice. The optimizer and forecast accountability contracts stay intact. Pre-lock delivery and later actual performance require separate evidence. Eastern displays use America/New_York with EST and EDT. UTC instants, dates and deadlines retain their meanings.\n\n### Picks and roster space\n\nTeam picks distinguish original, acquired and traded-away rights by year. A known selection differs from an estimated tier or range. Conflicting year evidence stays unresolved. Dossiers and Shop links require supported identities and applicable ownership. The league ledger shows current transfers apart from older or uncertain records. It cannot establish every holding. Supported Market evidence remains available. Personal quotes stay in My DTOS and the existing Custom trade flows. A list without a scoped personal quote does not receive an invented Custom column.\n\nThe planner shows active space separately from taxi, IR, conditional eligibility and draft arrivals. Missing limits require confirmation. The gallery shows 23 of 25 becoming 22 of 25. The independent journey starts at 22 of 22, retains both outgoing players, reaches 21 of 22, keeps the 2029 selection available to trade and restores the preview via Back and Forward. A separate calculation confirmed that 26 of 26 is full with no excess while taxi holds five of six. Upcoming draft arrivals consume modeled space. Later picks do not arrive early. These are hypothetical moves with no Sleeper writes.\n\n## Original design and measured changes\n\nThe [8A archive](https://github.com/Richarddavis47/dtos/tree/aab061906cc2c05b064e667fc9eebacd63674eee) provided 13 visually inspected original mockups, 461 baseline screens and the preservation records. The [8B owner preview](https://github.com/Richarddavis47/dtos/tree/37c51efbccd316b85e4dea399e283ea4c3fa65e4/.task-evidence/phase-8b/owner) supplied the primary visual direction. The [7G supplement](https://github.com/Richarddavis47/dtos/blob/5100159fe4273b8195bf0a9b822679c1eac243bc/.task-evidence/phase-7g-2367/production/final/preservation.md) supplied the newer obligations. Their 561, 151 and 63 checksums respectively matched. Neither the standalone application nor its data is deployed.\n\nThe gallery uses aligned examples where 8B supplied a counterpart. The transfer ledger and planner use direct production comparisons. The board retains more evidence than the reference, especially where conditions affect the action. On the 390 by 844 viewport the broader study measured the following changes.\n\n- First Home decision moved from 227 to 216 pixels from the viewport top. Its action moved from 350 to 352.\n- First roster row moved from 517 to 418, with three complete rows visible instead of two. First pick moved from 454 to 368, with two complete rows instead of one.\n- The first visible lineup comparison row moved from 707 to 295. The later lineup action moved down from 379 to 841. The preceding comparison keeps the risk visible.\n- Simulated move result moved from 933 to 273. The planned moves and replacement warning remain reachable.\n\nThe 121 measurements cover 320 by 432, 375, 390, 430, 768, 844 landscape and 1280 widths. No measured horizontal overflow was found. The separate standing review inspected all 76 images across 18 families. 67 changed and nine matched. Real fixture interactions exercised touch, keyboard focus, broken media, Back, reduced motion, larger text and loading or missing states. A reduced 390 by 385 viewport kept the input, clear control and count visible. It left little room for the first result until scrolling. This simulates reduced space only. On narrow unmigrated pages the Market placeholder is short and long standings names wrap awkwardly. Physical Safari, VoiceOver and signed-in owner acceptance remain open.\n\n## Intelligence and evidence boundaries\n\nAll 936 field entries remain in preservation.csv. Of 144 in scope, 34 have a rendered example, 23 a specific control, three a conditional history path and 84 a mapped destination still needing individual confirmation. The other 792 belong to later phases. All 1,052 interaction records remain in interactions.csv. The 160 in scope have route coverage, with individual variants still open. The remaining 892 are deferred. A suite pass cannot certify every state. See post-2360.csv and executions.csv for later obligations and individual test execution counts.\n\nThe authenticated disposable routes used prepared profiles covering the four established formats and different QB, FLEX, defense, kicking, managed and automatic conditions. This is representative coverage. No owner team was used to make changes. Cross-surface boundaries retain current versus saved evidence, estimates, Neutral and Custom pricing, exact picks and the partner's separate perspective.\n\n- The frozen Goff for Jones and exact 2027 third replay agreed across releases. With either McCarthy status it returned Hold Your QB and was ineligible. The two totals were 508 and 497, the weekly loss was 10.0713 and Week 13 lost the last projected backup.\n- The saved Burrow review retains Nix 480, Young 475 and the exact original-franchise 2028 third 211 versus Burrow 776 and Skattebo 390. Both sides total 1,166. The +15.10 and −20.05 lineup effects remain distinct, including the partner warning.\n- Regression controls include the 995 for 75 rejection, 400 for 400 with +4 and +8, failed Balance and incomplete reevaluation preservation, explicit discovery, roster and protected-asset checks, saved reviews, Custom reconciliation, deadlines, account separation and historical forecasts. No pricing, discovery, billing or forecasting model change was introduced.\n\n## Performance and resource impact\n\nIn the serial matched 390 by 844 run, first and revisited Home times changed from 1,020 and 535 ms to 1,501 and 563 ms. Roster changed from 383 and 293 ms to 502 and 464 ms. Lineup, Picks and Depth transitions changed from 62, 55 and 72 ms to 64, 78 and 78 ms. No additional network requests were measured for those three in-document transitions. The ledger changed from 178 to 253 ms. Planner and simulated move changed from 555 and 681 ms to 830 and 470 ms.\n\nDecoded Home and roster documents grew from 78,458 and 125,262 bytes to 93,363 and 151,773. Requests changed from nine and 13 to ten and 14. A 31,492-byte font is local. Roster DOM grew from 1,026 to 1,270 elements, visible loaded images from five to seven and sampled first roster JavaScript heap from 2,404,058 to 3,245,154 bytes. The capture sequence used 20.51 versus 24.22 CPU seconds. Kernel peaks after each session were 872,202,240 and 925,126,656 bytes. The second peak includes the earlier run. No OOM events occurred.\n\nEach session started fresh Chromium and Python processes in one bounded cgroup. Timings include local test transport, waiting for content and font readiness, and two frames. CPU includes captures. The harness served prepared portraits at the existing image path and exercised a failed load. First roster layout-shift sums were 0.213 and 0.195. Revisited sums were 0.213 and 0.290. These sums accumulate over document life without recent input. They cannot substitute for field Core Web Vitals. Additional rendering cost and movement deserve follow-up before adding more player statistics.\n\nUse paired.csv for identical steps. The wider performance.csv includes additional filter, fallback and enlargement exercises. In the paired run the comparison row moved from 877 to 437 and the later action from 549 to 983. Both samples show an earlier comparison and later action. Routed test transport cannot establish real cache hit rates, end-user speed or human comprehension time. No automatic evaluation, discovery or provider fetch was needed in the prepared comparison.\n\n## Validation and recovery\n\nBoth independent canonical runs passed all ten gates with 5,182 executions per environment and matching test identities. Local took 2 h 29 min 47 s, peaking at 1,687,482,368 bytes. Hosted took 1 h 6 min 30 s, peaking at 1,692,819,456 bytes. Both used actual kernel enforcement for descendants, two CPUs, 2 GiB of memory, no swap and zero OOM events. The runs overlapped. The longer local run controlled when resource-sensitive supplemental work could begin.\n\nThe final 13 hosted jobs passed. Product Browser recorded 833, 38 and 239 executions. The 126 focused checks and other suites overlap with canonical coverage. Route validation recorded 306 method registrations, 261 OpenAPI paths and no duplicates. The immutable release contains the original validation records, fixture isolation, source preservation, harness checks, supplemental recovery and prior failures.\n\n- An early keyboard rule moved the navigation on blur and shifted a button 62px between press and release. Four hosted errors were preserved. Retaining its stable footprint fixed the interaction. The focus transition has a regression check.\n- A public welcome job exceeded the checkout timeout. It produced no application test result. The same job completed on a fresh runner.\n- Two subcases on the second source put Market search at 430.58 and 410.58px instead of within 400px. The two-line closed league name expands in full on open. The multi-account journey passed in 223.23 seconds, followed by full independent validation. Superseded local runs were stopped and preserved.\n- The initial evidence inputs totaled 641,099,813 bytes against a 532,676,608-byte test boundary. Three superseded archives were preserved as [verified independent downloads](https://github.com/Richarddavis47/dtos/tree/0e0b7d88c3856c550a5a932fd801519b9aef892b/.task-evidence/phase-8c-2368/attempts). A fresh readback reconstructed all three byte for byte. The release includes logs, failed plan, hashes and recovery instructions. All 184 publisher tests passed with the original ceiling. The application source remained unchanged.\n- The cloud workstation disconnected during the merged startup check. Its unfinished smoke was given no credit. The release workflow continued independently. The final evidence and gallery were reconstructed from the original sealed measurements and images. A fresh checkout verified the exact merged application, startup, published files and live public reads in an isolated GitHub job. The earlier workstation's local checkout status after disconnection is unconfirmed.\n\n## Release and production record\n\n@@RELEASE@@\n\nNo authorized signed-in production browser was available. Production review used public and protected boundary checks only. No production discovery, acknowledgements, rankings, settings, trades, lineup or external writes were requested. Responsive Chromium is distinct from physical iPhone Safari.\n\n## Assessment by assignment section\n\n1. Baseline and recovery passed with source-bound archives and references.\n2. Structural redesign is demonstrated on authenticated routes. Customer preference requires independent review.\n3. Shared UI helpers, identity, tokens, font license, compact rows, comparison board and meters are documented in CLUB_DESIGN.md.\n4. Five destinations, league switching, account and contextual returns retain the existing routes.\n5. Home retains priority, explicit tracking, history, stale writes and incomplete matchup handling.\n6. My Team opens on players and retains depth, goals, outlook and navigation.\n7. Portraits, fallbacks, statuses, supported zeroes and missing evidence remain distinct. Live media availability can vary.\n8. Lineup retains submitted, suggested, linked, automatic, lock and conditional states. PPG is separate from PROJ.\n9. Picks retain identity, ownership, years and timing. Personal prices remain in their existing scoped tools.\n10. Planning and depth checks preserve capacity, future selections and hypothetical changes.\n11. The full inventory is mapped. Individual variant verification is partial as quantified above.\n12. Standing and responsive Chromium review was completed. Physical device review is pending.\n13. Authenticated disposable journeys and adjacent Trade, My DTOS and editor protections passed representative checks.\n14. The validation and kernel controls passed. First-load cost rose on the controlled sample.\n15. The exact guarded release and production observations are recorded above.\n16. No later content migration or new commercial functionality was included.\n17. The gallery, reports, evidence ZIP, screen ZIP, checksums and separate Scout assignment accompany this release.\n\n## Remaining roadmap\n\nPhase 8D should carry the shared identity into side-by-side player comparison, scoring ranks and PPG, Market and automatic Custom saves. 8E should retain the green, blue and red gauge with labeled Even, positive +4/+8 guidance and explicit rejected, empty and incomplete states. 8F should address standings, positional matchup advantages and reports. 8G covers accounts, history, settings and remaining pages. 8H should reconcile open fields, accessibility and device checks. Future intelligence and commercial readiness require a separate decision.\n\nUse the independent SCOUT_HANDOFF.md for the next review."
release=f"""GitHub [preparation](https://github.com/{repo}/actions/runs/52858402104) and [publication](https://github.com/{repo}/actions/runs/52859439554) ran from publisher {guard}. Preparation completed at {workflow[0]['finished']}. The independent pre-merge download finished at 23:09:53 UTC. Its observed summary and authoritative certificate supply the reconstructed draft receipt. The exact pull request merged at {pr['merged_at']}. Publication ran at {workflow[1]['started']}, with the release published at {rel['published_at']}. Both certificates and the 13 job results were checked against the source.

All 23 release attachments, totaling 519,510,572 bytes, were independently downloaded and hashed before merge and again after immutable publication. Both certificates, GitHub's digests, sizes and checksum file agreed. The merged commit, main and tag target agree. The merged feature branch was removed and the recovery checkout verified clean. All 23 attachments on the previous release remained available. No rollback was performed.

An independent read confirmed the expected ready response, live response, welcome and sign-in. Protected My DTOS and team inspection APIs returned 401. Eight served scripts, styles and font paths matched the merged tree byte for byte. Authenticated inline styles were covered in the application tests. The public probes cannot verify the signed-in page.

Render recorded the deployment from 23:10:11 UTC. Through 23:16:16 UTC the available log filters returned no server-error responses, application error or critical entries, or exception and traceback matches. Application log data was available. The request log filter also returned no readiness records, so request log completeness cannot be confirmed. Use the successful direct HTTP observations as independent evidence. The first recovery reader used the release-file media type on the Actions ZIP endpoint. GitHub rejected that download. The corrected reader uses the same two request types as the publisher and retains checksum verification. The first recovery container could not mount a temporary folder because its target directory was absent under the read-only checkout. Creating the empty mount point before launch retained read-only application files and all resource limits. The original local polling sequence was interrupted and is not presented as continuous uptime.

The [independent recovery job](https://github.com/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}) verifies and exports the record. The application and evidence branches are separate. The immutable release contains the larger validation archives. The screen archive includes {len(screens)} references and examples. Download the evidence archive for checksums, tests, scope tables, receipts and the offline consistency check."""
md=md.replace('@@RELEASE@@',release)
(root/'final-report.md').write_text(md+'\n')
reportpdf(md)
(ev/'verify-study.py').write_text('''from pathlib import Path
import hashlib,csv,json
p=Path(__file__).resolve().parent
for line in (p/'SHA256SUMS').read_text().splitlines():
 h,n=line.split(maxsplit=1)
 assert (p/n).resolve().parent==p and hashlib.sha256((p/n).read_bytes()).hexdigest()==h,n
def read(n):return json.loads((p/n).read_text())
def data(n):return list(csv.DictReader((p/n).open(encoding='utf-8-sig')))
for n,expected,scope in [('preservation.csv',936,144),('interactions.csv',1052,160)]:
 r=data(n)
 assert len(r)==expected and sum(x['scope_8c']=='8C' for x in r)==scope
assert sum(int(x['local_stops']) for x in data('executions.csv'))==5182
assert all(x['local_stops']==x['hosted_stops'] for x in data('executions.csv'))
assert len(read('current-checks.json')['jobs'])==13
a=read('prepare-certificate.json')
b=read('publish-certificate.json')
r=read('release-checksum-receipt.json')
assert b['immutable'] and b['main']==r['deployed_commit']==read('synchronization.json')['head']
assert len(a['attachments'])==23 and a['attachments']==b['attachments']
assert {x['name']:x['sha256'] for x in b['attachments']}=={x['name']:x['sha256'] for x in r['assets']}
assert a['tree']==b['tree']==read('source.json')['tree']
print('Verified evidence content and consistency. This does not certify device or per-field acceptance.')
''')
seal(ev)
run(sys.executable,ev/'verify-study.py')
for f in [*ev.iterdir(),*root.iterdir()]:
 if f.is_file() and f.suffix not in ('.pdf','.zip'):
  assert not re.search(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{60,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|[?&]sig=[A-Za-z0-9%+/]{16,}|[?&]token=[^\s]{16,}|bearer [a-z0-9.\-_]{25,}|Set-Cookie:\s*\w+=|dtos_strategy=[^; ]{12,})',f.read_bytes(),re.I),f.name
with zipfile.ZipFile(root/'DTOS-2368-evidence.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for f in sorted(ev.iterdir()):
  if f.is_file():z.write(f,f.name)
for f in root.glob('*.zip'):
 with zipfile.ZipFile(f) as z:assert z.testzip() is None
for f in root.glob('*.pdf'):assert f.stat().st_size>15000 and f.read_bytes().startswith(b'%PDF')
assert all(f.stat().st_size<20000000 for f in root.iterdir())
seal(root)
git('switch','-q','-c',branch)
git('add','-f','--',path)
assert all(n.startswith(path+'/') for n in git('diff','--cached','--name-only').splitlines())
git('-c','user.name=github-actions[bot]','-c','user.email=41898282+github-actions[bot]@users.noreply.github.com','commit','-qm','Preserve build 2368 release verification, designs, inventories and independent Scout assignment')
ref=git('rev-parse','HEAD')
assert git('rev-parse','HEAD^')==merge
assert not git('ls-remote','origin','refs/heads/'+branch)
git('push','-q','origin','HEAD:refs/heads/'+branch)
print('Published',ref,flush=True)
run('git','clone','-q','--depth=1','--single-branch','-b',branch,'https://github.com/'+repo+'.git','readback')
assert run('git','rev-parse','HEAD',cwd='readback')==ref
again=Path('readback')/path
assert {x.name for x in root.iterdir()}=={x.name for x in again.iterdir()}
for f in root.iterdir():assert f.read_bytes()==(again/f.name).read_bytes()
run('sha256sum','-c','SHA256SUMS',cwd=again)
with zipfile.ZipFile(again/'DTOS-2368-evidence.zip') as z:z.extractall('checked')
run(sys.executable,'checked/verify-study.py')
print('REMOTE PASS',ref,len(list(again.iterdir())),h((again/'SHA256SUMS').read_bytes()))
