set -euo pipefail
mkdir -p candidate/.validation/canonical-build candidate/.validation/canonical-release freeze results bench
cp candidate/requirements*.txt candidate/.validation/canonical-build/
test "$(git -C candidate rev-parse 'HEAD^{tree}')" = 77d11456501fc72f23019b1fad54afdd034a807f
(cd candidate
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
docker build --file .validation/canonical-build/Dockerfile --tag dtos-2359-replay:validation .validation/canonical-build 2>&1 | tee .validation/canonical-release/image-build.log
docker run --rm dtos-2359-replay:validation sh -c 'python --version && chromium --version && python -m pip check' | tee .validation/canonical-release/environment.txt

)
docker image inspect dtos-2359-replay:validation -f '{{.Id}}' > results/image.txt
docker run --rm --network none dtos-2359-replay:validation python -m pip freeze > results/dependencies.txt
mkdir -p results/shots
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp --init --network none --memory 2g --memory-swap 2g --cpus 2 -v "$PWD/candidate:/app" -v "$PWD/results:/output" -e DTOS_DEPTH_SCREENSHOTS=/output/shots -e DTOS_TRADE_RESTORATION_EVIDENCE=/output/shots -e DTOS_PARTNER_HISTORY_EVIDENCE=/output/shots -e PYTHONPATH=/app dtos-2359-replay:validation bash -c '
python -m unittest -v tests/test_{trade_endorsement_integrity,trade_actionability,trade_conditional_summary,trade_strategy_state,projection_coverage_integrity}.py
rc=$?
for f in memory.max memory.swap.max memory.peak cpu.max memory.events; do echo $f;cat /sys/fs/cgroup/$f;done
exit $rc' 2>&1 | tee results/controls.log

cat >results/corrected.py <<'PY'
from pathlib import Path
import csv,runpy
controls=[("Arkham WR",dict(kr_yd=20,pr_yd=4,rec=3,rec_yd=40),dict(kr_yd=.025,pr_yd=.025,rec=1,rec_yd=.1),"WR",7.6),("TE premium",dict(rec=3,rec_yd=40),dict(rec=1,bonus_rec_te=1,rec_yd=.1),"TE",10),("Arkham RB",dict(rec=3,rec_yd=40),dict(rec=1,bonus_rec_rb=.5,rec_yd=.1),"RB",8.5),("Granite sparse QB",dict(def_kr_yd=12),dict(pass_yd=.04),"QB",None),("Zero",dict(pass_yd=0),dict(pass_yd=.04),"QB",0),("Negative",dict(pass_int=1),dict(pass_int=-2),"QB",-2),("D/ST only",dict(def_kr_yd=10,kr_yd=20),dict(def_kr_yd=.2,kr_yd=.02),"DEF",2),("Attempts only do not prove misses",dict(fga=2,fgm=1),dict(fgmiss=-1,fgm=3),"K",3),("Disjoint band",dict(fgmiss_30_39=1,fgm=1),dict(fgmiss=-1,fgm=3),"K",2),("Aggregate precedence",dict(fgmiss=0,fgmiss_30_39=1,fgm=1),dict(fgmiss=-1,fgm=3),"K",3)]
with open('results/points.csv','w') as f:
 c=csv.writer(f);c.writerow(['case','inputs','settings','role','expected','2352','2359'])
 models=[runpy.run_path(d+'/src/core/projection_intelligence/scoring.py')['fantasy_points'] for d in ['old','candidate']]
 for name,s,r,p,y in controls:
    vals=[m(s,r,p) for m in models];c.writerow([name,s,r,p,y,*vals]);print("SCORE",name,y,vals)

PY
python results/corrected.py