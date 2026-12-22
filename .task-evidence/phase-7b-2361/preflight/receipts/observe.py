import json, os, subprocess, sys, time, pathlib
from datetime import datetime, timezone
path=pathlib.Path("/sys/fs/cgroup")
def value(k): return (path/k).read_text().strip()
def stamp(): return datetime.now(timezone.utc).isoformat()
def snapshot():
 result={k:value(k) for k in ["memory.max","memory.swap.max","memory.peak","cpu.max","memory.events","memory.swap.current"]}
 quota,period=map(int,result["cpu.max"].split())
 ev=dict(line.split() for line in result["memory.events"].splitlines())
 assert quota==2*period and period>0 and result["memory.max"]=="2147483648" and result["memory.swap.max"]=="0" and result["memory.swap.current"]=="0",result
 assert 0 < int(result["memory.peak"])<=2147483648 and int(ev["oom"])==int(ev["oom_kill"])==0,result
 assert set(os.listdir("/sys/class/net"))=={"lo"}
 return result
initial=snapshot()
start=stamp()
members={}
process=subprocess.Popen(sys.argv[1:])
def observe():
 group=pathlib.Path("/proc/self/cgroup").read_text()
 for pid in value("cgroup.procs").split():
    proc=pathlib.Path("/proc")/pid
    try:
       kind=(proc/"comm").read_text().strip()
       if (proc/'exe').resolve(strict=True).name=='node':kind='node'
       actual=(proc/"cgroup").read_text()
    except (FileNotFoundError,ProcessLookupError):continue
    assert actual==group
    members.setdefault(kind,[]); bucket=members[kind]
    if pid not in bucket and len(bucket)<50:bucket.append(pid)
while process.poll() is None:
 observe()
 time.sleep(.045)
end=stamp()
observed=snapshot()
others=set(value("cgroup.procs").split())-{str(os.getpid()),"1"}
p=pathlib.Path(os.environ["DTOS_RECEIPT"])
r=dict(schema=1,location="github-hosted",repository=os.environ["RECEIPT_REPO"],run=int(os.environ["RECEIPT_RUN"]),attempt=int(os.environ["RECEIPT_ATTEMPT"]),job=os.environ["RECEIPT_JOB"],workflow_commit=os.environ["RECEIPT_SHA"],source=os.environ["DTOS_EXPECTED_HEAD"],tree=os.environ["DTOS_EXPECTED_TREE"],started=start,finished=end,before=initial,after=observed,cgroup=pathlib.Path("/proc/self/cgroup").read_text(),members=members,remaining=sorted(others),command=sys.argv[1:],exit_code=process.returncode,passed=process.returncode==0 and not others)
p.write_text(json.dumps(r,indent=2)+"\n")
print("DTOS_SUPPLEMENT",r,flush=True)
assert r["passed"],r

