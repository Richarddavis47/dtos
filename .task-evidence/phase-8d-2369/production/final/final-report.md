# DTOS 2369 production release

**Build 2369 is live and the release is immutable.** The released application tree is identical to the approved Phase 8D candidate. The rollout includes player profiles, scoring and value history, comparison, Market and Custom Rankings, and the verified PPG correction. The original finished-design report and screenshots remain applicable.

| Record | Verified identity |
|---|---|
| Version and release | [v1.22.154 / build 2369](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.154) |
| Pull request and candidate | [#459](https://github.com/Richarddavis47/dtos/pull/459) · `fff1623d450c7c820aff35d0010974e6cd7dbd48` |
| Application tree | `b567566906e67b1ed0d0fa8b3119fc0843aeb414` |
| Merge and deployed commit | `329c6a5e5e6a792543197c45f49baa4ea53a9347` |
| Render deployment | `dep-dcquqtcs728c73b0lob0` · live |
| Immutable rollback | [v1.22.153 / build 2368](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.153) · `9b552ef8969ab43379f795087f26ec1cafed8f1a` |

## Validation and the one-time exception

Richard authorized a build 2369-only move from the failed local executor to a second independent GitHub runner. That approval applied to one pinned commit and tree. Both canonical runs retained the Python 3.14.3 runtime, matching dependencies, all ten gates, kernel-enforced 2 GiB of memory, zero swap, two CPUs, descendant checks and cleanup. The original and independent runners have distinct boot, job and artifact identities and identical execution inventories.

| Canonical run | Executions | Gates | Kernel peak | OOM | Validator duration |
|---|---:|---:|---:|---:|---:|
| [52886878942](https://github.com/Richarddavis47/dtos/actions/runs/52886878942) | 5,189 | 10 | 1.54 GiB | 0 | 64.2 min |
| [52900564224](https://github.com/Richarddavis47/dtos/actions/runs/52900564224) | 5,189 | 10 | 1.53 GiB | 0 | 63.8 min |

All 13 required PR checks passed. The original hosted evidence includes 15 verified archives and 1,110 Product Browser executions. Supplemental runs proved restoration preflight, ordinary and actuals restoration, resident refresh, source preservation, focused customer controls, fixture isolation and harness integrity. The runs had checked before/after kernel receipts with zero OOM events. The two canonical runs and all supplemental test groups have overlapping coverage.

| Supplemental procedure | Kernel peak | Executions where applicable |
|---|---:|---:|
| [data-focus-exact](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.47 GiB | 12 |
| [feature](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.49 GiB | 34 |
| [fixture-isolation](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.69 GiB | 10 |
| [focused-exact](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.73 GiB | 126 |
| [harness-contract-exact](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.03 GiB | 4 |
| [local-capital-capture](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.57 GiB | 2 |
| [local-preflight](https://github.com/Richarddavis47/dtos/actions/runs/52900713467) | 1.66 GiB | — |
| [local-resident-refresh](https://github.com/Richarddavis47/dtos/actions/runs/52900713467) | 1.23 GiB | — |
| [local-restoration-unused](https://github.com/Richarddavis47/dtos/actions/runs/52900713467) | 1.71 GiB | — |
| [partner-history](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.64 GiB | 9 |
| [protections](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.46 GiB | 4 |
| [restoration-unused](https://github.com/Richarddavis47/dtos/actions/runs/52900713467) | 1.71 GiB | — |
| [source-preservation](https://github.com/Richarddavis47/dtos/actions/runs/52900713435) | 0.10 GiB | 21 |
| [team-need](https://github.com/Richarddavis47/dtos/actions/runs/52900713464) | 0.52 GiB | 10 |

The [evidence assembly](https://github.com/Richarddavis47/dtos/actions/runs/52909579085) verified 76 reviewed standing images across 18 surface families, the production acceptance layouts and the hosted artifact fingerprints. It passed 191 publisher tests. The final guarded publication ran 192 publisher tests, including the extra checkout-recovery custody regression.

## Guarded release and recovery

Guarded preparation ran before the merge. I independently downloaded all 26 draft attachments and matched their byte counts, SHA-256 hashes, manifest and certificate. [Preparation run and certificate](https://github.com/Richarddavis47/dtos/actions/runs/52911058767)

The exact application tree was squash-merged from the verified PR head. Guarded publication then verified the same archive population and the pre-merge certificate. The published release is immutable. I downloaded and rehashed all 26 published attachments against the release manifest and original draft readback. [Publication run and certificate](https://github.com/Richarddavis47/dtos/actions/runs/52911885848)

The first assembly attempt found a retained SQLite fixture in the text classification path. The packager now enforces that fixture’s SQLite signature and known hash. The next assembly attempt caught a mismatch in the inherited local-path regression fixture. The standard fixture exercises local validation, and the build-specific fixture requires the independent manifest. The first preparation run stopped before upload because two browser guards reread the legacy local path after checking the independent archive. The corrected prepare run resolved both from the proper archive. The first publication run stopped before altering the release because the shallow checkout could not resolve the rollback commit after merge. The retry explicitly fetched that commit. Its build-specific guard required the original preparation certificate, direct tooling ancestry, an unchanged sealed plan, and the pre-merge readback of all 26 attachments. No application change or canonical rerun was needed for these tooling corrections.

## Production verification and customer acceptance

Readiness and liveness returned build 2369 with the expected merge identity. I independently matched 4 served assets against the validated source and checked public welcome, sign-in and protected API responses. The health probes observed a 502 during the rollout. Render subsequently marked the expected deployment live and the public probes recovered. Render’s request metrics report 4 rollout 5xx responses, all HTTP 502, and zero in the later observed buckets. The post-recovery application log query returned 0 error or fatal records. The HTTP observations are limited to the probes and available Render request logs. The repository main was fast-forwarded to the verified merge.

The four-format frozen replay supports 1,136 of 1,203 league-wide roster entries, including 176 with partial samples. The remaining 67 entries are unsupported. No authorized signed-in production session was available in this execution environment. The actual Day Traders roster counts, account-specific profile and ranking coverage, and physical iPhone Safari acceptance remain for Scout. The confirmed responsive evidence used Chromium. Twenty-one in-scope Phase 8D fields and 45 earlier Phase 8C fields still lack specific evidence examples.

## Evidence and owner review

- [Phone gallery from the exact candidate](https://raw.githubusercontent.com/Richarddavis47/dtos/b3396f2857c855e422b1a69063a51d1aa63b6f2b/.task-evidence/phase-8d-2369/candidate/Owner-gallery.pdf)
- [Complete Phase 8D design, PPG investigation and preservation evidence](https://github.com/Richarddavis47/dtos/tree/b3396f2857c855e422b1a69063a51d1aa63b6f2b/.task-evidence/phase-8d-2369/candidate)
- [Immutable release and the 26 verified attachments](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.154)
- [Independent Scout acceptance assignment](SCOUT_HANDOFF.md)
- [Permanent evidence manifest](SHA256SUMS)
