"""Independently verify the live source and public application surfaces."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

REPO = "repos/Richarddavis47/dtos/"
CANDIDATE = "fff1623d450c7c820aff35d0010974e6cd7dbd48"
TREE = "b567566906e67b1ed0d0fa8b3119fc0843aeb414"
BASE = "https://dtos.onrender.com"


def api(route):
    return json.loads(subprocess.check_output(["gh", "api", REPO + route]))


def get(path):
    req = urllib.request.Request(BASE + path, headers={"Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


main = api("commits/main")
merge = main["sha"]
pr = api("pulls/459")
assert pr["merged"] and pr["head"]["sha"] == CANDIDATE and pr["merge_commit_sha"] == merge
assert main["commit"]["tree"]["sha"] == TREE
release = api("releases/504904774")
assert release["immutable"] and not release["draft"] and release["target_commitish"] == merge
old = api("releases/tags/v1.22.153")
rollback = api("git/ref/tags/v1.22.153")["object"]
if rollback["type"] == "tag":
    rollback = api("git/tags/" + rollback["sha"])["object"]
assert old["immutable"] and not old["draft"] and old["id"] == 504619801
assert rollback["sha"] == "9b552ef8969ab43379f795087f26ec1cafed8f1a"
status, raw = get("/health/ready")
assert status == 200
ready = json.loads(raw)
assert ready["status"] == "ready" and ready["version"] == "1.22.154" and ready["build"] == 2369
assert ready["deployment"]["branch"] == "main" and ready["deployment"]["commit"] == merge
status, raw = get("/health/live")
assert status == 200
live = json.loads(raw)
assert live["status"] == "alive" and live["version"] == "1.22.154"
public = []
for path, expected in [("/welcome",200),("/account/sign-in",200),("/api/my-dtos",401),
                       ("/api/account/navigation-context",401),("/api/inspect/live/teams",401)]:
    status,_ = get(path)
    assert status == expected, (path,status)
    public.append(dict(path=path,status=status))

assets = []
for path in ("static/js/player-projections.js","static/js/contextual_navigation.js",
             "static/js/personal_rankings.js","static/css/contextual_navigation.css"):
    status, raw = get("/"+path)
    assert status == 200, (path,status)
    source = subprocess.check_output(["git","-C","/tmp/p8d/app","show",f"{CANDIDATE}:{path}"])
    assert raw == source, path
    assets.append(dict(path=path,status=status,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))

receipt = dict(verified_at=datetime.now(timezone.utc).isoformat(),ready=ready,live=live,
               addresses=public,assets=assets,tree=TREE,candidate=CANDIDATE,merge=merge,
               release=dict(id=release["id"],tag=release["tag_name"],assets=len(release["assets"]),
                            immutable=release["immutable"],url=release["html_url"]),
               rollback=dict(id=old["id"],tag=old["tag_name"],commit=rollback["sha"],assets=len(old["assets"]),url=old["html_url"]))
Path("production-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt,indent=2))
