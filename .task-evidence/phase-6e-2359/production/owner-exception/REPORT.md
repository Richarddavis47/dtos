# DTOS build 2359 release status

**Hold at guarded release admission.** Production readiness still reports v1.22.143 / build 2358. PR #448 remains an open draft. No 2359 draft, tag, immutable publication, deployment, or post-deploy acceptance was completed. [PR #448](https://github.com/Richarddavis47/dtos/pull/448) · [2358 immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.143) · [Readiness response](production-readiness.json)

| Identity | Commit | Application tree |
| --- | --- | --- |
| Production v1.22.143 / 2358 | `fde8fa781eacae33c7952dec3a6e17a6eaf7de34` | `d933c57582d6fb749902e3a0f74cef73d581b257` |
| Candidate v1.22.144 / 2359 | `63264b390c6e7b5c311df91e001fb0c9945bf6f0` | `77d11456501fc72f23019b1fad54afdd034a807f` |

## Owner authorization and publisher

Richard authorized one complete GitHub-hosted canonical execution for this exact build, version, commit and tree. The accepted loss is a second independent environment and canonical execution. Both Cloud Docker socket paths previously exposed 16 GiB, unlimited swap and a four-CPU quota inside probe containers. The 2359 tooling validates the exact original run, job, artifact digest, inventory, gates, memory, OOM and cleanup. It requires the standing visual acceptance, all 13 hosted jobs and the separate supplemental recovery receipts. The plan is unfinalized. Other releases still follow the local-plus-hosted path. [Per-build trusted tooling](https://github.com/Richarddavis47/dtos/tree/b3a519718931bc8c996a6c7a8c81d8df94b46af7) · [Publisher regression log](publisher-regression.txt)

All 184 inherited publisher tests and six new exception tests passed. Negative coverage includes other builds, versions, PRs and sources, wrong artifact identity or digest, failed or incomplete tests, memory and OOM mismatches, missing mandatory checks, absent visual evidence, and reuse on a future build. The finalization and default local requirements are covered by inherited tests. Only the tooling ref contains the exception.

## Validation and product acceptance

The original GitHub canonical run 50805460982, attempt 1, job 156789957194, passed. Actions downloaded and SHA-256 checked artifact 17445843673 and read the original job log. All 5,087 starts matched completions by process and test identity. The multiset digest matched the recovered inventory, all ten gates passed, the cap was 2,147,483,648 bytes and the kernel peak was 1,772,052,480 bytes. OOM and OOM-kill counts were zero, the validator was reaped and the container exited 0. The original recorded Docker invocation requested two CPUs, zero swap via an equal combined limit and network isolation. The archive has no independent kernel CPU or swap readback. All 13 required checks still passed and the Product job logged 1,110 test executions. The canonical artifact expires January 4, 2027 at 14:31:21 UTC. [Canonical readback](hosted-canonical-readback.json) · [Original run](https://github.com/Richarddavis47/dtos/actions/runs/50805460982) · [Required checks](required-checks.json)

The inherited visual verifier accepted the checksum-pinned `standing.zip` for the exact candidate tree, with 76 reviewed screenshots across 18 families. The completed Phase 6E evidence includes 56 matched searches, 24 Win Now cases, focused browser controls, Trade Back, and exact pick and Custom/Neutral behavior. The reconstructed benchmark has partial draft holdings and lacks complete standings and schedules. Disposable Chromium covers the fixture claims. Physical Safari and build 2359's signed-in production behavior remain unverified. [Standing and supplemental visual material](https://github.com/Richarddavis47/dtos/tree/57935d2eb4a6cff0a91b921bb4998fb0f502d9a7/.task-evidence/phase-6e-2359/production/validation-policy) · [Matched and functional evidence](https://github.com/Richarddavis47/dtos/tree/4149ab05c76369a77f1c2b62e2bba9ea1eb09ab0/.task-evidence/phase-6e-2359/production/completion)

## Outstanding release inputs

The 2358 immutable customer-experience archive documents separate local runs for metadata-only restoration preflight, the native-actuals unused-memory recovery and resident-refresh ownership. The recovered release runbook requires the ordinary local supplemental gates separately from canonical. Exact-source, enforced-limit 2359 local receipts for those gates were unavailable in the recovered material. Their historical 2358 counterparts bind to a different source. The guarded publisher also requires the independently collected focused acquisition, draft-capital, franchise-progress, Trade interaction and comparison material in a source-bound recovery package. An archive with standing visual evidence alone cannot satisfy that contract. [Recovered runbook](https://github.com/Richarddavis47/dtos/blob/2901b0077d9be78c2cb7958b8dbc1afb28da3a7e/.task-evidence/phase-6e-2359/production/original-runtime/RUNBOOK.md) · [Trusted collector](https://github.com/Richarddavis47/dtos/blob/8e48bafc91a9246d40240d23e45fd59409744b9f/tools/release/publish.py)

The read-only Actions audit validated the original hosted publisher inputs and halted at recovery materialization with `Missing bounded recovery parts`. [Audit run](https://github.com/Richarddavis47/dtos/actions/runs/50922953153/job/157195976362) · [Audit annotation](publisher-input-audit-annotations.json)

Guarded preparation, attachment readback, marking ready, merge, publication, Render deployment and production verification depend on a finalized recovery package. Production 2358 remained ready. No customer data or production Trade discovery was touched.

## Phase 6F continuity

Phase 6F continued on its own branch and workflow runs. Its paired job checks out 2358 and 2359 by commit. The application feature branch remains available. Two fixture browser tests in one research controls job reached evidence recording and encountered Git's dubious-ownership check on the mounted checkout. Both journeys passed the subsequent source-pinned research run. No Phase 6F run, ref, artifact, database, input, or executor was modified by this publication task. PR #449 remains unmerged. [Paired workflow](https://github.com/Richarddavis47/dtos/actions/runs/50920623052) · [Research controls error](https://github.com/Richarddavis47/dtos/actions/runs/50920849284) · [Passed journeys](https://github.com/Richarddavis47/dtos/actions/runs/50921261722)

[Separate Scout acceptance prompt](SCOUT_HANDOFF.md)
