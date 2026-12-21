# Original release recovery • build 2359

**Hold PR 448 until the original local run passes.** The application and production branches are untouched. PR 449 is suspended and left unmerged. No additional reviewer, alternative policy or second hosted run is required. The original publisher still explicitly verifies local-canonical/ evidence independently of the hosted original.

## Recovered cause and correction

All three releases used Docker create with the identical cached Linux amd64 image, runner and observer. The Linux cgroup enforced memory. The immutable invocation requested 2 GiB memory and 2 GiB combined memory and swap, two CPUs, network none, a disposable 9 GiB /fixture tmpfs, UID 1000:1000 and separate /dev/shm paths. The earlier recovery script bound the fixture to disk. That can fail the greater-than-8-GiB free-space assertion on a small disk. It cannot explain a missing kernel controller. [Original archive inventory](https://github.com/Richarddavis47/dtos/actions/runs/50904503562) and [original command readback](https://github.com/Richarddavis47/dtos/actions/runs/50904655504) verified downloaded bytes against the earlier checksum receipts.

| Build | Tests | Kernel peak in bytes | Exit | OOM |
|---|---:|---:|---:|---:|
|2356|5,062|1,983,598,592|0|0|
|2357|5,069|1,652,076,544|0|0|
|2358|5,075|2,021,945,344|0|0|

Read [the runbook](RUNBOOK.md) and [the exact historical receipts](historical.json). [The isolated helper](restore-2359.sh) prepares the same runner and verifies the browser and kernel limits before a local run. [First probe](https://github.com/Richarddavis47/dtos/actions/runs/50905018142) treated the Playwright process name MainThread as a missing Node executable. [Corrected probe](https://github.com/Richarddavis47/dtos/actions/runs/50905228584) confirmed the actual executable and group, kernel peak 301,649,920 B, 2 GiB, zero swap, two CPUs, no OOM or kills and container exit 0. This was a hosted helper test with a rebuilt image, not a full or local validation.

The selected machine failed to start on 2026-12-21 UTC. The execution service returned “exec-server connection attempt failed: environment unavailable: managed environment readiness timed out” and the task binding reported a failed executor capability query. The separate status snapshot still showed starting, offline, zero exposed capabilities and no retained network diagnostic capture. Source and latest configuration versions matched. No local process or cgroup was observable. A rootless daemon, a specific provisioning change and an incorrect user setting remain unproven. The immediate obstacle is access to a running local executor.

## Preserved state

[Read-only verification](https://github.com/Richarddavis47/dtos/actions/runs/50905788397) confirmed immutable release v1.22.143, 23 assets, 2358 ready and live on fde8fa781eacae33c7952dec3a6e17a6eaf7de34. Render reported dep-dckdeie7bikc7381ak10 live. Three served Trade assets matched Git blobs, public pages returned 200 and both unauthenticated API calls returned 401. This verification rehashed the recovery and prior-attempt archives for each version. Prior all-attachment receipts remain in the historical evidence.

[PR 448](https://github.com/Richarddavis47/dtos/pull/448) remains draft at 63264b390c6e7b5c311df91e001fb0c9945bf6f0, tree 77d11456501fc72f23019b1fad54afdd034a807f. Thirteen required jobs passed across Actions runs 50805460958, 50805460983, 50805460982 and 50805460996. The 5,087-test hosted original and all ten gates remain independent of the missing local validation. Retain [visual evidence](../validation-policy/standing.zip) and [paired benchmark results](../completion). Disregard the now suspended approval route in previous handoffs.

Remaining work includes the full local canonical, original supplemental gates, final exact-source and expiry checks, original guarded publisher, merge, release, deployment, signed-in verification and repository synchronization. No production 2359 result exists. [Scout instructions](SCOUT_HANDOFF.md).
