# Trade browser resource replay

Candidate `d90133d8b561a8187dd86ec2318e955b847313c2`, tree `3ea50891afef8c7aaf4380bf69444bea6817f4ef`. The repair changes only test files relative to the preceding build 2286 candidate.

The matched replay used the existing canonical fixture, Python and Chromium toolchain, two CPUs, isolated network, actual 2 GiB cgroup and original relative test order. It included the affected tests and their selected immediate controls. A bounded anonymous allocation represented earlier suite residency in the targeted diagnostic runs. It was absent from the full release validation. Pre-request records show per-process PSS, Python RSS, cgroup usage and the unchanged Trade admission result. No walk-away preview was opened. Earlier preliminary runs are retained with their separate invocations. The high-cardinality comparison used a separate matched start level to reproduce the original cutoff.

| Journey | Earlier build 2285 and 2286 replay | Final intervention and measured result |
| --- | --- | --- |
| Source Evidence | Both builds returned 503 at the tighter matched starting pressure. Direct HTTP alone left the driver around 193 MB, comparable to the original. | Independent browser and driver lifetime per viewport. The final replay completed all ten Evaluate requests. Peak driver PSS fell from 195,586,048 to 134,093,824 bytes. |
| Team Need | Already used loopback HTTP. Between the two requests, a full saved-search copy passed through the test driver and the Chromium working set grew. Fingerprint alone left 374,839,296 bytes of headroom on the second request. | Whole-snapshot fingerprint stays in the browser. Collect unreachable renderer objects after testing reload preservation. Headroom reached 455,931,904 bytes and both Generate requests completed. |
| Actionability | The existing fixture relayed full HTTP response bodies through the driver. Both builds reproduced capacity deferrals while replaying offer review and evaluation. | Reuse Rebuild's direct HTTP fixture. Peak driver PSS fell from 229,350,400 to 135,576,576 bytes and all 12 requests completed across the four widths. |
| Trade Response | The existing fixture also relayed the held response through the driver. Both builds reproduced capacity deferrals. | Reuse direct HTTP with the real response held by the fixture. Peak driver PSS fell from 248,821,760 to 146,463,744 bytes. All nine requests completed, including the authenticated fixture setup. |

The complete browser assertions and real route responses remain. The final matched cases passed without changing the Trade reserve, cap, or application. Another 41 focused tests passed, including both Rebuild journeys, history and waiver replay, and the walk-away feature.

Full release gates were still in progress when this diagnostic was sealed. [Original requests and process readings](original-diagnostics.zip) · [Selected per-request fields](comparison-summary.json) · [Focused console](focused-original.log) · [Exact source](source-final.json)

## Full local release gate

The unchanged full local validator ran all 4,699 tests at 2 GiB. All four repaired browser cases, Rebuild roster-space, and waiver replay passed in the full suite. The unit and regression gate still exited 1 with two errors. Six preceding gates passed. Route and OpenAPI, tracked HTTP smoke, and process-cleanup gates did not run downstream of the failed unit gate. Peak cgroup use was 2,059,014,144 bytes, with zero OOM kills.

| Remaining local blocker | Recorded request and diagnosis |
| --- | --- |
| Analysis Goal at desktop width | Real Generate returned HTTP 503 after headroom reached 392,282,112 bytes. The browser timed out awaiting the no-goal completion state. |
| Strategy State | The matched Trade admission reading was 313,532,416 bytes before the browser timed out. The original matched HTTP log does not record a 503 for this case. |

The 402,653,184-byte Trade reserve remains intact. The user-facing app, qualification, and timeouts were unchanged. A passing isolated replay of the original four cases does not clear this full local gate. Production stays on build 2285 and the guarded publisher has not been dispatched.

[Original local consoles and checksum manifest](final-validation/local-originals.zip) · [Actual request and admission windows](final-validation/local-requests-and-admission.json) · [Local receipt](final-validation/local-result.json)

## Hosted and production verification

All 13 required hosted checks passed on this candidate. The hosted canonical run completed all 4,699 tests and all ten gates under 2 GiB without OOM kills. The 15 hosted originals matched their source-bound checksums and passed their native verifiers. The two remaining local browser cases also completed successfully in the matched hosted windows.

The failed full local gate still blocks guarded publication. The PR is open and unmerged. The public production readiness response reports v1.22.70 / build 2285. Signed-in production and physical iPhone Safari remain unverified. The browser cases used responsive Chromium fixtures.

[Hosted canonical](https://github.com/Richarddavis47/dtos/actions/runs/46230480677) · [Hosted originals](final-validation/hosted-original-consoles.zip) · [Artifact receipts](final-validation/hosted-artifacts-verified.json) · [Exact local and hosted request windows](final-validation/local-and-hosted-request-windows.json) · [Final status](final-validation/final-status.json)
