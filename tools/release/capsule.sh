#!/usr/bin/env bash
# Run from the clean application checkout. All launcher files belong to the policy tree.
set -euo pipefail
tools=$(cd "$(dirname "$0")" && pwd -P)
request="$tools/../../.github/independent-request.json"
role=${1:?primary or secondary}
[[ "$role" == primary || "$role" == secondary ]]
test "$GITHUB_RUN_ATTEMPT" = 1
test "$(git rev-parse HEAD)" = "$(jq -er .candidate "$request")"
test "$(git rev-parse 'HEAD^{tree}')" = "$(jq -er .tree "$request")"
test -z "$(git status --porcelain)"
test ! -e .validation
# Extract only the two audited heredocs, never execute workflow text from the application.
python3 - "$tools" <<'PY'
from pathlib import Path
from textwrap import dedent
import sys
flow=(Path(sys.argv[1]).parents[1]/'.github/workflows/canonical-release-recovery.yml').read_text()
for path in ('runner.py','observer/sitecustomize.py'):
    target=Path('.validation/canonical-release')/path
    target.parent.mkdir(exist_ok=True,parents=True)
    start="cat > "+str(target)+" <<'PY'\n"
    assert flow.count(start)==1
    target.write_text(dedent(flow.split(start)[1].split('\n          PY\n')[0])+'\n')
PY
mkdir -p .validation/{canonical-build,canonical-fixture}
cp requirements.txt requirements-validation.txt .validation/canonical-build/
image_digest=sha256:c6f0b5b3a167963de3cc7cd97fe1a5d07105c8d27f47507ab31d648b533b05c7
image_ref="docker.io/library/python@$image_digest"
pull_log=.validation/canonical-release/base-image-pull.log
if ! docker pull "$image_ref" 2>&1 | tee "$pull_log"; then
  # The public cache serves the same pinned Python 3.14.3 Bookworm manifest.
  grep -Eiq '429 Too Many Requests|toomanyrequests:|unauthorized: incorrect username or password' "$pull_log"
  image_ref="mirror.gcr.io/library/python@$image_digest"
  docker pull "$image_ref"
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
docker build --file .validation/canonical-build/Dockerfile --tag dtos-canonical-release:validation .validation/canonical-build 2>&1 | tee .validation/canonical-release/image-build.log
docker run --rm dtos-canonical-release:validation sh -c 'python --version && chromium --version && python -m pip check' | tee .validation/canonical-release/environment.txt

out="$PWD/.validation/canonical-release"
image=$(docker image inspect dtos-canonical-release:validation -f '{{.Id}}')
docker run --rm --network none "$image" sh -ec 'python -m pip freeze --all | sort; chromium --version; dpkg-query -W | sort' > "$out/dependencies.txt"
sha256sum requirements*.txt > "$out/inputs.txt"
name="canonical-$role-$GITHUB_RUN_ID"
function retire_capsule() { docker rm -f "$name" >/dev/null || true; }
trap retire_capsule EXIT
status=0
docker run --name "$name" --init --cgroupns private --memory 2g --memory-swap 2g --cpus 2 --network none \
    -v "$PWD:/app" -v "$out:/output" -v "$PWD/.validation/canonical-fixture:/fixture" \
    -v "$tools/cgroup_witness.py:/witness.py:ro" -e DTOS_EXPECTED_HEAD="$(git rev-parse HEAD)" \
    "$image" python /witness.py || status=$?
docker inspect "$name" | jq '.[0] | {Image,Id,State,limits:(.HostConfig | {Memory,MemorySwap,NanoCpus,NetworkMode,CgroupnsMode})}' > "$out/docker.json"
docker logs "$name" > "$out/container.log" 2>&1
docker rm "$name"
trap - EXIT
test "$status" = 0
test -z "$(git status --porcelain)"
python3 - "$role" "$request" "$out" "$image_digest" <<'PY'
import hashlib,json,os,sys,time
from pathlib import Path
role,request,folder,base=sys.argv[1:]
out=Path(folder)
sha=lambda b:hashlib.sha256(b).hexdigest()
row=dict(role=role,run=int(os.environ["GITHUB_RUN_ID"]),source=os.environ["GITHUB_SHA"],
         machine=sha(Path("/proc/sys/kernel/random/boot_id").read_bytes()),
         base=base,request=sha(Path(request).read_bytes()),retired=time.time(),
         files={str(p.relative_to(out)):sha(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()})
(out/"execution.json").write_text(json.dumps(row,sort_keys=True))
PY
