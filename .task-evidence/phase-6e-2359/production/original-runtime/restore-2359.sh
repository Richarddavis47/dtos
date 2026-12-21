#!/usr/bin/env bash
# External recovery utility for PR 448. Run in a clean, disposable checkout only.
set -euo pipefail
mode=${1:-probe}
[[ "$mode" = probe || "$mode" = canonical ]]
if [[ "$mode" = canonical && -n "${GITHUB_ACTIONS:-}" ]]; then
  echo "Use this launcher locally for canonical validation." >&2; exit 2
fi
app=$(pwd -P)
head=63264b390c6e7b5c311df91e001fb0c9945bf6f0
tree=77d11456501fc72f23019b1fad54afdd034a807f
test -d .git
test "$(git rev-parse HEAD)" = "$head"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
test -z "$(git status --porcelain)"
scratch=${DTOS_LOCAL_SCRATCH:-/dev/shm}
df -h . "$scratch"
df -i . "$scratch"
date -u
id
uname -sr
for name in cgroup.controllers cgroup.subtree_control memory.max memory.current memory.swap.max cpu.max; do
  if test -r "/sys/fs/cgroup/$name"; then echo "$name"; cat "/sys/fs/cgroup/$name"; fi
done
unset DOCKER_HOST DOCKER_CONTEXT DOCKER_TLS DOCKER_TLS_VERIFY DOCKER_CERT_PATH
engine=()
for sock in /var/run/docker.sock /run/codex-docker/docker.sock; do
  if test -S "$sock" && docker --host="unix://$sock" info --format 'Server={{.ServerVersion}} Cgroup={{.CgroupVersion}} Driver={{.CgroupDriver}} Security={{json .SecurityOptions}}'; then
    engine=(docker --host="unix://$sock")
    echo "Managed endpoint $sock"
    break
  fi
done
if (( ${#engine[@]} == 0 )); then echo 'No available managed local socket' >&2; exit 2; fi
work=$(mktemp -d "$scratch/dtos-2359-XXXXXXXX")
echo "Preserve $work and the checkout"
mkdir -p "$work"/{validation,tmp,proof,local-canonical/observer}
mkdir -p "$app/.validation"
test -z "$(git status --porcelain)"
python3 - "$work" <<'PY'
from pathlib import Path
import sys,textwrap,hashlib
root=Path(sys.argv[1])/'local-canonical'
source=Path(".github/workflows/canonical-release-recovery.yml").read_text()
for name,digest in {"runner.py":"574308d9f64252575970aa19ce113f603ccb9927f2c6a523e8c228869fd37cac","observer/sitecustomize.py":"3f43288a099e49a3ed2dea36f977b596707589eaefd2656b40a3b9c6533be2d4"}.items():
    marker="cat > .validation/canonical-release/"+name+" <<'PY'\n"
    assert source.count(marker)==1
    data=(textwrap.dedent(source.split(marker)[1].split("\n          PY\n")[0])+"\n").encode()
    assert hashlib.sha256(data).hexdigest()==digest,name
    (root/name).write_bytes(data)
    print(name,digest)
PY
cat > "$work/proof/check.py" <<'PY'
"""Runs inside a disposable original-format container. No network or live application data."""
from pathlib import Path
import json, os, subprocess, shutil, sys
from playwright.sync_api import sync_playwright

def read(name):
    return (Path("/sys/fs/cgroup") / name).read_text().strip()

def sample():
    data = {key:read(key) for key in ("memory.max","memory.swap.max","memory.peak","cpu.max","memory.events")}
    print(json.dumps(data), flush=True)
    quota,period = map(int,data["cpu.max"].split())
    events=dict(s.split() for s in data["memory.events"].splitlines())
    if (int(data["memory.max"])!=2147483648 or int(data["memory.swap.max"])!=0 or
        quota!=period*2 or period<=0 or int(data["memory.peak"])>2147483648 or
        any(int(events[k]) for k in ("oom","oom_kill"))):
        raise RuntimeError("Container limits failed")

sample()
print("runtime",sys.version,"uid",os.getuid(),"fixture_free",shutil.disk_usage("/fixture").free)
assert sys.version_info[:3]==(3,14,3)
assert shutil.disk_usage("/fixture").free>8*1024**3
assert subprocess.check_output(["git","-c","safe.directory=/app","rev-parse","HEAD"],text=True).strip()==os.environ["DTOS_EXPECTED_HEAD"]
assert subprocess.check_output(["git","-c","safe.directory=/app","rev-parse","HEAD^{tree}"],text=True).strip()==os.environ["DTOS_EXPECTED_TREE"]
for path in ("/tmp","/fixture","/output","/app/.validation"):
    import tempfile
    with tempfile.TemporaryFile(dir=path) as f: f.write(b"write check")
with sync_playwright() as browser_api:
    browser=browser_api.chromium.launch(executable_path="/usr/bin/chromium", headless=True)
    try:
        page=browser.new_page()
        page.set_content("<title>local preflight</title>")
        assert page.title()=="local preflight"
        with subprocess.Popen([sys.executable,"-c","import time; time.sleep(1)"]) as child:
            group=Path("/proc/self/cgroup").read_text()
            seen={}
            for pid in read("cgroup.procs").split():
                try:
                    proc=Path("/proc")/pid
                    name=(proc/"comm").read_text().strip()
                    if name=="MainThread":
                        exe=os.readlink(proc/"exe")
                        print("MainThread executable",exe)
                        name=Path(exe).name
                    assert (proc/"cgroup").read_text()==group
                    seen[int(pid)]=name
                except (FileNotFoundError,ProcessLookupError):
                    continue
            print("observed",json.dumps(seen),flush=True)
            assert child.pid in seen and os.getpid() in seen
            assert "chromium" in seen.values() and "node" in seen.values()
            assert child.wait()==0
    finally:
        browser.close()
sample()
print("Browser and subprocess preflight only")
PY
image=sha256:b4157def8fcddc11980e2809c3b26372db9004555e7d06786085a3a3a8602687
if ! "${engine[@]}" image inspect "$image" >/dev/null 2>&1; then
  if [[ ${DTOS_BUILD_PINNED:-0} != 1 ]]; then
    echo 'Historical image absent. Set DTOS_BUILD_PINNED=1 for a separate workflow rebuild.' >&2; exit 3
  fi
  (
    cd "$work"
    mkdir -p .validation/{canonical-build,canonical-release}
    cp "$app"/requirements{,-validation}.txt .validation/canonical-build/
    function run_managed_docker() { "${engine[@]}" "$@"; }
image_digest=sha256:c6f0b5b3a167963de3cc7cd97fe1a5d07105c8d27f47507ab31d648b533b05c7
image_ref="docker.io/library/python@$image_digest"
pull_log=.validation/canonical-release/base-image-pull.log
if ! run_managed_docker pull "$image_ref" 2>&1 | tee "$pull_log"; then
  # The public cache serves the same pinned Python 3.14.3 Bookworm manifest.
  grep -Eiq '429 Too Many Requests|toomanyrequests:|unauthorized: incorrect username or password' "$pull_log"
  image_ref="mirror.gcr.io/library/python@$image_digest"
  run_managed_docker pull "$image_ref"
fi
echo "Resolved Python image: $image_ref"
printf 'FROM %s\n' "$image_ref" > .validation/canonical-build/Dockerfile
cat >> .validation/canonical-build/Dockerfile <<'DOCKER'
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium
RUN apt-get update && apt-get install -y --no-install-recommends chromium git && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-validation.txt /build/
RUN python -m pip install --no-cache-dir -r /build/requirements-validation.txt
WORKDIR /app
DOCKER
run_managed_docker build --file .validation/canonical-build/Dockerfile --tag "dtos-2359-recovery:${work##*/}" .validation/canonical-build 2>&1 | tee .validation/canonical-release/image-build.log

  )
  image=$("${engine[@]}" image inspect "dtos-2359-recovery:${work##*/}" -f '{{.Id}}')
  echo "New image from pinned workflow, separate from previous image"
fi
echo "$image"
user="$(id -u):$(id -g)"
run_stage() {
  local stage=$1 out=$2 program=$3
  local prefix="$work/$stage" id rc
  local args=(create --name "${work##*/}-$stage" --init --memory 2g --memory-swap 2g --cpus 2 --network none
    --user "$user" -e HOME=/tmp -e "DTOS_EXPECTED_HEAD=$head" -e "DTOS_EXPECTED_TREE=$tree"
    -e DTOS_EXPECTED_TEST_COUNT=5087 -v "$app:/app" -v "$out:/output"
    --tmpfs /fixture:rw,size=9663676416,mode=1777 -v "$work/tmp:/tmp" -v "$work/validation:/app/.validation"
    -w /app "$image" python "$program")
  printf '%q ' "${engine[@]}" "${args[@]}" > "$prefix.command"
  id=$("${engine[@]}" "${args[@]}")
  echo "$id" | tee "$prefix.id"
  "${engine[@]}" start "$id"
  rc=$("${engine[@]}" wait "$id")
  "${engine[@]}" logs "$id" > "$prefix.log" 2>&1
  "${engine[@]}" inspect -f '{{json .State}}' "$id" | tee "$prefix.state"
  "${engine[@]}" inspect -f '{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}} {{.HostConfig.NanoCpus}} {{.HostConfig.NetworkMode}}' "$id" > "$prefix.flags"
  "${engine[@]}" rm "$id" > "$prefix.removed"
  tail -n 18 "$prefix.log"
  test "$rc" = 0
  grep -Fx '2147483648 2147483648 2000000000 none' "$prefix.flags"
  python3 - "$prefix.state" <<'PY'
import sys,json
state=json.load(open(sys.argv[1]))
assert state['ExitCode']==0 and not state['OOMKilled'] and state['Status']=='exited'
PY
}
run_stage probe "$work/proof" /output/check.py
if [[ "$mode" = canonical ]]; then
  run_stage full "$work/local-canonical" /output/runner.py
  test -z "$(git status --porcelain)"
  (cd "$work/local-canonical" && sha256sum --quiet -c SHA256SUMS)
  python3 - "$work/local-canonical" "$head" "$tree" <<'PY'
import sys,json,collections
from pathlib import Path
p=Path(sys.argv[1])
r=json.loads((p/"result.json").read_bytes())
assert r["passed"] and r["head"]==sys.argv[2] and r["tree"]==sys.argv[3]
assert r["cgroup_limit"]==2**31 and 0<r["kernel_peak"]<=2**31
mem=r["final_memory"]["cgroup_memory_events"]
assert mem["oom"]==mem["oom_kill"]==0 and r["process_cleanup"]["validator_reaped"]
events=collections.Counter(json.loads(s)["event"] for s in (p/"tests.jsonl").read_text().splitlines())
assert events["start"]==events["stop"]==5087 and not any(events[k] for k in ("failure","error","skip"))
gates=[json.loads(l) for l in (p/"canonical-trace.jsonl").read_text().splitlines()]
done=[g["return_code"] for g in gates if g["event"]=="validation_child_completed"]
assert done==[0]*10 and any(g["event"]=="validator_final_summary" and g["gates"]==10 for g in gates)
print(events,r["kernel_peak"],"Full local result requires the original publisher checks.")
PY
fi
