"""Aggregate read-only coverage check against the public production feed definitions."""
import csv,io,json,hashlib,datetime
import httpx
from src.core.data_platform import provider_activation as p
now=datetime.datetime.now(datetime.timezone.utc)
report={"retrieved":str(now),"scope":"Public source shape only, no league ownership or private prices"}
for name,url in (("FantasyCalc",p.FANTASYCALC_URL),("crosswalk",p.DYNASTYPROCESS_IDS_URL),("DynastyProcess",p.DYNASTYPROCESS_VALUES_URL)):
    info=report[name]={}
    try:
        r=httpx.get(url,timeout=25)
        info["status"]=r.status_code
        if r.status_code!=200:continue
        info.update(bytes=len(r.content),sha256=hashlib.sha256(r.content).hexdigest())
        if name=="FantasyCalc":
            vals=[(v.get("player") or {}).get("sleeperId") for v in r.json() if (v.get("player") or {}).get("position")!="PICK" and v.get("value") is not None]
        else:
            info["bom"]=r.content.startswith(b"\xef\xbb\xbf")
            rows=list(csv.DictReader(io.StringIO(r.text.lstrip("\ufeff"))))
            if name=="crosswalk":
                cols=("fantasypros_id","sleeper_id")
                info["unique_mappings"]=len(p.market_identity_map(rows))
            else:
                cols=("fp_id",)
                info["day_precision"]=sum(len(v.get("scrape_date") or "")==10 for v in rows if v.get("value_2qb"))
            vals=[item.get(c) for c in cols for item in rows]
        info.update(fields=len(vals),padded=sum(str(v).strip()!=str(v) for v in vals if p._source_id(v)),unmapped_fields=sum(not p._source_id(v) for v in vals))
    except Exception as e: info["blocked"]=type(e).__name__
print(json.dumps(report,indent=2))
