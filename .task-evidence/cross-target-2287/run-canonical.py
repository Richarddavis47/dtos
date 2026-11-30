"""Local exact-source canonical runner and separately labeled narrow replay."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap

root = Path("/dev/shm/dtos-2287-canonical")
root.mkdir(exist_ok=True)
record = Path(__file__).resolve().parent
app = Path("/workspace/dtos-cross-target-2287")
repo = Path("/workspace/dtos/.git")
source = json.loads((record / "source-final.json").read_text())
image = "sha256:1a3e9ba88bc83d060dc63f1bba45ff0c4473f96da4bcd8db31c3b2609d8c7f93"
toolchain = "sha256:da2020c853b4c769eadb51c130e7a85938710b66cb866c43661a9dfb44ac5fe4"
toolchain_root = Path("/workspace/2286-walk-away/toolchain-root.txt").read_text().strip()
assert toolchain_root.startswith("/var/lib/docker/vfs/dir/")
mounts = [part for location in ("/usr/local","/usr/bin","/usr/lib","/usr/share","/etc/chromium.d","/etc/fonts")
          for part in ("--mount", f"type=bind,source={toolchain_root}{location},target={location},readonly")]
environment = ["-e","PYTHONDONTWRITEBYTECODE=1","-e","PYTHONUNBUFFERED=1",
               "-e","PIP_DISABLE_PIP_VERSION_CHECK=1","-e","DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium"]

def run(*args):
    return subprocess.check_output(args, text=True).strip()

def save(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")

mode = sys.argv[1]
assert mode in {"focus-rebuild", "full"}
assert run("git", "-C", str(app), "rev-parse", "HEAD") == source["candidate"]
assert run("git", "-C", str(app), "rev-parse", "HEAD^{tree}") == source["tree"]
assert not run("git", "-C", str(app), "status", "--porcelain")
assert not run("docker", "ps", "-q"), "Wait for focused validation to finish before the full local run."
cotenants = []
assert shutil.disk_usage("/dev/shm").free > 8 * 1024**3 + 256 * 1024**2
assert shutil.disk_usage(root).free >= 2_147_483_648
out = root / mode
(out / "observer").mkdir(parents=True)
scratch = Path(tempfile.mkdtemp(prefix=f"dtos-2287-{mode}-", dir="/dev/shm"))
workflow = (app / ".github/workflows/canonical-release-recovery.yml").read_text()
hashes = {}
for name, expected in {"runner.py":"574308d9f64252575970aa19ce113f603ccb9927f2c6a523e8c228869fd37cac",
                       "observer/sitecustomize.py":"3f43288a099e49a3ed2dea36f977b596707589eaefd2656b40a3b9c6533be2d4"}.items():
    marker = "          cat > .validation/canonical-release/" + name + " <<'PY'\n"
    assert workflow.count(marker) == 1
    content = textwrap.dedent(workflow.split(marker, 1)[1].split("\n          PY\n", 1)[0]) + "\n"
    assert hashlib.sha256(content.encode()).hexdigest() == expected
    if mode == "focus-rebuild" and name == "runner.py":
        full_entry = '[sys.executable, "-m", "tools.validation.validate_release"],'
        assert content.count(full_entry) == 1
        content = content.replace(full_entry, '[sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_rebuild_discovery_browser.py", "-v"],')
    (out / name).write_text(content)
    hashes[name] = hashlib.sha256(content.encode()).hexdigest()
args = ["docker", "create", "--name", f"dtos-2287-suite-final-{mode}", "--init", "--memory=2g", "--memory-swap=2g",
        "--cpus=2", "--network=none", "--user=1000:1000", *mounts, *environment,
        "-e", "HOME=/tmp", "-e", "DTOS_EXPECTED_HEAD=" + source["candidate"],
        "-e", "DTOS_EXPECTED_TREE=" + source["tree"], "-e", "DTOS_EXPECTED_TEST_COUNT=" + str(source["expected_test_count"]),
        "-v", f"{app}:/app", "-v", f"{repo}:{repo}:ro", "-v", f"{out}:/output", "-v", f"{scratch}:/fixture",
        "-w", "/app", image, "python", "/output/runner.py"]
identity = run(*args)
save(out / "invocation.json", {
    "command": args, "container": identity, "mode": mode, "candidate": source["candidate"], "tree": source["tree"],
    "cotenants": cotenants, "scratch": str(scratch), "scratch_free_before": shutil.disk_usage(scratch).free, "file_hashes": hashes,
    "toolchain": run("docker", "image", "inspect", toolchain, "--format", "{{.Id}}"),
    "disk_available_after_create": shutil.disk_usage(root).free,
    "daemon": run("docker", "info", "--format", "{{.Driver}} {{.CgroupDriver}} {{.CgroupVersion}}"),
})
assert shutil.disk_usage(record).free >= 640 * 1024**2
assert shutil.disk_usage(scratch).free > 8 * 1024**3
run("docker", "start", identity)
print(identity, flush=True)
code = int(run("docker", "wait", identity))
(out / "container-exit.txt").write_text(f"{code}\n")
save(out / "container-state.json", json.loads(run("docker", "inspect", "--format", "{{json .State}}", identity)))
with (out / "container-original.log").open("wb") as log:
    subprocess.run(["docker", "logs", identity], stdout=log, stderr=subprocess.STDOUT, check=True)
print(mode, code, flush=True)
shutil.copytree(out, record / "local-canonical", copy_function=shutil.copy2)
sys.exit(code)
