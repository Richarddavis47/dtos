# DTOS • Team workspace

Phase 8C • v1.22.153 • build 2368 • [Pull request 458](https://github.com/Richarddavis47/dtos/pull/458)

## Owner verdict

The new My Team opens on the searchable roster, the lineup explains who changes slots together, and the planner puts the effect of a hypothetical move above the form. These are the clearest improvements. The tradeoffs are extra rendering work, less room while the phone keyboard is up, and a longer path to the last lineup action when several players change slots. Start with the phone gallery. Its real application screens use disposable teams and controlled football inputs. The reference screen examples use their own illustrative data. They do not describe a customer's account.

## Production identity

[Application](https://dtos.onrender.com) · [Immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.153) · [All 23 changed files](https://github.com/Richarddavis47/dtos/pull/458/files)

- Production, main and tag target are [9b552ef8969ab43379f795087f26ec1cafed8f1a](https://github.com/Richarddavis47/dtos/commit/9b552ef8969ab43379f795087f26ec1cafed8f1a).
- Validated candidate e4000ee2eb1025b0f8b3363ed0bc52f000b63071 on feat/v1.22.153-phase-8c. The tree shared by the PR head and merged code is dee529236d2f172389cd34f7353cfed3af0250db.
- Render deployment dep-dcqouks9v7es73e4dif0 went live at 23:11:44 UTC on December 30, 2026.
- The immutable rollback reference is [v1.22.152, build 2367](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.152) at 1e35cd76176bbe3781e00a741c2252ea4b6e4af5, tree a91cf36266543069389f23be3986546bc1bef4e6.

## How the experience changes

### Home and navigation

The five primary destinations, league switcher, account access and contextual Back sit in the signed-in shell. On a phone the bottom navigation reserves scroll clearance including safe areas. On desktop the destinations move to the header. A long league label folds to two lines until opened. Links, authorization, deep links, history and secondary menus stay with the server and page scripts. Public welcome and account examples matched the previous standing images at all four sizes.

Home leads with the existing priority, material risk and explicit action. Compact team identities and matchup scores support that decision. Actual and projected states remain distinct. A tie is a tie. An uncertain, offseason or unsupported matchup can be absent. The sample with a projected tie has prepared lineup evidence but lacks a sync receipt. Its warning remains visible. A page view never substitutes for starting tracking or marking a review. History, stale writes, first visits, switching teams and account changes keep their original protections.

### Players and depth

My Team exposes Roster, Lineup, Byes and Picks, with Players, Outlook, Depth and applicable Targets and Space shortcuts. Search matches name or position. The return path retains the team and section. Player identity, assignment, status and scores stay separate. Supported identities use the existing image path. The fixed image box retains a silhouette when a portrait is missing or broken. Public demo restrictions remain. Headshots depend on the permitted external source.

Depth leads with the football consequence when supported. In the prepared example, removing Young allows London to enter through a legal lineup reshuffle. That costs 5.80 weekly points. Calling London the backup quarterback would be misleading. Single-absence costs cannot be added together. Missing peer data limits the comparison without preventing access to team sections. The mixed starter/reserve case and league-depth routes remain covered.

### Lineup

The change board shows the actual submission and suggested legal configuration side by side. It prioritizes the first affected kickoff and associates conditions with the affected player. In a controlled three-change example the +3.80 belongs to the combined move. The gallery shows another case where one personnel change requires four assignments. The projection rises from 75.50 to 81.30. The combined +5.80 depends on availability. If that player cannot play, recheck before using the group. No individual contribution is inferred by division or by ignoring slot dependencies.

The PPG column uses the existing season average of available completed NFL games scored under the applicable league rules. League, scoring fingerprint, season, distinct weeks, completed boundary and sample counts must agree. Missing scoring components cannot establish a valid average. The disclosure gives the sample and cutoff. A partial season is possible. A roster appearance alone cannot prove a game played. PROJ is the applicable weekly forecast. An unsupported value is a dash. Verified zeroes and negatives are numbers.

Actual and suggested starters, the bench, reserves, linked moves, eligibility and locks retain their own evidence. Best Ball scoring cannot be graded as a manager's start or sit choice. The optimizer and forecast accountability contracts stay intact. Pre-lock delivery and later actual performance require separate evidence. Eastern displays use America/New_York with EST and EDT. UTC instants, dates and deadlines retain their meanings.

### Picks and roster space

Team picks distinguish original, acquired and traded-away rights by year. A known selection differs from an estimated tier or range. Conflicting year evidence stays unresolved. Dossiers and Shop links require supported identities and applicable ownership. The league ledger shows current transfers apart from older or uncertain records. It cannot establish every holding. Supported Market evidence remains available. Personal quotes stay in My DTOS and the existing Custom trade flows. A list without a scoped personal quote does not receive an invented Custom column.

The planner shows active space separately from taxi, IR, conditional eligibility and draft arrivals. Missing limits require confirmation. The gallery shows 23 of 25 becoming 22 of 25. The independent journey starts at 22 of 22, retains both outgoing players, reaches 21 of 22, keeps the 2029 selection available to trade and restores the preview via Back and Forward. A separate calculation confirmed that 26 of 26 is full with no excess while taxi holds five of six. Upcoming draft arrivals consume modeled space. Later picks do not arrive early. These are hypothetical moves with no Sleeper writes.

## Original design and measured changes

The [8A archive](https://github.com/Richarddavis47/dtos/tree/aab061906cc2c05b064e667fc9eebacd63674eee) provided 13 visually inspected original mockups, 461 baseline screens and the preservation records. The [8B owner preview](https://github.com/Richarddavis47/dtos/tree/37c51efbccd316b85e4dea399e283ea4c3fa65e4/.task-evidence/phase-8b/owner) supplied the primary visual direction. The [7G supplement](https://github.com/Richarddavis47/dtos/blob/5100159fe4273b8195bf0a9b822679c1eac243bc/.task-evidence/phase-7g-2367/production/final/preservation.md) supplied the newer obligations. Their 561, 151 and 63 checksums respectively matched. Neither the standalone application nor its data is deployed.

The gallery uses aligned examples where 8B supplied a counterpart. The transfer ledger and planner use direct production comparisons. The board retains more evidence than the reference, especially where conditions affect the action. On the 390 by 844 viewport the broader study measured the following changes.

- First Home decision moved from 227 to 216 pixels from the viewport top. Its action moved from 350 to 352.
- First roster row moved from 517 to 418, with three complete rows visible instead of two. First pick moved from 454 to 368, with two complete rows instead of one.
- The first visible lineup comparison row moved from 707 to 295. The later lineup action moved down from 379 to 841. The preceding comparison keeps the risk visible.
- Simulated move result moved from 933 to 273. The planned moves and replacement warning remain reachable.

The 121 measurements cover 320 by 432, 375, 390, 430, 768, 844 landscape and 1280 widths. No measured horizontal overflow was found. The separate standing review inspected all 76 images across 18 families. 67 changed and nine matched. Real fixture interactions exercised touch, keyboard focus, broken media, Back, reduced motion, larger text and loading or missing states. A reduced 390 by 385 viewport kept the input, clear control and count visible. It left little room for the first result until scrolling. This simulates reduced space only. On narrow unmigrated pages the Market placeholder is short and long standings names wrap awkwardly. Physical Safari, VoiceOver and signed-in owner acceptance remain open.

## Intelligence and evidence boundaries

All 936 field entries remain in preservation.csv. Of 144 in scope, 34 have a rendered example, 23 a specific control, three a conditional history path and 84 a mapped destination still needing individual confirmation. The other 792 belong to later phases. All 1,052 interaction records remain in interactions.csv. The 160 in scope have route coverage, with individual variants still open. The remaining 892 are deferred. A suite pass cannot certify every state. See post-2360.csv and executions.csv for later obligations and individual test execution counts.

The authenticated disposable routes used prepared profiles covering the four established formats and different QB, FLEX, defense, kicking, managed and automatic conditions. This is representative coverage. No owner team was used to make changes. Cross-surface boundaries retain current versus saved evidence, estimates, Neutral and Custom pricing, exact picks and the partner's separate perspective.

- The frozen Goff for Jones and exact 2027 third replay agreed across releases. With either McCarthy status it returned Hold Your QB and was ineligible. The two totals were 508 and 497, the weekly loss was 10.0713 and Week 13 lost the last projected backup.
- The saved Burrow review retains Nix 480, Young 475 and the exact original-franchise 2028 third 211 versus Burrow 776 and Skattebo 390. Both sides total 1,166. The +15.10 and −20.05 lineup effects remain distinct, including the partner warning.
- Regression controls include the 995 for 75 rejection, 400 for 400 with +4 and +8, failed Balance and incomplete reevaluation preservation, explicit discovery, roster and protected-asset checks, saved reviews, Custom reconciliation, deadlines, account separation and historical forecasts. No pricing, discovery, billing or forecasting model change was introduced.

## Performance and resource impact

In the serial matched 390 by 844 run, first and revisited Home times changed from 1,020 and 535 ms to 1,501 and 563 ms. Roster changed from 383 and 293 ms to 502 and 464 ms. Lineup, Picks and Depth transitions changed from 62, 55 and 72 ms to 64, 78 and 78 ms. No additional network requests were measured for those three in-document transitions. The ledger changed from 178 to 253 ms. Planner and simulated move changed from 555 and 681 ms to 830 and 470 ms.

Decoded Home and roster documents grew from 78,458 and 125,262 bytes to 93,363 and 151,773. Requests changed from nine and 13 to ten and 14. A 31,492-byte font is local. Roster DOM grew from 1,026 to 1,270 elements, visible loaded images from five to seven and sampled first roster JavaScript heap from 2,404,058 to 3,245,154 bytes. The capture sequence used 20.51 versus 24.22 CPU seconds. Kernel peaks after each session were 872,202,240 and 925,126,656 bytes. The second peak includes the earlier run. No OOM events occurred.

Each session started fresh Chromium and Python processes in one bounded cgroup. Timings include local test transport, waiting for content and font readiness, and two frames. CPU includes captures. The harness served prepared portraits at the existing image path and exercised a failed load. First roster layout-shift sums were 0.213 and 0.195. Revisited sums were 0.213 and 0.290. These sums accumulate over document life without recent input. They cannot substitute for field Core Web Vitals. Additional rendering cost and movement deserve follow-up before adding more player statistics.

Use paired.csv for identical steps. The wider performance.csv includes additional filter, fallback and enlargement exercises. In the paired run the comparison row moved from 877 to 437 and the later action from 549 to 983. Both samples show an earlier comparison and later action. Routed test transport cannot establish real cache hit rates, end-user speed or human comprehension time. No automatic evaluation, discovery or provider fetch was needed in the prepared comparison.

## Validation and recovery

Both independent canonical runs passed all ten gates with 5,182 executions per environment and matching test identities. Local took 2 h 29 min 47 s, peaking at 1,687,482,368 bytes. Hosted took 1 h 6 min 30 s, peaking at 1,692,819,456 bytes. Both used actual kernel enforcement for descendants, two CPUs, 2 GiB of memory, no swap and zero OOM events. The runs overlapped. The longer local run controlled when resource-sensitive supplemental work could begin.

The final 13 hosted jobs passed. Product Browser recorded 833, 38 and 239 executions. The 126 focused checks and other suites overlap with canonical coverage. Route validation recorded 306 method registrations, 261 OpenAPI paths and no duplicates. The immutable release contains the original validation records, fixture isolation, source preservation, harness checks, supplemental recovery and prior failures.

- An early keyboard rule moved the navigation on blur and shifted a button 62px between press and release. Four hosted errors were preserved. Retaining its stable footprint fixed the interaction. The focus transition has a regression check.
- A public welcome job exceeded the checkout timeout. It produced no application test result. The same job completed on a fresh runner.
- Two subcases on the second source put Market search at 430.58 and 410.58px instead of within 400px. The two-line closed league name expands in full on open. The multi-account journey passed in 223.23 seconds, followed by full independent validation. Superseded local runs were stopped and preserved.
- The initial evidence inputs totaled 641,099,813 bytes against a 532,676,608-byte test boundary. Three superseded archives were preserved as [verified independent downloads](https://github.com/Richarddavis47/dtos/tree/0e0b7d88c3856c550a5a932fd801519b9aef892b/.task-evidence/phase-8c-2368/attempts). A fresh readback reconstructed all three byte for byte. The release includes logs, failed plan, hashes and recovery instructions. All 184 publisher tests passed with the original ceiling. The application source remained unchanged.
- The cloud workstation disconnected during the merged startup check. Its unfinished smoke was given no credit. The release workflow continued independently. The final evidence and gallery were reconstructed from the original sealed measurements and images. A fresh checkout verified the exact merged application, startup, published files and live public reads in an isolated GitHub job. The earlier workstation's local checkout status after disconnection is unconfirmed.

## Release and production record

GitHub [preparation](https://github.com/Richarddavis47/dtos/actions/runs/52858402104) and [publication](https://github.com/Richarddavis47/dtos/actions/runs/52859439554) ran from publisher 185794d3350c4a4c32c4463222fa25cf13247c0e. Preparation completed at 2026-12-30T23:09:07Z. The independent pre-merge download finished at 23:09:53 UTC. Its observed summary and authoritative certificate supply the reconstructed draft receipt. The exact pull request merged at 2026-12-30T23:10:09Z. Publication ran at 2026-12-30T23:10:17Z, with the release published at 2026-12-30T23:15:51Z. Both certificates and the 13 job results were checked against the source.

All 23 release attachments, totaling 519,510,572 bytes, were independently downloaded and hashed before merge and again after immutable publication. Both certificates, GitHub's digests, sizes and checksum file agreed. The merged commit, main and tag target agree. The merged feature branch was removed and the recovery checkout verified clean. All 23 attachments on the previous release remained available. No rollback was performed.

An independent read confirmed the expected ready response, live response, welcome and sign-in. Protected My DTOS and team inspection APIs returned 401. Eight served scripts, styles and font paths matched the merged tree byte for byte. Authenticated inline styles were covered in the application tests. The public probes cannot verify the signed-in page.

Render recorded the deployment from 23:10:11 UTC. Through 23:16:16 UTC the available log filters returned no server-error responses, application error or critical entries, or exception and traceback matches. Application log data was available. The request log filter also returned no readiness records, so request log completeness cannot be confirmed. Use the successful direct HTTP observations as independent evidence. The first recovery reader used the release-file media type on the Actions ZIP endpoint. GitHub rejected that download. The corrected reader uses the same two request types as the publisher and retains checksum verification. The first recovery container could not mount a temporary folder because its target directory was absent under the read-only checkout. Creating the empty mount point before launch retained read-only application files and all resource limits. The original local polling sequence was interrupted and is not presented as continuous uptime.

The [independent recovery job](https://github.com/Richarddavis47/dtos/actions/runs/52861027621) verifies and exports the record. The application and evidence branches are separate. The immutable release contains the larger validation archives. The screen archive includes 128 references and examples. Download the evidence archive for checksums, tests, scope tables, receipts and the offline consistency check.

No authorized signed-in production browser was available. Production review used public and protected boundary checks only. No production discovery, acknowledgements, rankings, settings, trades, lineup or external writes were requested. Responsive Chromium is distinct from physical iPhone Safari.

## Assessment by assignment section

1. Baseline and recovery passed with source-bound archives and references.
2. Structural redesign is demonstrated on authenticated routes. Customer preference requires independent review.
3. Shared UI helpers, identity, tokens, font license, compact rows, comparison board and meters are documented in CLUB_DESIGN.md.
4. Five destinations, league switching, account and contextual returns retain the existing routes.
5. Home retains priority, explicit tracking, history, stale writes and incomplete matchup handling.
6. My Team opens on players and retains depth, goals, outlook and navigation.
7. Portraits, fallbacks, statuses, supported zeroes and missing evidence remain distinct. Live media availability can vary.
8. Lineup retains submitted, suggested, linked, automatic, lock and conditional states. PPG is separate from PROJ.
9. Picks retain identity, ownership, years and timing. Personal prices remain in their existing scoped tools.
10. Planning and depth checks preserve capacity, future selections and hypothetical changes.
11. The full inventory is mapped. Individual variant verification is partial as quantified above.
12. Standing and responsive Chromium review was completed. Physical device review is pending.
13. Authenticated disposable journeys and adjacent Trade, My DTOS and editor protections passed representative checks.
14. The validation and kernel controls passed. First-load cost rose on the controlled sample.
15. The exact guarded release and production observations are recorded above.
16. No later content migration or new commercial functionality was included.
17. The gallery, reports, evidence ZIP, screen ZIP, checksums and separate Scout assignment accompany this release.

## Remaining roadmap

Phase 8D should carry the shared identity into side-by-side player comparison, scoring ranks and PPG, Market and automatic Custom saves. 8E should retain the green, blue and red gauge with labeled Even, positive +4/+8 guidance and explicit rejected, empty and incomplete states. 8F should address standings, positional matchup advantages and reports. 8G covers accounts, history, settings and remaining pages. 8H should reconcile open fields, accessibility and device checks. Future intelligence and commercial readiness require a separate decision.

Use the independent SCOUT_HANDOFF.md for the next review.
