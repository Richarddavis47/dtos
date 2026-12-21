"""Compare preserved actual application outputs and the archived reference universe."""
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

root = Path("actual")
archive=Path("archive/.task-evidence/phase-6d-2357/production/method")
base="fde8fa781eacae33c7952dec3a6e17a6eaf7de34"
head="63264b390c6e7b5c311df91e001fb0c9945bf6f0"


def read(p):
    return json.loads(p.read_text())


def identity(value):
    return tuple([value[0],value[1],tuple(value[2]),tuple(value[3])])


def payload(row,prefix=""):
    names=("status","verdict","eligible","partner","values","effects","why")
    return {k:row.get(k) for k in names}


def offered(doc):
    visible=[]
    roots=[row for group in doc["markets"] for row in group] or doc["returned"]
    for row in roots:
        visible.append(row)
        visible.extend(row.get("variants", []))
    return list(dict.fromkeys(identity(row["identity"]) for row in visible))


results=[]
reasons=[]
full_old=set()
full_new=set()
covered={}
with gzip.open(archive.parent/"inputs/reference.jsonl.gz", mode="rt", encoding="utf-8") as records:
    for line in records:
        r=json.loads(line)
        key=r["key"]
        covered[key]=dict(key=key, status=r.get("status"), old=set(),new=set())
assert len(covered)==3518

for b in sorted(root.glob(f"{base}-*.json")):
    key=b.stem[len(base)+1:]
    p=root/f"{head}-{key}.json"
    if not p.exists():continue
    old,new=read(b),read(p)
    if "search" not in old: continue
    configs=old["request"]
    assert configs==new["request"], key
    index=int(key.split("-")[0])
    bd,ad=( {identity(r["identity"]):payload(r) for r in d["assessment_records"]} for d in (old,new) )
    # Preserve one record per exact package per search, as in SearchFunnel.
    for a,d,dst,seen in ((bd,old,"old",full_old),(ad,new,"new",full_new)):
        for ident,row in a.items():
            stage=(index,*ident)
            seen.add(stage)
            key_hash=hashlib.sha256(repr((stage[0],stage[1],stage[2],list(stage[3]),list(stage[4]))).encode()).hexdigest()[:12]
            if key_hash in covered: covered[key_hash][dst].add(row.get("status"))
    left,right=offered(old),offered(new)
    before_set,after_set=set(left),set(right)
    changes=[p for p in bd.keys() & ad.keys() if bd[p]!=ad[p]]
    row=dict(search=key,league=old["league"],strategy=configs.get("strategy"),workflow=configs.get("workflow"),
             baseline_evaluated=len(old["assessment_records"]),candidate_evaluated=len(new["assessment_records"]),
             baseline_count=old["count"],candidate_count=new["count"],baseline_visible=len(left),candidate_visible=len(right),
             assessed_added=len(ad.keys()-bd.keys()),assessed_removed=len(bd.keys()-ad.keys()),assessment_changes=len(changes),
             visible_added=len(after_set-before_set),visible_removed=len(before_set-after_set),visible_order_changed=left!=right,
             baseline_elapsed=old["elapsed"],candidate_elapsed=new["elapsed"],baseline_cpu=old["cpu"],candidate_cpu=new["cpu"],
             baseline_provider_calls=old["provider_calls"],candidate_provider_calls=new["provider_calls"],
             baseline_constructions=old["funnel"].get("constructions_generated"),
             candidate_constructions=new["funnel"].get("constructions_generated"),
             baseline_limit=old["funnel"].get("evaluation_budget"),candidate_limit=new["funnel"].get("evaluation_budget"))
    results.append(row)
    for k in sorted(set(bd)|set(ad),key=str):
        if k in before_set or k in after_set:
            reasons.append(dict(search=key,identity=k,baseline=bd.get(k),candidate=ad.get(k),
                                baseline_display=k in before_set,candidate_display=k in after_set))
reference=dict(reference_exact=len(covered),baseline_intersection=sum(bool(r["old"]) for r in covered.values()),
    candidate_intersection=sum(bool(r["new"]) for r in covered.values()),
    baseline_distinct_evaluated=len(full_old),candidate_distinct_evaluated=len(full_new))
path=Path("reconciled")
path.mkdir(exist_ok=True)
if results:
    with (path/"paired-search-results.csv").open("w",newline="") as out:
        wr=csv.DictWriter(out,fieldnames=list(results[0]));wr.writeheader();wr.writerows(results)
    print("RECONCILE_RESULTS "+json.dumps(results))
print("REFERENCE_OVERLAP "+json.dumps(reference))
(path/"reference-overlap.json").write_text(json.dumps(reference,indent=2)+"\n")
(path/"visible-evaluations.json").write_text(json.dumps(reasons,indent=2)+"\n")

fields=("key","status","baseline_statuses","candidate_statuses")
with (path/"reference-cases.csv").open("w",newline="") as out:
    wr=csv.DictWriter(out,fieldnames=fields)
    wr.writeheader()
    for r in covered.values():
        wr.writerow(dict(key=r["key"],status=r["status"],
            baseline_statuses="|".join(sorted(str(x) for x in r["old"])),
            candidate_statuses="|".join(sorted(str(x) for x in r["new"]))))
print("REFERENCE_MATCHED " + json.dumps([dict(key=r["key"],historical=r["status"],baseline=sorted(r["old"]),candidate=sorted(r["new"]))
                                      for r in covered.values() if r["old"] or r["new"]]))
