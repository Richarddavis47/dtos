# Resume DTOS Phase 1 validation and release

The exact application identity and draft PR are in source.json. Production baseline is v1.22.128 build 2343, commit 3c1e34cf77d9f90ce473b1087cdd73be22d880ff. The planned release is v1.22.129 build 2344. Keep the application checkout at the candidate head.

The earlier candidate `0b5e04c6` completed 4,984 hosted tests with one identity assertion failure. Restore from the later candidate `26eb4626`. Its capped 29-test result already passes that exact existing assertion and the new cold-name control. The previous hosted results and stopped local trace are separate under `prior-attempts/hosted-identity-0b5e04c6`. The new exact hosted runs are 49970414102 for canonical and 49970414051 for Product Browser. Do not retry or reuse the older candidate's gates.

The running local container is recorded in canonical-invocation.json. The original output directory is local-canonical. Follow validation-progress-original.jsonl and inspect Docker state. If the launcher disconnects, attach to the existing container with recover-local-controller.py. That script checks its exact source, cgroup and recorded mount and waits for the original job. It does not launch a test. Keep any prior local launch, resource failure, stopped candidate or hosted attempt under prior-attempts.

The exact hosted checks are on PR #433. The controller can recover from saved metadata. It waits for all 13 named jobs, downloads all 15 original zip artifacts and applies the native guard. Downloaded compressed bytes must match the original Actions checksums. A transient bootstrap issue needs diagnosis and an original log before retrying. Failed and cancelled attempts stay distinct from final validation.

The isolated publisher code is in /workspace/release2344/publisher-stage. Do not publish without both full canonical passes, all native/resource/browser receipts, finalized guarded preparation and a reconciliation of candidate tree, PR merge tree and draft. Do not reuse any old tag or change admission. After publication independently verify the final immutable attachment hashes, live commit, static delivery and appropriate read-only access. Owner and physical Safari checks remain open until directly observed.

The matched evidence is in matched-browser. The baseline and candidate are separate directories. The first candidate visual issue was corrected before the current application tree was pinned. This is rendered Chromium fixture evidence. The public Sleeper source which confirms the Week 5 trade and the Week 13 regular-season cutoff is recorded separately.

The [working evidence for the exact corrected source](https://github.com/Richarddavis47/dtos/tree/a4c323b082d16b83556272c6269d92b9a6ecada9/.task-evidence/league-accuracy-2344/working) includes the original identity failure trace, current focused evidence and matched pixels. Earlier attempts do not count as mandatory passes.
