# DTOS customer readiness · v1.22.136 / build 2351

**PASS WITH LIMITATIONS.** The verified workflows support customer use. The most consequential defect found during the audit changed the outgoing side of a hypothetical trade. That is corrected. No unresolved critical or high-severity issue was demonstrated in the exercised scope. The release does not certify every live account, physical device, provider value or possible manager decision.

## Release record

- [Baseline](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.135) · 1f3f1a9f7442bcfc67420d1007f0ca97ae49013d · tree 25d58b277a2181b80d3310cbe2a838a6bba1d9ea
- [PR #440](https://github.com/Richarddavis47/dtos/pull/440) · validated candidate 27523ca288cbe81a7f832485fcc9af2872176ee0
- [Production merge](https://github.com/Richarddavis47/dtos/commit/546708670b84b04f12ba66a73b96ae89813f7ef7) · 546708670b84b04f12ba66a73b96ae89813f7ef7 · application tree 04e2a5fff595c52e27f5dfe2834ddd79c8c19a58
- [Immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.136) · [Readiness](https://dtos.onrender.com/health/ready) · deployed 2026-12-19T07:23:21.250995+00:00
- [Guarded preparation](https://github.com/Richarddavis47/dtos/actions/runs/50458866042) and [guarded publication](https://github.com/Richarddavis47/dtos/actions/runs/50459407941) · publisher f102f42c7d2e10cc54aed3b09aceab6cac1faff7
- [Acceptance archive](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/Customer-Experience.zip) · [Original failures](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/Prior-attempts.zip) · [Scout instructions](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/SCOUT_HANDOFF.md)

## Defects and response

| Severity | Before | Correction and evidence |
|---|---|---|
| Critical for planning | The signed-in redirect collapsed repeated query keys. A second move could erase the first. Sending two players could send only the second in the preview, and a blank optional field could erase the only selection. | The planner preserves the ordered move, give and get fields through authorization. Identity fields remain single-valued and scope-bound. Form replay confirms one-for-one, two-for-one, excess-field rejection, reload and Undo. No Sleeper transaction was sent. |
| High | The action list used the original roster, so simulated departures could be selected twice and reserve options could outlive their available slots. The headline could ignore planned arrivals. | Use the simulated roles, remaining capacity and spent assets. A 23/25 fixture plus one retained rookie shows 24/25 and one opening. Removing one player then returns the active count to 23. A separate 22/22 consolidation ends at 21/22. |
| High | A pick with a year field could disappear from the rookie menu when only season was read. | Use the applicable draft year, guard conflicting records and keep all eligible later picks available for trade modeling. |
| Medium | The class boundary was unclear. When only one side of a lineup comparison was supported the preview lost the known projection, including zero. | Identify the class on the form and show known points and affected counts separately. No total is invented. |
| Low | The closed native selector can abbreviate a long choice at 320px. Some optional screens have terse technical labels or extensive scroll depth. | Full names and counts wrap in reviewed result views. Record these residual usability limits for a future targeted pass. |

The changes touch the planner service and component, signed-in request handling, five new regression tests in one module, app metadata, roadmap, planner documentation, changelog and release notes. See candidate.patch and candidate-changed-paths.txt. There is no ranking, pricing, scoring or trade-qualification change.

## Acceptance matrix

| Part | Decision | Evidence and limits |
|---|---|---|
| 1. Baseline and scope | PASS | Production readiness, previous immutable tag and tree, matched 294 method/path entries including 44 page and 23 navigation/operation entries. See routes.json, marker register and 2344–2350 review. |
| 2. First visit | PASS WITH LIMITATIONS | Welcome, demos, registration, recovery-code rotation, old session revocation, sign-out, connection and selection controls. Disposable account changes only. No live customer onboarding. |
| 3. Completeness | PASS WITH LIMITATIONS | Public Sleeper reconciliation, 603-file term index, rendered states, zero and partial-coverage controls. No exhaustive private account or provider archive reconciliation. Sparse labels remain. |
| 4. Multi-league | PASS WITH LIMITATIONS | Four current public formats. Eighteen paths × four disposable entries and two accounts. No named signed-in production switching. |
| 5. Home and Front Office | PASS WITH LIMITATIONS | Seventeen Home review module tests including independent sessions, stale acknowledgements, passive refresh, season boundaries and incomplete evidence. No owner writes or physical-device sync test. |
| 6. Lineups | PASS | 39 lineup-review executions and 16 independent cases using published slot lists. Twelve numerical matches, four incomplete totals correctly withheld. No live lineup edit. |
| 7. Trade | PASS | Manual, Shop, Trade For, Recommended, negotiation, saved, revisions and failed/incomplete returns. Exactly one evaluation on each initial Back path. Full replay and generated-offer checks use disposable evidence. |
| 8. Market and rankings | PASS WITH LIMITATIONS | Price date and identity controls, zero Custom pick, Neutral comparison, historical versus weekly coverage, accessibility and account separation. Original 941 checkpoint remains unverified. No inferred liquidity score. |
| 9. Picks and space | PASS | Fifteen planner tests including five new controls. Current class, later exact picks, pending and departed players, combined actions, pressure, reserves, protection, stale handling, preview handoff, Undo, Reset and Back. |
| 10. History and management | PASS WITH LIMITATIONS | Historical timeline, tenure controls, grades, incomplete history, evidence periods, playoff cutoff, management and outlook routes. Independently replayed one regular season. No complete account history certification. |
| 11. Responsive usability | PASS WITH LIMITATIONS | Responsive Chromium, desktop, keyboard, touch, 320×432, 375 and 390. Limits include long expanded comparisons, abbreviated selection labels and residual technical wording. Physical Safari and the embedded ChatGPT browser were not tested. |
| 12. Resources | PASS WITH LIMITATIONS | Enforced local and hosted 2 GiB checks, nonzero/timeout runner tests, isolated native restoration, preflight, resident ownership and recorded timings. No stress on production or claim about live Granite memory. |
| 13. Corrections | PASS | Failed controls retained, five added and verified. Same application tree throughout final checks. Source patch limited to planner, narrow request handling, regression tests, docs and release metadata. |
| 14. Publication | PASS | Both exact-source validations, 13 hosted checks, publisher, merge, deployed tree, public smoke and verification of 23 downloaded attachments. |
| 15. Report and handoff | PASS | Independent instructions, evidence links, failure record and SHA-256 list below. |

## Workflow verification

Open registration remains available. Local disposable account creation, sign-in, recovery and sign-out succeeded. The old session was rejected and the old code could not be reused. A → B → A and a separate account C exercised Home, League, My Team, manager grades, Market, Trade Center and all four build and search pages, picks, the matchups hub and detail, transactions, player, Front Office, settings and commissioner. Other focused routes include public demos, account and Custom, reports, manager and franchise history, scenario planning, watch lists, drafting and the planner. The route inventory includes operation and API entries. It does not imply manual testing of every permutation.

Home review checks cover explicit start, acknowledgment, independent sessions, stale forms and rollover. Saved offers were inaccessible to a different account and league. The saved evaluation retained its date, terms and assessment after current data changed. The initial shared-host deferral was preserved. The isolated replay succeeded under the real memory limit. The two superseded hosted runs were cancelled after discovering the repeated-field problem. No validation from the earlier source was counted toward the final gates.

## Independent examples

For the controlled Burrow example, 480 + 475 + 211 = 776 + 390 = 1,166. The exact third was The tankers' 2028-R3-1. The independently enumerated starters change 43.00 → 58.10 and 64.10 → 44.05. Equal prices coexisted with a serious partner loss. The owner verdict remains separate from the difficult sell. No automatic Find or second Evaluate on Back. Recorded prices survived the 390px failed Balance and incomplete reevaluation. The archived one-for-one overpay, rejection, comparable proposals and concession controls are scoped to tested inputs.

# What the data can establish

Public Sleeper GETs on December 19, 2026 at 04:33 UTC identified the controlled roster through verified membership. The sanitized replay records request digests, settings and aggregate checks. No authenticated DTOS user data was used. All four leagues were on league scoring leg 15, through leg 14, while the NFL clock still said regular season. The fantasy league postseason therefore takes precedence for football decisions.

| League | Teams and starting format | Active | Taxi | IR | Deadline / playoffs | Rounds |
|---|---|---|---|---|---|---|
| Day Traders | 10, 11 starters, Superflex and three FLEX | 26/26 | 5/6 | 0/0 | 13 / 14 | 4 |
| Granite Gridiron | 12, 10 starters, one QB, K and DEF | 20/20 | 6/6 | 2/10 | 11 / 15 | 3 |
| Arkham Asylum | 10, 10 starters, Superflex, receiving and rushing FLEX variants | 22/22 | 2/4 | 1/3 | 12 / 15 | 4 |
| Dynasty Best Ball | 10, 11 starters, automatic Best Ball and Superflex | 30/30 | 0/3 | 0/0 | 13 / 14 | 3 |

All four had distinct reserve assignments inside the roster set. Full is legal. Empty reserve spots do not prove eligibility. Arkham membership was present without a verified team-name field in the sampled current metadata. Preserve the identity boundary. Day Traders, Arkham and Best Ball had explicit bonus points for tight end catches of 0.5, 1 and 0.5 respectively. Granite lacked that field. Its absence was not converted into a quoted zero. Confirmed Day Traders regular-season sum 2,151.44, all-play 79–38 across 13 × 9 decisions, official 8–5. The last regular comparison is Weeks 12 and 13. Stribling was drafted, then moved with the exact original 2029 second for Boston. Current ownership agrees and no new arrival follows from absence.

## Distinctions checked

- The source marker register covers 603 tracked Python, HTML and JavaScript files. It lists raw lexical hits, including checks that prevent placeholder display. For example the only N/A hit in the route and presentation set is a rejected identity token in routes/teams.py. No beta or prerelease match in this scope. It would be misleading to equate raw null or pending tokens with visible defects. Compare with the disposable rendered journey, expanded sections and visual records. A finite fixture audit cannot establish every customer state.
- Market observations require a matching asset, valuation basis and interval. The dated 942 to 858 case is −84. A synthetic 941 starting point produces −83. No original dated owner record for 941 was available. Custom pick prices 0 and 15 are a real zero and a distinct positive input in the fixture. Neutral totals remain separate. Player ownership history and a weekly adds/removals list are different feeds. Three completed trades can coexist with zero matches in a loaded week. An absent feed cannot establish zero. No trading-ease score is inferred.
- The independent lineup replay uses actual slots with invented test athletes and projections clearly separated from customer data. It enumerates player sets and matches slots using augmenting paths. With a starting QB in IR or on bye, illustrative optimal totals changed by −7 in the three Superflex configurations and −4 in Granite. With no QB projection, all four complete totals were withheld, at 10/11 or 9/10 covered slots.
- Nine open-window searches across three workflows and three goals made 493 full evaluations. Each of 26 returned rows agreed with a separate manual replay. One equal-price 250/250 case helped only the partner and remained optional. Rebuild rejected surrendering 995 for 75 and 0.01 points. Retool accepted the tested 400/400 gain on both sides. A Win Now 500/400 exchange had +8 and +4 and passed. These demonstrate policy on prepared fixtures. No forecast of another person's willingness follows.
- Build 2344 concerns involve scope, playoff cutoff, Best Ball, current versus historical names and dated roster arrivals. Build 2345 separates raw equality and counterparty harm. Build 2346 retains recorded prices through Back and protects prior results. Build 2347 withholds trading ease. Build 2348 keeps Home changes pending until an explicit decision and separates transaction feeds. Build 2349 scopes concessions to evaluated alternatives. Build 2350 added planning. The acceptance archive includes the earlier failure evidence and current controls. Authenticated production equivalence, the second original Allen checkpoint, actual device synchronization and physical Safari remain separate checks.

## Rendered observations

The 375px switch journey recorded 72 visits to 18 paths across four activations, including 1,066 details elements with repetitions. A separate marker extraction examined their text and visible main copy. The 81 distinct matching snippets include scoring-week caveats, missing prices, incomplete draft counts and precise zero waiver statuses. They are not 81 independent defects. The isolated Market list intentionally supplies player 4984 outside the prepared player catalog. The ownership index refuses to infer league membership from its bare team label. This correctly avoids a false free-agent action. Its sparse player and pick prices, old week comparisons and incomplete historical periods have no demonstrated missing join to a compatible publication. Real production data could differ. The Home fixture compares an hour-old sync with a ten-minute-old sync. A newly observed change may predate the customer's explicit acknowledgment time.

Remaining low-priority copy friction includes short missing-data labels, an unknown pick tier beside an otherwise identified pick and specialized terms inside Market explanations. A full comparison can involve long scrolling with expanded evidence. On a very short phone the closed select abbreviates a long option. The expanded action and confirmed preview preserve the underlying identity. The screenshots are samples. They do not establish that every text branch is free from jargon or that every device renders identically.

Player outlook uses cached Market facts with source dates. In the switch fixture the raw provider dictionary has value and confidence but lacks a qualified dated quote. The headline snapshot can still display a normalized value. The actionable comparison withholds an unsupported price. The sparse directory mock supplies a different asset. These fixture results do not validate current production prices or establish that a quoted number can be reused for every purpose.


## Measurements and validation

The first values below are first observations in an isolated prepared fixture. The repeat is a later same-league entry or a subsequent request. Treat these as point measurements, not production service levels.

| Operation | First | Subsequent |
|---|---:|---:|
| Login | 204 ms | 174 ms |
| League activation HTTP | 27 ms | 14 ms |
| Home DOM ready | 218 ms | 142 ms |
| My Team | 138 ms | 113 ms |
| Market | 88 ms | 81 ms |
| Player Details | 143 ms | 95 ms |
| Transactions | 107 ms | 63 ms |
| Trade evaluation service | 78 ms | 35 and 38 ms |
| Trade For, 46 full evaluations per search, Win Now | 565 ms | 577 ms |
| Roster planner 390px | 307 ms | 244 ms |
| Saved comparison visible at 390px | 1,065 ms | 640 and 571 ms with changed assumptions |

Franchise history took 123–208 ms across four viewport runs. The retained-pick planner interaction took 168–296 ms with zero POSTs. The separate keyboard and touch planner removal journey took 401–541 ms. The 72-entry process sample started at 133,283,840 bytes and ended at its sampled high of 170,840,064. This sample does not establish long-run leakage or complete return to the starting size. The isolated customer probe peaked at 754,995,200 cgroup bytes. A pressure scenario in an actual 2 GiB container used synthetic padding and a 10,000-identity catalog. Admission correctly declined unsafe work. Cleanup released 220,188,672 raw bytes, maintained the FOIS reserve and allowed the subsequent retry. Reported restoration time was 1.36 s. No live Granite stress was applied. Identical frozen inputs were shared only after checksum verification to fit local temporary storage.

Both canonical suites ran 5,025 executions and passed ten gates each, with matching test identity and multiplicity. Zero skips in those suites. Local ran for 7216.5 s and peaked at 1,681,731,584 bytes. Hosted ran for 3777.3 s and peaked at 1,700,937,728 bytes. The cap was 2,147,483,648 bytes. Previous peaks were 1,741,512,704 and 1,887,105,024 respectively. Different runners and timing prevent causal performance claims.

Overlapping separate batches included 96 planner and prior-release tests, 116 data and recovery tests, 108 Trade tests, 126 feature-preservation tests, 10 isolation tests, four harness controls and 184 publisher controls. Product Browser ran 833 + 38 + 239. My Team ran 255, beginner navigation 183, public welcome 429 and historical timeline 281. Tooling ran 93 + 8 + 73 per OS. Windows skipped two POSIX signal tests that ran on Linux. Cross-version projections, resident refresh and all three Linux lifecycle jobs also passed. Counts are deliberately not summed as unique tests.

- [Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/runs/50444776424) · canonical-release
- [Product browser journeys](https://github.com/Richarddavis47/dtos/actions/runs/50444776384) · product-browser, my-team-browser, beginner-navigation, public-welcome-browser, historical-trade-timeline, projection-display-cross-version, resident-refresh-memory
- [Validation tooling](https://github.com/Richarddavis47/dtos/actions/runs/50444776457) · tooling (ubuntu-24.04), tooling (windows-latest)
- [Linux Asset Market lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/50444776379) · cgroup-lifecycle (ordinary), cgroup-lifecycle (archive-warmed), cgroup-lifecycle (combined-read)

## Visual and production boundaries

The matched suite covered 18 families and 76 renders at 320, 375, 390 and 1280. All 68 unchanged images were checked against immutable baseline pixels. The eight differing images showed clock updates and a small focus-outline variation. Reviewed separate planner, transaction, data and evaluation screenshots, including 320×432, and 1440px evidence details. This was a rendered sample audit with focused crops and interaction checks, not a first-time user study.

During deployment, the readiness probe saw the prior build at 07:22:39 UTC, then four HTTP 502 responses at roughly 15-second intervals, then the correct build at 07:23:56. This is a sampled transition and does not establish the exact length of any interruption. Three additional probes after publication returned 200. Keep rollout interruptions under review. After deployment the readiness endpoint reported the expected commit, GitHub returned the matching tree, 6 served frontend assets matched the source, and all 12 secondary HTTP checks passed. Welcome and three interactive disclosures, account links and overflow were checked with public Chromium at 320, 375, 390, 430 and 1280. The private planner route required authorization. A clean local main checkout started and stopped.

- BLOCKED · Signed-in owner inspection. Both configured inspection endpoints and the separate anonymous private-account probe returned 401. No live private account change, offer, real lineup edit, or Home review action.
- NOT TESTED · Physical iPhone Safari, embedded ChatGPT webview and real cross-device production synchronization.
- OPPORTUNITY · First obtain read-only named-league confirmation and separately run disposable device synchronization. Next repeat the short-phone journey in Safari. Then assess the most verbose advanced views and clearer tier and missing-price wording with first-time users.

## Immutable attachment checksums

The following SHA-256 values were matched against downloaded bytes. The checksum list itself is independently hashed.

- [Customer-Experience.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/Customer-Experience.zip) · `d18d7012a22b87b4aecef251b958c8df83fb3579f0969a6d5e9c5fad9de5eca3`
- [Prior-attempts.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/Prior-attempts.zip) · `c86046dfe651388f4a619fb81a34cbcda5fd357e63f0270e0f398b200b36151c`
- [SCOUT_HANDOFF.md](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/SCOUT_HANDOFF.md) · `0eb0ffa3ccfeb5f280ad803c5f0cfb3fe976aee159ed545af251793f49d2a554`
- [SHA256SUMS](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/SHA256SUMS) · `e1aff77c2de2499c50f367cf4dc10433469fae4b5df2dd9b45b7843097201dde`
- [VALIDATION.json](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/VALIDATION.json) · `6c29c6e62a7154a6bdb7bd88e0e18c5607d97cf49a645b4d072e804faedaf816`
- [actuals-restoration-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/actuals-restoration-original.zip) · `8fb19f0fc90a428b489cdbc265c07d652769055ecf5aaf02faf1422b4eccce38`
- [canonical-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/canonical-original.zip) · `f1378b061bca446b248a5693968b8810d6ea30a2594cb3497017bd4c75cd6dbc`
- [current-history-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/current-history-original.zip) · `46e45a65e83d7649cc9220e96d43035136db180772d1475928837079bdd3a6ba`
- [current-production-coverage-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/current-production-coverage-original.zip) · `b6572d2dd2f1210a6a790745bf3e9e82cd9a4c20406ce4f7a42dc5b9b3de2a78`
- [evidence-manifest.json](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/evidence-manifest.json) · `31e08e9db0bea791854d2bb58bb8da4fd3b44f966517f5e5a80cff1bbd4f5ae5`
- [history-followthrough-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/history-followthrough-original.zip) · `e5a02c7649428c034fe4f25aa414a1b8b9ade05c44ea168eaec515cf9c4dc8b4`
- [league-entry-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/league-entry-original.zip) · `6877ddda778b5f810279293cd79aabd5b5797b7564b8a048aa3c88e43c6ab87e`
- [lifecycle-archive-warmed.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/lifecycle-archive-warmed.zip) · `afe20653f8bfe78c1ab174e6f1f9c12c88c77747d60c38a15713df3321b0bae5`
- [lifecycle-combined-read.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/lifecycle-combined-read.zip) · `fe2dd88db90d4c4622f46da8bcbec557215eb5f1c3f14bd1ecd7bf51d454ddd6`
- [lifecycle-ordinary.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/lifecycle-ordinary.zip) · `1d932990f33c57d477a86287e11949706b89f0e0ca04723fa81111020a585c26`
- [market-history-coverage-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/market-history-coverage-original.zip) · `276a0913a0bdf61721513f26f0346fbbb7d81e08f225022df085ec1986776dcf`
- [preflight-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/preflight-original.zip) · `7db1a4ecc26623d4e66b8b311996d42777e3640e8592bdeefcefa278482e63da`
- [prior-attempts.json](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/prior-attempts.json) · `5e50d77d29a6b35cbfb573e2d6638e2ec9e39b9b4529e264ad5ab8b05a582cae`
- [product-and-prior-job-logs.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/product-and-prior-job-logs.zip) · `e3b3bfd6882375f64fe217d6696b71e3e7820fef53a8e6957e44c75527eba659`
- [public-welcome-security.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/public-welcome-security.zip) · `761a2a76de1fd26341aa884ef19ca1f225c51ffb2c137bc774c51e4df175f78a`
- [resident-refresh-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/resident-refresh-original.zip) · `f4a62ad2d5572232afdc6c1d097f1d50573eccd8f34cbccc5bc5fab848eaf6eb`
- [restoration-unused-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/restoration-unused-original.zip) · `18d32294da21a20557b48dc309deacaace9387f6d3038bcbdaad2207868886f7`
- [trade-resource-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/trade-resource-original.zip) · `fd21cd6ee9f75071bfb84cf0be9cf0c7638cb33acb197efb28844190f03c2e03`

# Independent Scout task for DTOS customer readiness

Audit the delivered product independently. Report each of the 15 areas as PASS, PASS WITH LIMITATIONS, FAIL, BLOCKED or NOT TESTED. State critical, high, medium and low severity for demonstrated issues and separate future opportunities. Provide dates, steps, exact inputs and observed results. Separate source review, simulated guard tests, disposable sessions, real 2 GiB runs, public production, signed-in production, embedded browser and physical Safari. Identify what could change your launch recommendation. A successful deployment alone is insufficient.

Start with [PR 440](https://github.com/Richarddavis47/dtos/pull/440), [build 2350](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.135), [build 2351](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.136), [readiness](https://dtos.onrender.com/health/ready), [live product](https://dtos.onrender.com/), [checksums](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/SHA256SUMS), [acceptance archive](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/Customer-Experience.zip), [prior attempts](https://github.com/Richarddavis47/dtos/releases/download/v1.22.136/Prior-attempts.zip) and the [production index](https://github.com/Richarddavis47/dtos/tree/evidence/phase-5-2351/.task-evidence/phase-5-2351/production). Use the immutable release files as primary evidence. The production index is published after deployment.

Use disposable accounts and isolated fixtures for all changes, persistence checks and high-load tests. Never connect another manager's account, submit trades or lineups, change real settings, activate tracking or acknowledge owner changes. Preserve all originals. Limit signed-in owner work to authorized reads. Avoid production load tests. Redact sessions, recovery codes, personal data and private exports.

1. Compare production readiness, release target, PR head and the merged tree. Check the application tree using git rev-parse on both commits. Inventory routes against route-register/routes.json, customer standards and limitations from 2344–2350. Distinguish non-page APIs from navigable screens.
2. Walk through welcome and all three public demos with keyboard and touch. Look for illustrative values, rights-safe images and clear setup limits. With a disposable identity test open signup, recovery code rotation, session revocation, sign-out, Sleeper connection, switching, franchise identification, strategy, interrupted preparation, Home and return.
3. Compare a fresh Sleeper read with the dated public aggregates and the nearest compatible prepared results. Verify team ownership, scoring, positions, reserve membership, exact picks, completed history, Market provider date and projection coverage. Find one verified zero, missing price, incomplete lineup and stale record. Check expanded explanations and error recovery. Treat a changed source date as a new observation.
4. Repeat entry A → B → A under one disposable user and C under a second. Compare Day Traders, Granite Gridiron, Arkham Asylum and Dynasty Best Ball rules from the actual settings. Confirm ratings, picks, goals, trade drafts and review checkpoints stay scoped. Confirm no manual substitution guidance in automatic Best Ball.
5. Trace Home's primary action and supporting reason for a contender, rebuild and stale week. Activate change tracking only on a disposable account. Use two tabs and two independent sessions. Refresh, switch leagues and return. Acknowledge explicitly, submit an older form and confirm newer changes remain unread. Check partial refresh and rollover.
6. Recompute an optimal lineup independently using distinct eligible players, including linked FLEX, Superflex, K and DEF, a bye, lock, injury, missing quarterback and verified zero. Check submitted totals separately and count substitutions by distinct players. Replay customer-audit/independent-lineups.json using the listed synthetic inputs. Check that missing coverage prevents a full total.
7. Rebuild the controlled Win Now trade with Crayon Eaters. Confirm Nix 480 + Young 475 + The tankers' exact 2028-R3-1 at 211 equals 1,166. Burrow 776 + Skattebo 390 also equals 1,166. Recompute 43.00 → 58.10 and 64.10 → 44.05. Require both the owner verdict and the separate partner obstacle. Preserve the disclosure and evaluation date through contextual Back, Forward, saved offers, comparisons, failed Balance and incomplete reevaluation. Count network requests. No automatic Evaluate or Find. Check 995 for 75 with +0.01 under Rebuild is rejected, 400 for 400 with +4/+8 remains eligible and a supported 500 for 400 gain is possible. Inspect actual Shop, Trade For and Recommended output including optional rows. Compare manual replays, goals, partner incentives, protections, revisions and tested concession limits. Keep Calculator usable at a closed deadline.
8. Check Market filtering, ownership and free-agent actions, exact picks, Custom reorder by keyboard, persisted Custom effects and independent Neutral prices. Recompute 858 minus 942. Request the actual dated 941 reference before certifying it. The alternate fixture only tests the arithmetic. Compare three historical Nix trades against zero matching loaded weekly records and a missing feed. Require no unsupported trading-ease score.
9. Count active players as distinct roster members excluding reserves. Confirm current settings first. The dated Day Traders example is 11 + 15 = 26 with five of six taxi places and zero IR slots. Check full versus over, pending arrival, departed rookie and draft rollover. Only the displayed next class may consume a planned rookie spot. Later exact picks stay in the trade menu. Preview two active players for one, one for one with the second send blank and a reserve departure. Try excess fields in a local fixture. Combine a retained pick and removal, reload, Undo, Reset and Back. Check preview occupancy, disabled duplicates, eligibility, protected assets, lineup coverage, trade handoff and stale source rejection. No actual assignments should change.
10. Recompute a historical score sum and all-play result using the regular-season cutoff and overrides. Review playoff matchups separately. Check transaction trees, manager tenure, grades, Franchise Value, readiness, reports, commissioner, Offseason Plan and Competitive Window. Require dated evidence and avoid scores or probabilities inferred from missing history.
11. Inspect actual rendered results at 320×432, 375, 390 and desktop, including errors, long names, keyboard focus, touch, expansion, overflow, bottom bar, reachable Find and Evaluate, roster navigation within 600px and return state. Compare changed pixels with build 2350. Record device and browser precisely.
12. Inspect first and subsequent timing, network requests, repeated entry and cleanup. Verify actual cgroup cap 2,147,483,648 bytes, peak, memory events, process exit and cleanup for both canonical runs. Check Granite-like deferral, retries, reservations and stale responses using isolated testing.
13. Inspect the original five planner failures and rerun tests.test_roster_space_planner against both source trees in separate disposable worktrees. Review the narrow query change, authentication scope and untouched pricing and ranking paths. Check for adjacent regressions.
14. Check all 13 jobs, ten validation gates per environment and full test identity including repeats. Compare the publisher commit, preparation and publication runs. Download all 23 release files and run sha256sum -c SHA256SUMS. Compare served asset bytes with git show for the exact validated application tree.
15. Give an independent go, conditional go or hold decision. List every inaccessible case separately, any outstanding risk to a customer and the smallest next verification that could resolve it. Do not infer a physical-device pass from responsive captures.
