# DTOS Phase 8D • Player experience

**Build 2369 · v1.22.154 · [Pull request 459](https://github.com/Richarddavis47/dtos/pull/459)**

**Decision — hold production on build 2368.** The candidate repairs a real cause of missing PPG and adds an interactive player comparison, a scoring log, dated price history and a faster way to make one ranking change. All 13 applicable GitHub checks passed. The required local validation container could not start. There is no 2369 release, production deployment or owner acceptance. See the validation appendix for the latest job outcomes and the exact recovery point.

Start with [the phone gallery](Owner-gallery.pdf) or [the scoring replay](coverage.csv). The images are actual application renders with disposable accounts. Prices, roster membership, ages, injuries, availability and projection examples in these fixtures are illustrative. The score audit separately uses recorded results. Do not interpret a fixture as a quote or a result on Richard’s account.

## Release boundary and prior evidence

| Record | Identifier |
|---|---|
| Released version | [v1.22.153](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.153) • 2368 • PR 458 |
| Production main | `9b552ef8969ab43379f795087f26ec1cafed8f1a` |
| Released tree | `dee529236d2f172389cd34f7353cfed3af0250db` |
| Candidate | [fff1623](https://github.com/Richarddavis47/dtos/commit/fff1623d450c7c820aff35d0010974e6cd7dbd48) · `fff1623d450c7c820aff35d0010974e6cd7dbd48` |
| Candidate tree | `b567566906e67b1ed0d0fa8b3119fc0843aeb414` |
| Work branch | `feat/v1.22.154-phase-8d` |
| Production Render deploy | `dep-dcqouks9v7es73e4dif0` |
| Previous immutable release | ID 504619801 · 23 attachments · retained rollback reference |

The source review used AGENTS.md, the customer presentation standard, the 8C Club system, and the published records below. The design comparison included visual inspection of the 13 original mockups, 8B player, history, Market and rankings references, the interactive implementation, 8C reports and scoped route records. The supplied owner message is the source of the live Scout findings. The recovered 8C handoff contains an assignment. No separate completed Scout report or event-time screenshot for the disputed Home state was available in those records.

- [8A and 8A.1](https://github.com/Richarddavis47/dtos/tree/aab061906cc2c05b064e667fc9eebacd63674eee) include the original design and comparison decision.
- [7G preservation](https://github.com/Richarddavis47/dtos/tree/5100159fe4273b8195bf0a9b822679c1eac243bc/.task-evidence/phase-7g-2367/production/final) keeps protection, eligibility, timing and uncertainty in scope.
- [8B owner preview](https://github.com/Richarddavis47/dtos/tree/37c51efbccd316b85e4dea399e283ea4c3fa65e4/.task-evidence/phase-8b/owner) defines visual direction. Its read-only sample cannot validate editing.
- [8C accepted implementation and report](https://github.com/Richarddavis47/dtos/tree/581533c8f1bb3149b05634bdfbfefb768c9a031a/.task-evidence/phase-8c-2368/production/final) supply the prior inventories, screenshots and controls. Recovered manifest checks are in history.json. No prior validation result is counted for this build.

# Why the PPG column went blank

The owner reported 31 dashes alongside 27 projections. Those two columns have different dependencies. A usable projection says nothing about a completed game. Replaying all four configurations reproduced **zero roster averages in 2368**. The failure occurred before template rendering.

1. Existing retained NFL weekly production records pass through identity reconciliation and the canonical player-production adapter. A prepared publication is scoped to season, selected league, player, scoring fingerprint, completed-week boundary and generation. The independent replay used the existing GSIS crosswalk resolver. An ambiguous or unresolved ID cannot acquire another player’s history.
2. The independent component scorer requires every active scoring term that could affect the total. A missing term remains unknown. The season window still identifies games, but its fully reconstructed average can be unavailable. The 2368 Club display required a completely scored window without missing terms.
3. In every configuration the special-teams fields st_ff and st_fum_rec were absent on the otherwise usable windows. Passing, receiving and rushing 40-yard TD terms also affected applicable rules. See missing-components.json for exact counts, including rarer defensive and position terms. A player may have several missing components. Summing that file would double count players.
4. The same application publication already carries Sleeper’s own completed, league-scored weekly player points. The display overlooked those scores. A direct roster or matchup lookup alone would incorrectly count unplayed roster weeks. The correction joins the two kinds of evidence.
5. The new services/player_statistics.py checks the publication’s league, season and scoring identity. It requires the retained actuals method, source, generation, scoring provenance and compatible season matchups. The current scored leg and completed production boundary limit eligible weeks. A valid season window must have unique, positive, in-range game weeks and a matching observation count.
6. Only completed numeric results on those weeks enter the numerator and denominator. Missing or conflicting observations cannot contribute. Literal zero and negative scores survive. Partial overlap carries a smaller sample. The compatibility path can still render a complete pre-native analysis average without inventing its individual rows. An incompatible native publication cannot silently fall back to that path.
7. The join happens on read. No second historical store, new collection, per-keypress provider traffic, cache migration or scoring-model change was introduced. Existing prepare_player_production and bind_retained_actuals supply the scoped publication. Restored data still has to pass the scope and generation checks. A new compatible generation supplies corrections. The code leaves the provider scores and original components intact.
8. The existing Club game_averages consumer and player_views read the same service. Server-rendered HTML carries the display values, sample and disclosures. The selected-week projection route remains distinct. No browser division by current week or synthetic score fills a dash. A generation mismatch after restore can still leave the field empty until compatible data is prepared. This is a limitation of the available evidence.

This identifies a reproducible application defect. It cannot prove the exact reason for each of the owner’s 31 observations without a signed-in view and the corresponding publication.

## Four-format replay

2026 Weeks 1–16, using the union of the non-placeholder player IDs in each league’s Week 16 rosters. The denominator is unique **within a league**. Rows across leagues share real football events. These are neither individual account counts nor independent forecast outcomes.

| League | 2368 | 2369 | Unresolved identity | No verified game | Partial within supported | Scored rows |
|---|---:|---:|---:|---:|---:|---:|
| Day Traders | 0/303 | 289/303 | 2 | 12 | 46 | 3,044 |
| Granite Gridiron | 0/327 | 294/327 | 22 | 11 | 52 | 3,206 |
| Arkham Asylum | 0/274 | 264/274 | 0 | 10 | 37 | 2,894 |
| Dynasty Best Ball | 0/299 | 289/299 | 0 | 10 | 41 | 3,105 |
| Total | 0/1,203 | 1,136/1,203 | 24 | 43 | 176 | 12,249 |

There were no additional no-overlap cases among verified windows. Of the scored rows, 593 were zero and 79 were negative. The other 67 roster entries lacked a resolved identity or any matching game sample. The residual categories are evidence limits. They do not establish that a player was inactive. A partial observation set does not establish a season total.

**Independent check.** The replay retained the original league scoring settings and weekly players_points, built the normal production context against a controlled retained-store adapter, then ran the old and new Club readers. A second computation used decimal arithmetic directly on unambiguous raw matchup points for historical player weeks with a matching NFL row and weekly gp equal to 1. All 12,249 matched observations had that corroboration. All 1,136 supported means agreed within 0.00000001. This checks selection and arithmetic. It does not independently certify every underlying league stat category, the completeness of a live cache, or a forecast. The 176 partial samples can be affected by roster changes and missing observations. The evidence cannot identify all such causes.

[Arithmetic examples](arithmetic.csv) include 28 player-league cases. In the Day Traders sample, London’s 204.70 points across 14 matched weeks yield 14.62 PPG and include a supported zero in Week 15. McMillan’s 262.10 across 15 yield 17.47. The samples differ. A direct matched scoring advantage is withheld. Goff’s 266.70 across 15 yield 17.78 in Day Traders, versus 17.05 in Granite under different rules. The paired browser check used five selected players in each disposable league membership, a comparison and a return to the original context. An old comparison bound to a different league returned HTTP 409. See four.json.

The matchups, league rules and weekly participation records were previously authorized historical inputs. Raw team and account records are excluded. The [nflverse weekly player file](https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_2026.csv), [player ID crosswalk](https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv) and [Sleeper catalog](https://api.sleeper.app/v1/players/nfl) were used for the reconstruction. The replay used a controlled December 30 cut at 23:00 UTC. Retained-store timestamps and generation labels in that adapter simulate a compatible publication. The capture is retrospective. inputs.json contains file hashes, with private inputs referenced only by ordinal. The production correction reads prepared app evidence and adds no external provider.

# How to use the new player views

**Profile.** Open a player from the roster or a Market result. The Club header, portrait or silhouette, status, owner context, four metrics, PPG rank/sample, action and material uncertainty precede the compact charts. The earlier 8D pass moved an existing decision too far down. The final profile keeps the qualified takeaway in the first panel. The Game log, Value and Compare controls lead to the actual scores, dated prices and the second-player selector. Actions and detailed outlook, fit, transactions, coverage and projection evidence remain available below. On the shortest viewport the action requires scrolling.

**Scoring.** The chart labels the last four matched games with signed values. Bars use magnitude. The adjacent list gives exact weekly points, corrections where known and sample total. A change compares the most recent four matched scores against the preceding four only when eight exist. It does not infer a sustained trend from endpoints. Unobserved weeks cannot, by themselves, distinguish a bye from inactivity. The older result history is still the place to inspect other observations.

**Definitions.** Season points require a supported season scope. The new sample total covers exactly the scored rows shown. Games in this view mean matched appearances. PPG is their unrounded sum divided by count, rounded for display. PROJ uses the selected week and current league projections with existing evidence limits. Scoring ranks count players with strictly higher displayed PPG, plus one. Covered prepared players with catalog identities and a matched score qualify. Position rank uses primary listed position. Overall covers that population across positions. Equal values share a rank. A sole eligible player receives no competitive rank. An injured player can have a valid prior sample. Low sample sizes are shown and carry no inferred reliability.

**Comparison.** Choose a second player by normalized partial name. The selector bounds the result list to 16, distinguishes position, club and IDs, and excludes the starting identity. The URL carries the comparison context. Replace either member, remove the comparison, or open a profile. The decision uses values on both sides and an absolute gap where appropriate. A cross-position pair identifies unequal eligibility. Unequal game weeks suppress scoring gaps. Unknowns stay empty. The same league-specific scoring, selected projection week, available personal pricing and dated movement feed profile and comparison. There is no winner score or speculative peer distribution. See PLAYER_STATISTICS.md for the shared contract.

**Prices.** Neutral is the existing report’s Market score. Market rank is the price ordering for the labeled population. Neither is a scoring rank. Custom requires a matching signed-in account, membership, roster, saved order and compatible prepared evidence using the selected personal method. A missing price stays absent. The chart uses comparable dated observations only and spaces points by observation. Actual dates, endpoints and numerical change stay accessible. A historical-only change is labeled separately. The controlled chart checks 294 to 292, with an intervening 298 and both EST and EDT. That is illustrative. The separate historical Allen controls are 942 to 858 = −84 and 941 to 858 = −83. Weekly adds and drops remain a different source from completed trades, including the Bo Nix control. Confidence conveys evidence quality, never a likelihood of acceptance.

**Market.** Search and position shortcuts now lead into compact player or asset rows. Ownership filters, sorting, the table, pick identity, detailed evidence and available actions remain on their existing routes. Punctuation and suffix normalization improve name lookup. Selecting a row opens its detail. The player route and contextual return retain the search. The visual fixture uses a small prepared catalog. Production SQL matching is tested separately. Search does not refresh providers per character. Market Opportunities keeps classification, reason, limitations, watch and filters. Calibration separates source coverage, evidence age, agreement, history and exports. A price observation alone does not qualify a trade.

**My DTOS.** The active mode, coverage and personal method stay visible. Filter to one player, open Edit, enter an overall rank, check the destination hint and press Enter or Move. The existing single revision-checked command performs the save. Absolute slots can change prices for players passed by a move. Rankings, pricing method, flags and protected assets still belong to the scoped account. Market reconciliation, reset confirmation, missing-price explanations, drag and keyboard editing remain separate. No Undo, passive initialization or automatic Market update was added.

Two disposable sessions began on revision 1. A single filtered move to position 1 saved revision 2 and preserved all five prices. London’s fixture price remained 292 Market and became 728 Custom. A stale second session received 409. A forced 503 on a later save preserved revision 2. Reload recovered the saved order. Reading profiles, replacing and removing a comparison caused no additional writes. The exact-pick tests keep two firsts distinct and preserve the intended protection. The historical 694, 38/38 and 32 counts were never used as thresholds. See ranking-recovery.json, check-inventory.csv and the gallery.

# Integration with Home, Lineup and Picks

A recent lineup calculation alone is insufficient to create an urgent Home action. The existing rule requires a current actionable managed decision with a valid future lock within the supported 48-hour window. An expired comparison, an early comparison or an automatic lineup can coexist with a quiet Home. The original account’s timing could not be reconstructed. The new wording explains this distinction. No stale advice is promoted.

Long slot chains now lead with personnel and keep all linked assignments accessible. The optimizer still supplies the total improvement, conditions and earliest affected kickoff. No individual gain is inferred for a linked move. Submitted and recommended teams remain separate. Pick cards share repeated explanatory context while retaining year, round, origin, ownership and supported selection detail. Time formatting still uses America/New_York with EST and EDT. Dates and underlying UTC instants remain unchanged.

The frozen Goff for Jones and exact 2027 third replay matched the 2368 record in both McCarthy states. Each returned HOLD YOUR QB and ineligible. Sent 508, received 497, immediate −18.9514, weekly −10.0713, playoffs −22.1718. The historical fixture is not a new forecast. No pricing, package, eligibility, discovery budget, qualifier, optimizer, protection or strategic model changes are part of the patch.

## What the images and timings establish

The [owner gallery](Owner-gallery.pdf) pairs candidate captures with the previous entry screen and the closest approved reference. A new comparison has no previous pair view. Its source is the 8A comparison concept. Opportunity and calibration use a related 8B Market reference. The phone review distinguishes the baseline application, design fixtures and working application fixtures. It includes stale revisions, failed saves, the ghost portrait, a missing projection, inconsistent sample periods, and the chart with numerical history. See visual-review.csv and both full-resolution screen archives.

The local review used Chromium on prepared disposable application routes at 320 × 432, 375 × 812, 390 × 844, 430 × 932, 768 × 1024, 1280 × 900 and 844 × 390. It included keyboard disclosure, tap, reduced motion, 125% root text and a shortened 320 × 294 editor viewport. The width audit recorded no horizontal document overflow across 188 observations. These are repeated states. The current gallery and timings use the final application revision. On the 390px fixture the summary panel starts at 111px, the takeaway near 294px and the risk near 338px. The earlier hosted failure measured the panel itself at 696px in its phone fixture. Layouts and timing of these two fixtures differ. See positions.json.

The portrait grid, numerical alignment and shorter summaries suit the 8B direction. The retained risk, failed-sync notice and recovery controls intentionally take more space than a clean mockup. Desktop uses the wider arrangement for scoring and value panels. At the smallest height, scroll to reach the end of the warning and comparison actions. The isolated 42-asset editor test now fits the first title. In the complete shell with navigation and recovery messages, the shortest viewport still needs a scroll to see the first player. The physical iOS keyboard, Safari, VoiceOver and human comprehension remain unverified. Browser overlap checks alone cannot prove usability.

| Page | First 2368 → 2369 ms | Repeat median ms | Requests | Median document nodes |
|---|---:|---:|---:|---:|
| Home | 1,176 → 1,007 | 394 → 412 | 10 → 10 | 327 → 327 |
| Roster | 713 → 663 | 430 → 428 | 14 → 14 | 904 → 911 |
| Player | 461 → 628 | 270 → 287 | 8 → 8 | 731 → 807 |
| Market | 244 → 320 | 228 → 258 | 5 → 10 | 383 → 409 |
| Comparison | new · 225 | 228 | 6 | 265 |

Timing used one first visit and five repeats per page in a 390px Chromium fixture. The first visit shares a browser process with other pages. The measurement includes navigation and browser settlement, with local portrait responses. To reduce the time gap between runs, the final measurement paired the candidate immediately with the original main checkout. Earlier baselines and candidate timings are preserved separately in development-timing.csv. No previous sample certifies a later revision.

Home was about 169 ms faster on first visit and 17 ms slower on the repeat median. Roster was about 51 ms faster on first visit and 2 ms faster on repeats. Both retained their request counts and mostly the same markup. Player and Market repeat medians rose by about 18 and 30 ms. The profile includes an additional 76 document nodes for evidence, comparison and log panels. Market added five lazy portrait requests in the five-player example. Roster layout shift around 0.24 remains worth device investigation on both revisions. The candidate comparison measured about 0.119. The small number of sequential observations, variable system load and local responses prevent a reliable speedup claim or attribution of the earlier 8C slowdown. No changes to loading order or caching were justified from those figures alone.

The measured requests show no repeated same-URL call within a navigation or automatic Trade evaluation or discovery in the timing run. The player and comparison paths read prepared evidence. These browser counts cannot establish external service traffic by themselves. The harness high-water resident reading was 139,804 versus 139,328 KiB. The candidate’s per-page repeat median browser heap ranged from about 10.9 to 12.8 MB. These cumulative measurements describe the small fixture and are separate from release containment. CPU, sizes, DOM, requests and layout shifts are in latency.csv and latency-summary.csv.

# Preservation and acceptance ledger

preservation.csv keeps all 936 source rows including 170 assigned to 8D. interactions.csv keeps 1,052 states and transitions including 163 assigned to 8D. They retain original IDs, previous destination, source or producer key, original interaction, applicable state, new location, path, test reference and review status. post-2360.csv is inherited context. new-states.csv separately records the new work. The 170 fields include 69 screen examples and 80 further fields linked to specific passing assertions on the final application source. The remaining 21 have neither. The 84 inherited unconfirmed 8C rows include 10 screen examples, 29 separate assertion examples and 45 with neither. No historical sign-off was overwritten.

[Review queue](review-queue.csv) prioritizes the gaps for both phases. [Field assertions](field-assertions.csv) gives the exact test, immutable source line link, suite and narrow result. A service test can establish a calculation without showing where it appears on a phone. A component test or screenshot can establish the wording of one state without confirming its lifecycle. Repeated test modules alone do not count as examples. No route-level check closes every field, state or prior obligation.

For individual attestation, prioritize populated price histories across corrections, historical dossier details and exclusions, calibration exports, suspended or stale personal methods, exact pick permutations, ownership filters, pending preparation, bye recommendations and watch controls. Missing provider evidence, a suppressed rank, an incomparable period or unavailable ownership information can be correct. Record the reason before classifying any dash as a regression. Account-specific coverage, physical mobile behavior and final release gates are open.

## Assignment assessment

| § | Disposition | Evidence and boundary |
|---|---|---|
| 1 | Substantial | Baseline, instructions, prior archives, fixtures and design recovered. No separate completed Scout document found. |
| 2 | Implemented | Connected profile, comparison, Market, opportunity, calibration and editor routes in the existing application. |
| 3 | Verified in replay | Four-format league sample and arithmetic. Live Day Traders roster inspection pending. |
| 4 | Implemented | PLAYER_STATISTICS.md records sample, population, ties, missing values, movement and price boundaries. |
| 5 | Implemented | Compact identity, risk, summary and deep evidence. See opening-panel measurements and screenshots. |
| 6 | Implemented | Exact game log, signed labels, recent windows, selective missing data. No unverified absence attribution. |
| 7 | Partial verification | Controlled dated history, existing historical price controls. Account-specific and complete trade feed comparison still needs signed-in confirmation. |
| 8 | Implemented | Select, replace, remove, reopen and compare. Cross-position, unequal periods and stale league checks. |
| 9 | Implemented, partial state coverage | Search, shortcuts and expanded assets, filters, back and row controls. All historical filter combinations have not been individually exercised. |
| 10 | Implemented | Opportunity context, caution and calibration coverage. Full watch and export permutations remain open. |
| 11 | Verified on disposable accounts | Automatic move, reload, keyboard, drag, revision conflict and rejected write. |
| 12 | Partial verification | Preserved five of five on the browser fixture. Production count and actual owner preferences unverified. |
| 13 | Addressed | Expiry, linked slots, picks, performance and inherited gaps. The original Home event cannot be diagnosed retrospectively. |
| 14 | Responsive evidence | 390px reference and six additional dimensions. Physical Safari and keyboard still open. |
| 15 | Mapped | Full inventories, scoped examples, open per-state verification. This is not a sitewide parity certificate. |
| 16 | Partial | All hosted checks passed. See focused, Goff and standing browser evidence. Local canonical and supplemental receipts remain required. |
| 17 | Blocked locally | Hosted evidence is independent. No local kernel-enforced pass. |
| 18 | Held | No preparation, release attachment readback, merge, publication or deployment. Production remains on 2368. |
| 19 | Preserved | No full Trade, League, account or billing redesign. |
| 20 | Candidate handoff | PDF, portable reports, evidence, screenshots, checksums, acceptance and recovery instructions. Release-specific records remain absent. |

## Failed attempts and recovery

The initial legacy compatibility test found an extra label on the complete historical average. The candidate restores the original text. A new fixture initially omitted its settings mapping and was repaired. Other isolated runs could not set up a trade evaluation or prepare a Market because the shared workspace was already above the memory admission budget. Those runs remain failures. Later narrower successes do not replace them. The publisher-stage diagnostic included 18 failures due to the missing final 2369 release plan. That plan depends on actual validation and supplemental evidence. No dummy plan was created. See check-inventory.csv for named tests and original log digests.

Early screenshot harness runs used a working directory without static assets or an incomplete player catalog. The fixed harness mounted the application assets and supplied all five players. The first two PR heads put the summary under scoring charts. Their My Team browser jobs found a 696.17px offset against a strict 300px limit. The corrected structure places the active context before charts and retains the test. Product Browser then identified two additional issues. At 320 × 432 the first title ended at 487.125px. Market and player styles also overrode the shared document background in 32 signed route combinations. The coverage notice now shares the pricing disclosure, and black surfaces apply to the content area. The two original failing browser tests passed locally in 285.356 seconds without changing any tests. Canonical runs superseded during execution were canceled. A subsequent hosted canonical on 2f78336 completed the 5,189-test regression step with three errors. The new portrait and the Market evidence expander were both direct row links, making the keyboard target ambiguous at all three tested widths. The separate portrait link now sits in its own image cell. The primary link alone toggles evidence. The local indexed fixture could not start due to the memory guard. The source-pinned 2 GiB directory job 163729106251 passed both real tests, including the keyboard and Trade return checks at 320, 390 and 1280 pixels. The portrait link and primary action also passed separate focus, touch and return checks in the local disposable fixture. See prior-canonical-failure.json and previous-product-failures.json. Older successes do not certify the final candidate.

The local launcher verified the candidate, tree and workflow bootstrap and stopped at docker ps before it could start the standard container. The managed Docker endpoint was unreachable. The 32 GiB system volume had no available space and the session had no administrator access. The parent 16 GiB cgroup includes historical in-memory files. Its earlier OOM events cannot serve as a clean run’s resource receipt. A process limit, unsandboxed test, another hosted job or the old build’s pass would not meet the established local requirement.

**Recovery.** Restore the managed Docker service and working storage in place while preserving historical files, or provide a healthy equivalent authorized local Cloud runtime. Verify parent memory and temporary disk headroom, pinned dependencies and the clean PR head. If main or source moved, reconcile before relying on any exact-source evidence. Run the complete local canonical harness under actual kernel limits of 2 GiB, no swap and two CPUs for the whole process tree. Require ten gates, clean event counters, original console, manifest, cleanup and resource verification. Complete both supplemental modes, fixture isolation, harness integrity, source preservation, standing review and the guarded publisher controls. Resolve any failed suite in full. Confirm current hosted evidence and artifact digests. Only after exact preparation, certificate validation and remote draft attachment readback may the validated application be merged. Then verify immutable publication, Render deployment, assets, health, access boundaries, recovery logs and all release checksums, and perform authorized read-only production acceptance. Use 2368 as rollback reference.

## Remaining roadmap

8E owns Trade Center, calculator, discovery, saved offers, Compare and alternatives. Preserve the red, blue and green raw Market bar with its centered Even zone, package evidence, neutral versus strategic meaning, exact picks, separate partner harm, overpayment safeguards and the bilateral 400/400 example with +4/+8. Keep cheaper and structurally different alternatives, negotiation-only, rejection, empty and insufficient evidence states. Restore the five historical Burrow prices and both reported effects without a new evaluation. Follow with 8F League, matchups, reports and grades, 8G remaining customer pages, then 8H sitewide accessibility, intelligence and device acceptance. Keep later intelligence and commercial work separate.

# Validation and production readback

This evidence snapshot was assembled with production checked at 2026-12-31 03:45:43 UTC. The linked PR is the authority for later job transitions. The candidate is a draft pending mandatory release evidence. No production discovery, customer change or operator bypass was used.

| Candidate check | Outcome | Job |
|---|---|---|
| beginner-navigation | success | [163729123320](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729123320) |
| canonical-release | success | [163729123308](https://github.com/Richarddavis47/dtos/actions/runs/52886878942/job/163729123308) |
| cgroup-lifecycle (archive-warmed) | success | [163729123516](https://github.com/Richarddavis47/dtos/actions/runs/52886878921/job/163729123516) |
| cgroup-lifecycle (combined-read) | success | [163729123348](https://github.com/Richarddavis47/dtos/actions/runs/52886878921/job/163729123348) |
| cgroup-lifecycle (ordinary) | success | [163729123044](https://github.com/Richarddavis47/dtos/actions/runs/52886878921/job/163729123044) |
| historical-trade-timeline | success | [163729123163](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729123163) |
| my-team-browser | success | [163729123214](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729123214) |
| product-browser | success | [163729122876](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729122876) |
| projection-display-cross-version | success | [163729123228](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729123228) |
| public-welcome-browser | success | [163729123083](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729123083) |
| publish-2191 | skipped | [163729125221](https://github.com/Richarddavis47/dtos/actions/runs/52886878942/job/163729125221) |
| resident-refresh-memory | success | [163729123229](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729123229) |
| tooling (ubuntu-24.04) | success | [163729122649](https://github.com/Richarddavis47/dtos/actions/runs/52886878894/job/163729122649) |
| tooling (windows-latest) | success | [163729123019](https://github.com/Richarddavis47/dtos/actions/runs/52886878894/job/163729123019) |

The legacy publish-2191 job is disabled for this PR. It is excluded from the 13 checks. The independent visual runners checked out the candidate commit, asserted its application tree and used a 2 GiB network-isolated container, zero additional swap and a two-CPU limit. Both completed. The artifact hashes are in visual-receipts.json. The standing review includes the account, ranking recovery, history, weekly report, public welcome and Trade screens. The ranking fixture exercises recovery. The separate signed editor and two-session tests cover actual writes. The Burrow screen retains its separate partner loss and the reason to negotiate.

standing-visuals.csv contains 76 comparisons against the 2368 archive, including 17 images with pixel differences. 

All 76 reported no horizontal overflow. Inspection of the first-screen panels and direct comparison of full image sizes and pixels found 59 unchanged captures. The profile, Market and My DTOS surfaces account for 12 changed captures. Four Commissioner images changed only in the Eastern visit time. At 390px, the other difference was confined to a 51 × 14 pixel region in the My Team goal selector. Both crops read “No goal”. The default text and resource URL sets matched. Those five differences did not change a customer decision.

## Final hosted evidence

**All 13 applicable PR checks passed** on the candidate identified on page one. [Canonical job 163729123308](https://github.com/Richarddavis47/dtos/actions/runs/52886878942/job/163729123308) passed the ten gates in hosted-gates.csv, including 5,189 test executions. Python 3.14.3 ran for 3,851.13 seconds inside the two-CPU, 2 GiB, no-swap container with networking disabled. Kernel peak was 1,651,445,760 bytes (1.54 GiB) with zero OOM and zero kill events. This is the hosted validator interval. Queue and setup time are separate.

[Product Browser](https://github.com/Richarddavis47/dtos/actions/runs/52886878859/job/163729122876) reported 833, 38 and 239 successful executions in three batches. The 1,110 executions overlap canonical coverage. hosted-executions.csv records each identifier and its multiplicity. regression-index.csv groups related checks. Additional hosted jobs covered My Team, first use, public welcome, historical transactions, projection compatibility, resident memory, three Market lifecycle modes and Linux and Windows tooling. Two pinned supplemental investigation jobs separately checked the keyboard directory and four-format disposable journeys.

All 15 original hosted validation archives were downloaded and their byte counts, SHA-256 digests and applicable original-archive guards checked. The canonical manifest verified 957 entries. See hosted-artifacts-verified.json, host-canonical-verified.json, validation-runs.json and canonical-resources.json. The portable record retains checksums and results. Raw CI archives remain subject to GitHub retention and must be retained by the publisher for release. These are CI artifacts. Build 2369 has no verified draft release attachments, preparation certificate or publication certificate.

## Decision at handoff

The local launcher could not reach the managed Docker daemon and no local validation container ran. The system volume still had zero available bytes on recheck. The mandatory local canonical run, dependent supplemental validation and publisher workflow remain open. The repository remains on the previous immutable release. GitHub main, Render, readiness and liveness all agree on build 2368. The owner’s account was untouched. No authorized signed-in production session was available. Physical iPhone Safari testing remains outstanding.

A managed recovery of Docker and storage with the workspace preserved is the next dependency. Resume at the local launcher from the exact PR head after verifying available memory and storage. If evidence expires or the application changes, renew the affected checks under the standing rules. Do not release until the local, supplemental, review and preparation requirements above are satisfied. No action in this report authorizes bypassing them.


The compact ZIP contains text, inventories and receipts. The gallery, full report PDF and two full-resolution screenshot archives are individual downloads in the same directory. SHA256SUMS records the byte content of each deliverable relative to this evidence commit. No account data exports or private raw league snapshots are bundled.
