"""No customer data. Replay the public current feed through canonical selection."""
import asyncio,collections,json,httpx,datetime,hashlib
from src.core.data_platform.provider_activation import refresh_public_market
from src.core.valuation.calibration import cached_market_facts
from src.core.valuation.normalization import prepare_market_normalization
from services.franchise_value import instant,point
checks=[]
async def record(response):
    checks.append({"source":response.request.url.host,"status":response.status_code,"sha256":hashlib.sha256(await response.aread()).hexdigest()})
import subprocess,tempfile,runpy
baseline="fef4797cf6c258f432cbbe29e0bc3ba5a015dc35"
with tempfile.NamedTemporaryFile(suffix=".py") as src:
    src.write(subprocess.check_output(["git","show",baseline+":services/franchise_value.py"]))
    src.flush()
    before=runpy.run_path(src.name)["point"]
async def run():
    async with httpx.AsyncClient(timeout=30,event_hooks={"response":[record]}) as c:
        return await refresh_public_market(c)
market=asyncio.run(run())
prepare_market_normalization(market)
now=datetime.datetime.now(datetime.timezone.utc)
p=market['providers']
ids=set().union(*(v for v in p.values()))
facts=cached_market_facts(market,ids)
counts=collections.Counter()
for f in facts.values():
    counts["identity"]+=1
    if f.value is None: counts["no_price"]+=1;continue
    counts["has_quote"]+=1
    old=before(f.value,f.evidence_coverage,f.source_times,now)
    if old is not None: counts["baseline_priced"]+=1
    available=point(f.value,f.evidence_coverage,f.source_times,now)
    if old is not None and old!=available:counts["lost_or_repriced"]+=1
    if old is None and available is not None:counts["unblocked"]+=1
    if available is None:
        counts["missing_or_outside_30_days"]+=1;continue
    counts["dated_price"]+=1
    counts["+ ".join(f.evidence_coverage)]+=1
    if any(t.get("source_updated_at") and not instant(t["source_updated_at"]) for t in f.source_times):
        counts["calendar_date_recovered"]+=1
    if available==0:counts["verified_zero"]+=1
print(json.dumps(dict(baseline=baseline,source="Public player quotes, no ownership assertion",at=str(now),receipts=checks,matched={k:len(v) for k,v in p.items()},days=collections.Counter(v.get("source_updated_at") for v in p.get("DynastyProcess",{}).values()),counts=counts),indent=2))
