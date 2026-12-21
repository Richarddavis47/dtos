"""Independent envelope around the reviewed canonical runner, inside its cgroup."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

CG = Path("/sys/fs/cgroup")
OUT = Path("/output")


def snapshot():
    cpu, period = map(int, (CG / "cpu.max").read_text().split())
    events = {k: int(v) for k, v in (line.split() for line in
              (CG / "memory.events").read_text().splitlines())}
    row = dict(time=time.time(), limit=int((CG / "memory.max").read_text()),
               swap=int((CG / "memory.swap.max").read_text()), cpu=cpu, period=period,
               peak=int((CG / "memory.peak").read_text()), events=events)
    if (row["limit"] != 2**31 or row["swap"] or cpu != 2 * period
            or events["oom"] or events["oom_kill"]):
        raise RuntimeError("Canonical cgroup invalid")
    return row


def main():
    start = snapshot()
    group = Path("/proc/self/cgroup").read_text().strip()
    if group != "0::/":
        raise RuntimeError("A private cgroup v2 namespace is required")
    launch = subprocess.Popen([sys.executable, "/output/runner.py"])
    members = {}
    observed = set()
    samples = 0
    while True:
        pids = {int(p) for p in (CG / "cgroup.procs").read_text().split()}
        for pid in pids:
            try:
                proc = Path("/proc") / str(pid)
                if (proc / "cgroup").read_text().strip() != group:
                    raise RuntimeError("Process moved between groups")
                name = (proc / "comm").read_text().strip()
            except (FileNotFoundError, ProcessLookupError):
                continue
            members.setdefault(name, pid)
            if name.startswith("python"):
                observed.add(pid)
        samples += 1
        if launch.poll() is not None:
            break
        time.sleep(.25)
    for _ in range(40):
        alive = set(map(int, (CG / "cgroup.procs").read_text().split())) - {1, os.getpid()}
        if not alive:
            break
        time.sleep(.1)
    record = dict(start=start, finish=snapshot(), group=group, members=members,
                  python_pids=sorted(observed), samples=samples, residual=sorted(alive),
                  runner=launch.pid, exit_code=launch.returncode)
    (OUT / "cgroup-proof.json").write_text(json.dumps(record))
    if launch.returncode or alive:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
