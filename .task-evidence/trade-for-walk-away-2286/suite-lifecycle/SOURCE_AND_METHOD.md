# Build 2286 validation investigation

All comparisons use disposable validation fixtures. Production source and the installed release were identified through GitHub release and Render readiness metadata.

| Evidence | Commit | Tree | Role |
| --- | --- | --- | --- |
| Released build 2285 local validation | 3074da17031ddd25c6caeda70f9df40bcd823468 | 9f0734bbf30581f048b522e6e795f2b2d3bbe919 | Immutable passing full-run original with 4,694 tests |
| Released build 2285 deployment | db4e7ea43bc3106502132b26841ddf520fe29dae | 9f0734bbf30581f048b522e6e795f2b2d3bbe919 | Production baseline |
| Held build 2286, original and instrumented full runs | d90133d8b561a8187dd86ec2318e955b847313c2 | 3ea50891afef8c7aaf4380bf69444bea6817f4ef | Held original and a separate teardown diagnostic |
| Final build 2286 candidate | 06c69a907bf0928d2ea0ef1221ed4b6b905428a8 | 9bc24a6547e0f85da1b24f10066d28c91869a31e | Exact-source publication candidate |

The two original full runs used the canonical 2 GiB controller and sampled Python, Playwright and Chromium. They show resident growth even when both browser processes are absent. The separately instrumented diagnostic uses the earlier 2286 source, preserves the original test execution, and records Linux process memory, fixture start and teardown boundaries, and Trade admission when the request is evaluated. Its output is diagnostic and is separate from every qualifying release run. Browser process sampling is timestamped. Process PSS and cgroup headroom have different accounting scopes.

The repaired validator discovers the same ordered tests and uses a fresh process for each contiguous group. Whole modules and their fixtures remain together. Every group must execute its expected identities and all assertions. Relative order and duplicated executions from the existing discovery contract are preserved. The 2 GiB cap, admission reserves, timeouts, and product runtime are unchanged by the validation-harness repair.

[Earlier failed full local run and matched browser measurements](https://github.com/Richarddavis47/dtos/blob/b091deb2e3d6fbdfec7fd8a906f4f6d971066716/.task-evidence/trade-for-walk-away-2286/trade-browser-pressure/README.md)
[Immutable build 2285 release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.70)
