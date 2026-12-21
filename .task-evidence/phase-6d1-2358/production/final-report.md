# DTOS incident report | Restore My Team

Two signed-in My Team visits received HTTP 500 on build 2357. Render records the same TypeError at 04:45:47.616 and 04:45:57.626 UTC on December 21, 2026. The released source was v1.22.142, commit 8be2d31ba8c7f7226b326e51fc593b74a7d63314, tree dba1dadaee539fe55cfb4bd89a6223386b8cb7d8. The failing calculation is league_depth in src/core/intelligence/decision_depth.py.

The producer serializes an OptimalLineup using dataclasses.asdict. Its entries are a tuple in memory. Reserve entries are a list. JSON restoration can leave either lineup represented by a list, so both forms are legitimate. The previous truthiness fallback converted an empty reserve tuple to a list. The subsequent duplicate check concatenated the two collections, raising a TypeError whenever nonempty starters were in a tuple and reserves were a list. This affects any supported format using that representation, including complete and empty reserves. Source data did not need to be malformed. The reproduction used the real team profile builder and a disposable authenticated route.

The corrected comparison iterates the two collections without concatenation or mutation. It requires available starters, verified reserve qualification, recorded reserve entries, consistent supported slots and unique asset IDs. Missing and incomplete evidence withhold the league comparison. Supported zero and negative projections are retained. Exact league and week admission, optimal slot assignment, FLEX eligibility and median calculations are unchanged. No backup score is invented for missing records.

My Team now selects only present team-week rows for its optional depth panel and fallback weekly outlook. Win Now targets require the comparison records for their requested week before using them. The read-only strength panel presents a qualification when a reserve calculation is absent. The route keeps rendering the roster, submitted lineup, picks and other valid sections. The optional comparison declines incomplete inputs through explicit checks. The debug diagnostic records the week and number of available records without player, roster or account identifiers.

The earlier suites tested optimization, HTML, context navigation and account behavior. They did not require the league-wide depth branch to render a current, compatible, full-league comparison with actual producer collection types. The closest helper test constructed both collections as lists. Several app fixtures either omitted the configured league size or had incomplete evidence. Those gaps let a passing browser gate coexist with a production route crash.

There is no change to persisted records, provider requests, league configuration, Trade qualification, Neutral Market pricing, Custom rankings, conditional absence costs, player eligibility, quarterback insurance or draft capital treatment. The Phase 6D archived Allen and Cousins examples remain the baseline for Trade evidence. The independent reproduction, regression traces and unchanged Trade controls are retained separately.

## Changed files

| Paths | Purpose |
|---|---|
| app_metadata.py, CHANGELOG.md, RELEASE_NOTES.md, ROADMAP.md | Version, build and release summary |
| src/core/intelligence/decision_depth.py | Prepared weekly selection, iterable-safe counts, evidence and identity validation |
| routes/teams.py | Optional comparison, safe weekly outlook and coach-facing qualification |
| src/core/intelligence/win_now_targets.py, src/ui/team_strength.py | Decline comparisons with absent peer weeks and retain valid weekly display |
| tests/test_decision_depth.py | Model the producer's explicit reserve qualification in the established test |
| tests/test_my_team_league_depth.py | Required unit tests plus actual signed-in HTTP with producer-backed profiles |
| tests/test_my_team_league_depth_browser.py | Real rendered My Team, Lineup, Picks and Planner across four disposable configurations |

The read-only depth path does not reprice a player or run the Trade engine. The standing archived Allen exchange remains 1,325 versus 1,316 with immediate effects of +8.62 and −0.75. Stroud and St. Brown entered while Lawrence was Out. The prior Cousins/Green case retains zero immediate gain and −0.62188 points per week, with lost reserve slots in four weeks. The preserved reference findings remain separate from the incident replay.

The standing review retained 68 exact-pixel matches. Eight changed captures were visually inspected. They reflect updated capture timestamps and focus position. Four additional screenshots capture the visible zero-backup and missing-peer messages. The capped incident output passed all 21 tests and produced all 24 screenshots. Its receipt parser initially missed JSON-escaped HTTP quotes. It now reconciles the original run by parsing the structured message. The tests and browser capture were preserved without rerunning them.


## Validation on the final application tree

| Check | Result |
|---|---|
| Local canonical | 10 gates and 5,075 tests passed |
| Hosted canonical | 5,075 tests passed |
| Product Browser | 1,110 passed across batches [833, 38, 239] |
| Focused preservation | 126 passed |
| Fixture isolation | 10 passed |
| Harness behavior | 4 passed |
| Incident checks | 21 passed, including 20 authenticated planner round trips |
| Standing visual review | 76 images, 8 with changed pixels |
| Publisher | 184 control tests plus guarded prepare and publish |
| Hosted artifact integrity | 15 original archives verified |

| Hosted check | Result |
|---|---|
| [canonical-release](https://github.com/Richarddavis47/dtos/actions/runs/50731754603) | PASS |
| [product-browser](https://github.com/Richarddavis47/dtos/actions/runs/50731754601) | PASS |
| [my-team-browser](https://github.com/Richarddavis47/dtos/actions/runs/50731754601) | PASS |
| [beginner-navigation](https://github.com/Richarddavis47/dtos/actions/runs/50731754601) | PASS |
| [public-welcome-browser](https://github.com/Richarddavis47/dtos/actions/runs/50731754601) | PASS |
| [historical-trade-timeline](https://github.com/Richarddavis47/dtos/actions/runs/50731754601) | PASS |
| [projection-display-cross-version](https://github.com/Richarddavis47/dtos/actions/runs/50731754601) | PASS |
| [resident-refresh-memory](https://github.com/Richarddavis47/dtos/actions/runs/50731754601) | PASS |
| [tooling (ubuntu-24.04)](https://github.com/Richarddavis47/dtos/actions/runs/50731754605) | PASS |
| [tooling (windows-latest)](https://github.com/Richarddavis47/dtos/actions/runs/50731754605) | PASS |
| [cgroup-lifecycle (ordinary)](https://github.com/Richarddavis47/dtos/actions/runs/50731754952) | PASS |
| [cgroup-lifecycle (archive-warmed)](https://github.com/Richarddavis47/dtos/actions/runs/50731754952) | PASS |
| [cgroup-lifecycle (combined-read)](https://github.com/Richarddavis47/dtos/actions/runs/50731754952) | PASS |

The local context used an actual 2,147,483,648-byte cap. The local canonical kernel peak was 2,021,945,344 bytes in 8,023.4 seconds. Hosted canonical peaked at 1,633,898,496 bytes in 6,209.4 seconds. The incident suite peaked at 1,085,726,720 bytes. Neither canonical run recorded an out-of-memory event. The local and hosted test inventories match.

On an offline 12-franchise comparison, the median helper runtime was 95.8 µs on 2357 and 145.5 µs on 2358. The measured input used complete lists and received identical counts and medians. The microbenchmark measures the comparison only. Both the production repair and test fixtures use bounded in-memory processing. No cache, database table, worker or paid infrastructure was added.

The incident browser suite visited all four disposable formats at 320×432, 375, 390, 430 and 1280 widths. It checked roster, Lineup, Picks, refresh, Planner and Back. The final run detected zero Trade evaluations or searches and zero off-host provider requests. Production-ready account scoping was exercised with disposable sessions and existing standing tests. Physical iPhone Safari was not tested.

## Release and production

| Identity | Value |
|---|---|
| GitHub PR | [447](https://github.com/Richarddavis47/dtos/pull/447) |
| Candidate | 5b32c0a37abaff22dd0fb341d6cefb933f5fc3a6 |
| Production squash | fde8fa781eacae33c7952dec3a6e17a6eaf7de34 |
| Identical application tree | d933c57582d6fb749902e3a0f74cef73d581b257 |
| Tag | aa9097925c7d0a5cb9d8f154cd70a382ffc63d73 |
| GitHub immutable release | 490845369 |
| Render deployment | dep-dckdeie7bikc7381ak10 |
| Guarded preparation | [Actions](https://github.com/Richarddavis47/dtos/actions/runs/50752068902) |
| Guarded publication | [Actions](https://github.com/Richarddavis47/dtos/actions/runs/50753074795) |

The preceding Render traffic sample is attached. During readiness sampling 3 responses returned HTTP 502. The first observed HTTP 200 with the exact new build came at 07:39:02 UTC. The request samples do not measure the exact duration of any interruption. Render reports the deployment live. The production readiness identity, public smoke at five widths, signed-out authorization response and 8 deployed static assets matched expectations. Existing signed-in access was unavailable to this task. Production customer acceptance remains open. The scoped Render query returned zero matching TypeErrors from 2026-12-21T07:39:02.054335Z through 2026-12-21T07:43:42Z. This observation covers the queried window.

All 23 immutable release attachments were downloaded and rehashed. The release SHA256SUMS digest is 4e5bf4d17fef11fa39bd54ecd2a09ab6290967cc038e86bee60c558c6a1ac753. The 11 changed paths and complete patch are attached. The feature branch was deleted after the verified squash merge and the local checkout matches main.

## Requirement acceptance

| Requirement | Status | Evidence |
|---|---|---|
| 1. Baseline | PASS | Live readiness, Render, exact commit, tree and prior release checksum |
| 2. Production failure | PASS | Both Render TypeErrors and independent signed-in disposable HTTP 500 against the released calculation |
| 3. Root cause correction | PASS | Mixed collection types, no mutation, distinct assignments, numeric controls |
| 4. Missing versus zero | PASS | Producer-backed qualification, available team-week checks, verified zero and partial-data cases |
| 5. My Team integration | PASS | Both weekly access paths, in-scope target and strength displays, roster and picks preserved |
| 6. Adjacent 6D code | PASS | Checked Trade detail, lineup absence, eligibility and planner paths plus permanent controls |
| 7. Unit regressions | PASS | Same actual producer shape, tuple/list matrix, missing and invalid inputs and ± projections |
| 8. Authenticated route | PASS | HTTP 200, proper starter labels, verified counts, owner-only content and signed-out boundary |
| 9. Multi-league and responsive | PASS | Four disposable formats, 20 planner and return journeys, 24 screenshot captures |
| 10. Preserve 6D | PASS | Allen control, verified frozen Cousins/Green evidence and repeated decision-depth suite |
| 11. Standing protections | PASS | Canonical and supplemental trace inventory on the final source |
| 12. Resources and storage | PASS | Actual cap, preflight, integrity-checked temporary relocation and original evidence preserved |
| 13. Guarded validation and release | PASS | Mandatory gates, source reconciliation, guarded preparation and immutable publication |
| 14. Production | PASS WITH LIMITATIONS | Public and deployment checks passed. Authenticated Day Traders refresh and return remain unverified in production |
| 15. Report and Scout handoff | PASS | Source-bound GitHub directory, complete independent prompt, downloadable files and SHA-256 digests |

## Failed attempts and limitations

The baseline route replay intentionally fails inside the released comparison. An early disposable fixture accidentally invoked Trade during setup and was deferred by the existing admission guard. The final fixture uses an account and session without starting Trade. An initial browser run shared Playwright’s event loop with fixture preparation. A follow-up briefly started the default app lifespan while serving assets. That initiated public data reads. The final browser harness serves static assets without starting that lifespan. A subsequent Back assertion raced tab initialization and now waits for the actual roster element. No test or gate was weakened.

The new backup summary requires every comparable team and cannot certify that an NFL player will participate. The signed-in production incident requires independent acceptance using the separate Scout prompt. This effort ends with the Phase 6D.1 correction.
