# DTOS Phase 8F · Production report

**v1.22.156, build 2371 is published and live.** League now opens with a matchup and compact standings. Customers can see where a projected gap comes from by expanding the slot breakdown. The reports lead with the evidence needed to judge this week, season performance or a manager's decisions. No pricing, Trade qualification or forecast algorithm was introduced.

**Acceptance remains open for signed-in production, physical iPhone Safari and 56 inherited fields.** These limits are independent of release integrity. The owner gallery shows responsive Chromium with disposable data. No live league data was modified.

## Release identity

| Item | Verified record |
|---|---|
| Release | v1.22.156 · build 2371 · immutable ID 506136905 |
| PR | #461 · feat/v1.22.156-phase-8f |
| Validated candidate | 750fb899c4849fcd24310b69d2af77166cedb0a1 |
| Application tree | 076ddd7f7a6b22f4412f8297ec195bc676b3f8d0 |
| Main and tag | 8f21b984d64ba33745628c5dcd249de6c7cf94b4 |
| Render | dep-dcrj5tc0916s73bn83kg |
| Publisher | 8946c1d4f98ad4241a047dd496bc95c9b5b0306c |
| Prior live release | v1.22.155 · 2370 · immutable ID 505674095 |
| Rollback commit | 4803e3cfed6b6759f62597c91b7328eac5d874c5 |
| Rollback tree | a5404e00090987500ba43b22701e889c77f4e912 |
| Candidate evidence | 749c43813178aab2a9259443b96810c084abc3a5 |

## Release and recovery timeline

All times in this section are January 1, 2027 UTC. These are operational records. Eastern Time remains the customer display standard.

Assembly run 53090649009 stopped because the verified execution file was in staging but absent at the relative path read by the guard. I placed the same verified bytes at that path. Run 53090751281 then correctly stopped on a stale 2370 visual workflow path. I pinned the exact 2371 path alongside the already bound workflow commit, branch and artifact. Run 53090924957 passed all 194 publisher tests, checked visual origins and reassembled the two archives. The three transport files were classified as binary. Independent local readback reassembled and verified both archive digests. The application source stayed fixed.

Guarded preparation 53091147812 signed off on the original candidate. The independent download of all 26 draft assets finished at 05:00:18. The pre-merge script initially looked for the draft flag in the readback rather than the certificate. It stopped before submitting any merge. Reading the certificate and independently checking the live draft confirmed the required state. The squash merge completed at 05:00:36. The application tree did not change.

Guarded publication 53091715752 verified the preparation on the same publisher revision. Both operations fetched the rollback tag, merged baseline, reviewed alias and candidate. Independent immutable readback finished at 05:03:20. All 26 IDs, sizes and SHA-256 digests agreed with the draft and final certificates. They totaled 474,403,104 bytes. The release manifest lists 24 payloads. SHA256SUMS covers those and the manifest, and both certificates cover the checksum file too.

The permanent preflight and recovery tools now live on main. A normal local selection and four other fallback controls ran in both canonical suites. See validation/fallback-events.json for the ten observed start and stop pairs. The full validation here used two independent GitHub runners because both storage probes failed. A full local run was not executed. The source-specific publisher, plan and execution evidence are isolated. Every future release needs fresh admission for its own source.

The release and original workspaces now have clean main branches at the same revision. The feature branch was removed locally and remotely. Low storage still limits future local validation. I used a separate working copy and verified duplicates before removing temporary render copies. Historical evidence and rollback references were retained. The full system volume still needs maintenance before another local canonical run. No paid capacity, Docker pruning, change to branch protections or merge of PR #449 was used.

## Production health

Render switched to the merged revision in deployment dep-dcrj5tc0916s73bn83kg. During the restart I observed five HTTP 502 responses across readiness and liveness probes. Render reported live at 05:02:19. At 05:02:29.998 the public ready endpoint returned 200 with the correct build and merge revision. Liveness, welcome and sign-in returned 200 and both anonymous private probes returned 401. The publisher recorded a separate passing production smoke check.

Five directly served CSS, JavaScript and font files matched the merged source byte for byte. The first probe of /static/css/club.css returned 404. The two changed CSS files club.css and league_board.css are injected as inline styles for signed-in pages by dtos_app.py. They were inspected in mounted browser routes and verified in the deployed source tree. I could not inspect those inline bytes in a live customer session. The available restricted inspection credential returned 401 for identity and matchup data. No authentication was bypassed.

The Render scan covered 628 application lines from deployment start through 2027-01-01T05:04:52Z. It contained no exception, nonzero OOM indication or application 5xx after recovery. The dedicated request feed returned no rows. This evidence establishes the observed window only. It cannot establish continuous uptime or the total number of customers affected by the restart.

## What remains

Four inherited field checks closed. The other 56 are listed in inherited-queue.csv. Independent real-account checks, hardware Safari, keyboard overlap and assistive technology remain open. At 320px some matchup scores require scrolling and measured Back restoration differed by 37 pixels. Complete archive and commissioner administration, account and onboarding work belong to 8G. Sitewide consistency, physical device and unresolved parity work belong to 8H. Commercial readiness and intelligence extensions remain separate.

## Evidence guide

The full-resolution screen ZIPs, baseline comparisons, League-gallery.pdf, controls and failed-attempt records remain in the candidate directory at the revision above. This production directory contains both receipts, check inventories and the updated acceptance register. The compact downloadable ZIP includes the reports, ledgers and validation records. Media is split out to keep phone downloads below 20 MB per file. See the evidence index and SHA256SUMS for integrity.

## Validation evidence

| Run | GitHub ID | Tests | Files | Peak bytes | Minutes |
|---|---|---|---|---|---|
| Canonical | 53080290115 | 5,203 | 962 | 1,753,702,400 | 90.44 |
| Independent | 53080312242 | 5,203 | 962 | 1,641,295,872 | 65.04 |

Both ten-gate runs passed with the same ordered execution starts and stops. Their 5,203 executions represent 5,182 distinct test identities, with repeated cases counted at their actual multiplicity. The original archives and separate runner, boot, process, runtime and input identities are recorded under controls. Both executions used the same application commit and tree with a kernel memory limit of 2,147,483,648 bytes, no swap and a two-CPU quota. Neither recorded an OOM or remaining descendants. The 13 applicable PR jobs passed. Product Browser recorded 1,112 tests. No superseded run supplied a passing gate.

For the 76 standing acceptance pairs, 30 screenshots changed byte identity. The standing files are separate from the additional phone scenarios. The production account and physical iPhone checks stay open.

League puts the selected matchup ahead of the standings. The phone shows the week selector, report links and franchise rows together. On desktop the adjacent columns use the extra width. The score table and longer trade activity are still reachable.

The empty Week 1 schedule keeps the current week, Back and retry path visible. The report places season and week beside the green Open report action. Its explanation tells the reader that missing results do not count as zero.

The Manager Grades sample explains that profiles have not been prepared. A missing grade carries no fabricated score. Front Office leads with the franchise and keeps the long supporting analysis below the report links.

The commissioner comparison changed in the timestamp region. My Team differed in a small region around the goal selector at two widths. On the sampled player view, the missing PPG and projected figures remain distinct from the Market value of 500. The same image fallback, lack of Custom pricing and Compare action are present. No new assessment was inferred from a missing sample.

Home, Market, Picks, settings and Transactions retain their standing screenshot bytes. All 76 candidate receipts report no horizontal overflow. Full-page captures can show the fixed navigation mid-image. The separate viewport checks exercise the phone layouts and disclosure controls.

## What changed for the customer

League now opens on the selected matchup with a signed difference when both values exist, a week control, four report links and standings. Franchise marks stay visible when a logo fails. The standings identify whose record is shown, how the table was ordered and which results support the streak. The schedule calls out the closest eligible projection. Individual games connect that difference to the players assigned to each slot. These are views of existing evidence. They do not create new forecast, Trade, pricing or eligibility models.

Season Performance leads with a paired scoring comparison. Weekly Coaching leads with the recorded score. The competitive outlook links draft holdings to exact ownership. Manager Grades distinguishes an assessment of decisions from roster strength, preserving dated evidence and insufficient samples. A shared warning covers an entirely retained cohort. Individual limitations stay attached to the applicable card.

A customer looking for a game can open League, check this week, tap All matchups, select a pairing and open Both lineups by slot. The bar shows the difference from the named side. Expand it for the actual numbers. For a team construction question use Power rankings, open a franchise, then inspect its roster and depth. Any pending lineup change still belongs in Sleeper.

## Reference and scope

The League plate, matchup plate and grades plate from 8A and the approved 8B League preview appear in League-gallery.pdf. They establish the visual direction. Earlier production references, the 7G preservation supplement and prior field records are indexed in references.csv. League builds on the signed-in Club shell with the existing bottom navigation, compact numerals and protected portrait behavior. It adds shared comparison bars, franchise marks, disclosures and report navigation. The component and release guides are in the application docs and included here. The account, league administration and broader archive journeys stay with 8G. The 8H review should address short-screen header space, long names and final parity.

The scope audit covers 18 named destinations in routes.csv. The original 936 fields and 1,052 interaction entries retain their source, previous location, state and new path. A route mapping is a pointer to where to check. It provides no evidence that every variant worked. Of 60 inherited obligations, the authenticated four-format depth replay matched F0322, F0568, F0569 and F0570. The remaining 56 are listed separately from the wider 8F state backlog. There are 55 named mounted examples in field-observations.csv. Their labels and sample controls should be checked against the associated data and permissions before full parity sign-off.

## Independent football checks

The calculation ledger records 75 comparisons. The standing probes use 80 anonymized franchise-weeks across four completed weeks from the Day Traders and Arkham Asylum captures. The independent calculation rebuilds wins, losses, ties and head-to-head streaks from opponent pairs. It reads exact points for and against from the separate roster integer and hundredths fields. On equal schedules it sorts by two units per win and one per tie followed by source points. This matched the sample order. The test does not establish a universal order for divisions, median games or custom rules. When the official seed is uncertain, the existing order qualification matters.

Eight records differed by one or two hundredths between the source roster fields and a sum of weekly observations. In the Arkham sample, roster 4 had 297.43 official points against a weekly sum of 297.45. An initial exact-equality assumption failed. The display keeps the source totals. score-reconciliation.csv shows the separate readings and the difference. The paired average uses only weeks in which the league mean and the franchise score are both present. The one-week example scores 12.00 against 14.00, so it shows 2.00 below and labels the single observation in an 11-week period as partial.

The selected pregame score of 21.40 versus 19.30 has a 2.10 edge. The highlighted game in that league is closer at 15.00 versus 14.72. The deterministic choice requires confirmed opponents and at least two eligible pregame games. It sorts by absolute projected margin, larger combined score, then stable game key. The label cannot establish playoff stakes or certainty. The head-to-head streak only uses admitted completed results. The 2025 placement-one bracket in the captured source shows franchise 1 ahead of 8. The trophy represents the prior franchise, with continuity and source checks. A current owner cannot inherit an earlier manager’s personal achievement.

The larger lineup fixture shows 128.80 versus 118.70, or +10.10. Every player contributes once through the assigned slot. Superflex and FLEX remain independent assignment groups. Both sides must have the same slot counts and reconcile to the totals. Duplicate players, missing points, absent assignments and unexplained adjustments suppress the comparison. Actual scoring and original projections are kept separate. Scripted assignments use the three captured managed configurations and an additional controlled Best Ball lineup. The four assignment examples use disposable data. Only the two identified leagues contributed complete historical weekly source captures here.

The championship control first withholds a combined result. Once complete, 145.50 + 99.50 gives 245.00 and 165.25 + 62.75 gives 228.00. The full-round margin is 17.00. The second week alone has a different margin. A visual review caught that distinction before release. The scoreboard now leads with the full round and keeps the component scores available. Byes, advancement, consolation and unsupported formats remain subject to the existing bracket evidence.

For grades, two tied three-decision samples ranked second behind the stronger comparable sample. The singleton did not get an overall peer rank. The independent median of eligible trade-category scores was 77.5. A results-category sample can have a different denominator. This checks cohort handling and the use of recorded categories. It does not recalibrate the grades, turn a small sample into a personality assessment, or measure future manager performance. Pre-lock advice and retrospective lineup opportunities also remain separate.

## Browser, navigation and performance

Production routing functions and templates were mounted with a disposable TestClient, injected league and membership contexts, prepared scores and local static files. Photos from outside the fixture were blocked. These records exercise real rendering without acquiring current customer data. Four additional authenticated fixture pairs used real session boundaries. The anonymous request was denied. Removing one peer’s depth evidence still allowed the roster and picks to open. The viewer-only controls stayed separate. No Trade Evaluate or Find calls were observed on those paths.

The side-by-side gallery uses the same synthetic scenarios before and after. The 18 states cover 320×432, 375×667, 390×844, 430×932, 768×1024, 1280×900, landscape 844×390 and a 360×760 enlarged-root-font case. Responsive Chromium used a non-Eastern timezone and reduced motion. There were zero horizontal overflows across the 144 candidate frames. The three baseline overflows occurred in the team directory. No measured score label wrapped. The 63 keyboard openings also had no horizontal overflow. The additional 60 requests in four large-lineup samples were lazy portrait attempts against the blocked image host. The slot expansion itself did not fetch scores.

Touch journeys retained Week 3 through League, schedule, game, slot disclosure, browser Back and Forward at four widths. Schedule scroll position returned exactly at 390, tablet and desktop. The 320px capture returned 37 pixels from the measured link position. Its first screen has more navigation and requires scrolling to reach some scores. Hardware Safari, screen-reader usability, software keyboard overlap and customer comprehension times remain unverified.

Each server sample is the initial request for that view and three repetitions in the same process. The warm metric is their median. The draw interval runs from Chromium navigation through the font-ready observation in a fresh context with the prepared document. It includes scripts and layout. It excludes actual customer network, upstream latency and production cache activity. The server and browser figures should not be added together as a live latency guarantee. The two batches ran sequentially with different host load. No causal speed claim follows from this sample.

| Build | View | First ms | Warm ms | Draw ms | Requests |
|---|---|---|---|---|---|
| 2370 | league | 221.45 | 16.98 | 785.06 | 5 |
| 2370 | schedule | 65.82 | 49.18 | 431.77 | 6 |
| 2370 | game | 18.12 | 6.42 | 517.24 | 8 |
| 2370 | grades | 59.45 | 5.77 | 320.81 | 4 |
| 2370 | season | 61.42 | 21.23 | 1237.59 | 5 |
| 2370 | window | 404.58 | 10.76 | 341.22 | 5 |
| 2370 | front | 634.64 | 14.26 | 413.02 | 4 |
| 2370 | large | 63.35 | 11.17 | 855.11 | 20 |
| 2370 | graded | 72.2 | 31.77 | 697.0 | 4 |
| 2371 | league | 94.18 | 8.03 | 191.0 | 5 |
| 2371 | schedule | 11.9 | 5.51 | 341.49 | 6 |
| 2371 | game | 20.44 | 5.69 | 266.22 | 8 |
| 2371 | grades | 25.32 | 3.12 | 242.53 | 4 |
| 2371 | season | 12.5 | 6.8 | 217.39 | 5 |
| 2371 | window | 37.08 | 5.48 | 270.0 | 5 |
| 2371 | front | 46.14 | 6.25 | 310.47 | 4 |
| 2371 | large | 41.01 | 7.03 | 339.02 | 14 |
| 2371 | graded | 51.35 | 21.53 | 223.55 | 4 |

The median HTML size at 390px rose from 79,346.5 to 95,492.5 bytes. The median DOM grew from 266 to 284.5 elements, with five requests in both samples. Median draw time was 591.82 and 246.20 ms respectively. Peak Python driver RSS was 91,340 and 94,116 KiB. The two Python driver batches ended at 12.485 and 9.417 CPU seconds before, then 7.777 and 5.040 seconds after. These process observations exclude browser subprocesses. The independently controlled kernel receipts are the basis of resource acceptance. Image delivery, real mobile latency and live cache restoration time need field observation. The reports reuse prepared evidence and add no permanent provider store.

## Execution continuity and safety

The normal release uses local and hosted validation. Both preflight samples on the final source recorded 7,811,325,952 bytes of scratch capacity against an 8 GiB requirement, and zero bytes available on the Docker volume. The installed image measured 1,146,814,470 bytes and had incompatible packages. The stored plan records scratch space as the first failed test. The block volume also independently disqualified local execution. Earlier in development, a small local cgroup probe succeeded. A later targeted container failed when the volume filled. I retained a verified rollback archive, removed only a disposable clean checkout and used separate temporary space for the working copy. No Docker pruning or increase in spending occurred.

The previous two candidate pairs exposed product failures. Those failures stayed bound to the original source. The January correction keeps a still-active scoring season open. A later cache test showed that adding season after the player ID broke the cache eviction identity contract. The final key includes the same fields with the player ID last. A bounded Linux preflight on this commit passed 20 targeted cache and calendar tests before either final canonical suite started. Prior records, including the failed jobs and their source IDs, remain separate from the two release executions.

The final capture compared each character available in the earlier depth sample after normalizing the clock. A 10 PM timestamp had shifted the arbitrary 1,900-character excerpt boundary one character earlier than the original single-digit hour. Extending the capture before normalization restored the last character. Access results, roster and pick availability, player names and numerical outcomes still had to match.

The source-bound planner verifies the active PR, tooling changes, candidate and application tree. A genuinely unhealthy infrastructure preflight may use a second standard Ubuntu runner. Product failures, assertion errors, slow jobs and application OOMs cannot change the lane. Failed and expired receipts require investigation. Source-and-stage concurrency, a create-only reference, stored digests and a direct-parent check protect recovery. After an interruption the stages command can reconstruct the plan from the original branch and reattach to eligible jobs. A compatible candidate still needs full original-archive verification. Publisher admission binds these checks to this candidate. Do not reuse a sealed plan or certificate on another build.

The 36-package lock fixes FastAPI 0.170.8 and Playwright 1.63.0. The canonical bootstrap checks Python 3.14.3, Chromium 156.0.8078.159, Bookworm, the pinned image digest, resolved Python packages and sealed observer inputs. The execution pair also checks package manifests and runner evidence. Host runners and resulting image identities are recorded separately. Local exploratory Chromium 151 and Python 3.12 do not count as a canonical run.

The public-repository preflight recorded 1,605 workflow artifacts totaling 16,472,249,946 bytes. One extra 160-minute canonical job and three 55-minute supplemental timeouts give a maximum 325 additional standard runner minutes for one fallback dispatch. This is a ceiling for that dispatch, separate from PR checks, superseded executions, standing review, assembly and publication. No private runner allowance, charges or credit balance were assumed. This implementation stops for verification if free standard execution cannot be established. The two-run policy requires distinct runner and boot identities, matching execution inventories, real memory and CPU limits, and clean teardown. It does not authorize paid capacity.

Fourteen supplemental groups included 232 tests and four runtime procedures. The largest observed peak was 1,831,702,528 bytes. Each original archive matched GitHub’s digest. See controls/supplemental.json for inventory and before/after enforcement. Natural failures and recovery steps are in prior/README.md. The new-year correction keeps an unrenewed 2026 league in the same season on January 1. The two failed canonical runs uncovered a second boundary in player scoring summaries. The historical player record now uses the established NFL calendar to determine when the regular scoring window has closed, including a cached profile. Missing weeks still remain missing at closure. Neither fix changes stored scores, historical dates or game locks. Smaller fixes addressed uppercase score labels, narrow-number wrapping, portrait fallbacks and round-score emphasis. Superseded jobs supply diagnostic evidence only.

The first Product Browser job on the final source reached the workflow's 45-minute limit after checkout took 24 minutes and 26 seconds. The log ended during the authenticated tests without a completion record. The incomplete Trade resource ZIP is only evidence of that interruption. I preserved its original bytes and verified all parts after retrieving them remotely. GitHub retried just the cancelled job, keeping the six passing sibling jobs and both canonical runs. The 45-minute ceiling and individual test limits did not change. See prior/browser-interruption.json and the run timing table. The retry setup interval in the timing table includes the earlier attempt.

The isolated verification script initially resolved the application tools directory instead of the publisher package. Running the checker with the isolated publisher path resolved the import. It used the same three downloaded archives. For future runs, reserve the full scratch and Docker budgets before checkout. Use an isolated fresh Git workspace if the original overlay cannot write. Measure the cost of a full-history checkout separately before proposing any change to those workflow requirements.

## Requirement register

| # | Area | Result | Coverage |
|---|---|---|---|
| 01 | Execution | Released | The same application tree passed the gates, merged and reached ready state. See the release timeline. |
| 02 | Baseline | Verified | Build 2370, PR #460, immutable rollback, merge and alias trees reconciled. Design and prior ledgers inform this change. |
| 03 | Standing fallback | Tested with limits | The registered 2371 plan records low scratch capacity and an exhausted Docker volume. Normal selection is covered by controls. A second complete local run is impossible on this executor. |
| 04 | Scope | Mapped | 18 entry points classified against the original route inventory. Existing administrative and archival dependencies stay on their routes. |
| 05 | Personality | Observed sample | Franchise crests, the selected game, prior champion, streaks and a featured close projection use league observations. |
| 06 | League | Observed sample | The week and franchise pairing lead into reports and the standings. No new playoff probabilities or persistent preferences. |
| 07 | Standings | Observed sample | PF, record, streak and rank context remain distinct. Full PF/PA, schedule and ties remain in evidence. Cut lines have separate qualification rules. |
| 08 | History | Qualified | A prior-season bracket determines the franchise trophy. Unknown continuity cannot establish a replacement manager’s title. No new all-time claim. |
| 09 | Power | Qualified | The directory exposes the existing team assessment. Missing comparable inputs can leave a team unranked. There is no new prediction or historical trend. |
| 10 | Highlights | Observed sample | Rank eligible pregame games by smallest projected margin, greater total then game key. Require competition. Streaks use completed head-to-head outcomes. |
| 11 | Schedule | Observed sample | Selected week, disclosure, prior and next links, standings and detail paths remain separate. |
| 12 | Matchup | Observed sample | Paired cards and aligned players retain submitted, automatic, projected and scored semantics. Missing lineups stay qualified. |
| 13 | Slot edges | Tested | Assigned slots reconcile to each side. Missing, duplicate, adjusted and incompatible cases withhold the comparison. |
| 14 | Playoffs | Qualified | Completed two-week total and weekly components were checked. Bracket and checklist follow existing observations. Nonstandard outcomes still require supported sources. |
| 15 | Season | Tested | Lead with matched per-week scoring difference. The denominator and full sample are accessible. Unmatched weeks are omitted. |
| 16 | Coaching | Observed sample | Actual score precedes the comparison. The existing pre-lock evidence rules stay intact. No outcome or success rate derived from hindsight. |
| 17 | Grades | Observed sample | Shared limitations, category evidence, eligible peers and absent grades were exercised. A missing grade carries no invented penalty. |
| 18 | Manager and team | Qualified | Existing profile, activity, period, team and available actions remain scoped. Independent live account identity still requires a permitted session. |
| 19 | Front Office | Observed sample | Report shortcuts, dated history and future picks use existing strategy and team evidence. No new risk or valuation model. |
| 20 | Analytics | Observed sample | Signed labels and the paired score list give numerical alternatives to slot and recent-form bars. |
| 21 | Time and language | Tested sample | The earlier lock in the postseason fixture rendered with date, AM/PM and Eastern zone on a Pacific browser. Ambiguous date behavior is unchanged. |
| 22 | Preservation | Open items | 936 fields, 1,052 interactions, 55 named examples. Four inherited examples matched. 56 inherited obligations still await confirmation. Further individually mapped states remain open. |
| 23 | Independent arithmetic | Sampled | 75 controlled comparisons. Exact PF/PA and rounded weekly totals differ for eight records. Preserve both and retain the official fields. |
| 24 | Prior phases | Regression scope | Keep 8C–E controls, including saved prices, source identity and separate partner warnings. Historical research panels were not rerun for presentation-only changes. |
| 25 | Visual and mobile | Partial | Responsive Chromium inspected at eight settings. No physical Safari or real-device keyboard sign-off. Some short screens require scrolling. |
| 26 | Performance | Sampled | First and warm route samples, fresh browser draw, image behavior, process peaks and job limits are separate measures. |
| 27 | Release | Released with open customer checks | Both canonical runs, 13 applicable checks, supplementals, sealed preparation, two attachment readbacks and deployment verified. Signed-in production and physical Safari are unverified. |
| 28 | Roadmap | Preserved | 8G covers remaining customer surfaces including administrative and archival pages. 8H covers refinements and final parity. Commercial readiness remains independent. |
| 29 | Delivery | Delivered | Source-bound report, ledgers, checksum lists, owner gallery and separate Scout assignment. Physical device and inherited review remain open. |
