# Build 2286 full-suite memory and release evidence

**Validated candidate** `06c69a907bf0928d2ea0ef1221ed4b6b905428a8`  
**Validated tree** `9bc24a6547e0f85da1b24f10066d28c91869a31e`

The local validation process accumulated resident memory across independent fixtures. On released build 2285, median Python RSS grew from 337 MiB in the first 500 tests to 1,090 MiB at tests 3501–4000. The earlier build 2286 candidate showed 347 MiB and 1,064 MiB over the same windows. Cgroup anonymous memory increased even in samples without Chromium or Playwright. The profiled replay records which children were still alive at each browser fixture boundary. Individual retained allocations remain unattributed.

The separate pre-fix diagnostic verified 354 browser-fixture teardowns. It observed no live Chromium or Playwright driver descendants at their sampled end boundaries. At request time, Analysis Goal dipped as low as 370,403,328 bytes and Strategy State dipped to 370,759,680 bytes. Strategy State again timed out. The profiling run completed the original 4,699 test order with failures and is retained alongside earlier failed validation, separate from the passing final runs.

The repaired regression runner divides the original ordered discovery into ten processes and keeps each module fixture together. The cap and admissions remain unchanged. The 4,699 earlier executions kept their relative order, including discovery aliases. Two subprocess tests verify fixture lifetime and failure propagation.

| Previously failing local browser case | Earlier deferred headroom | Lowest final local headroom | Final case |
| --- | ---: | ---: | --- |
| Analysis Goal | 392,282,112 B | 1,129,226,240 B | Passed |
| Strategy State | 313,532,416 B | 1,227,814,912 B | Passed |

Both earlier readings fell below the 402,653,184-byte reserve. All observed admissions for the final two cases succeeded. The earlier Rebuild and four Trade browser fixes and the FAAB replay passed in the same final full run. The test-only final change leaves the Trade walk-away feature and application-serving code identical to the preceding candidate.

The full local run passed 4,701 tests and 10 canonical gates with a kernel peak of 1,501,126,656 bytes. The hosted run passed the same 4,701 tests and 10 canonical gates with a kernel peak of 1,445,511,168 bytes. All 13 required hosted jobs passed. Both runs capped memory and swap at 2 GiB and recorded zero OOM kills.

- [Source and method](SOURCE_AND_METHOD.md) · [Diff scope](validation-only-diff.json) · [Matched pulse and memory measurements](whole-suite-correlation.json) · [Fixture teardown and test order](lifecycle-summary.json)
- [Original traces, consoles and memory JSONL](original-observations.zip) · [Local result](local-full-result.json) · [Hosted canonical original](https://github.com/Richarddavis47/dtos/actions/runs/46331362121) · [Hosted jobs and artifact metadata](hosted-verification.json) · [Checksums](SHA256SUMS)
- [Trade decisions](walk-away-decision-trace.json) · [320px fixture](walk-away-320.png) · [390px fixture](walk-away-390.png) · [1280px Review fixture](package-review-1280.png) · [Scout handoff](SCOUT_HANDOFF.md)

The screenshots use responsive Chromium and disposable prepared data. Owner-account access and physical iPhone Safari are separate acceptance checks.
