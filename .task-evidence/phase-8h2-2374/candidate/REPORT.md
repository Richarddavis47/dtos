# My Team and Home corrections

DTOS v1.22.159 · Build 2374 · Phase 8H.2

## Candidate decision

The candidate passed application validation. Guarded release, production identity and customer acceptance must be verified separately. Review the actual roster, substitutions, lineup, transactions and Home expiry side by side in Phone-gallery.pdf.

| Item | Identity |
|---|---|
| PR | [#464](https://github.com/Richarddavis47/dtos/pull/464) |
| Candidate | e9ac72eb0700836d53650e2bb38932779860e1ec |
| Application tree | 205f62e1dd1bdeeaeb6abb29bd7f8783ab97cf9f |
| Rollback | [v1.22.158](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.158) · 3c269a5cda98e80b80a847197f159cafbcb5794e |

## What changed

The roster still opens first. The crest comes from the selected franchise before a manager fallback. The header brings the manager, ownership, record and historical honors together. Missing imagery falls back to an identity mark or a player silhouette. The same availability fact no longer occupies three lines. An NFL injury and an assignment to a fantasy reserve slot remain separate. Active players without projections, conflicting information and risks in submitted slots retain an explanation.

A single outlook identifies the modeled optimum, points, slots, eligible comparison count and league size. A provisional comparison keeps that qualifier. Counts describe coverage. A position’s point total by itself cannot establish league-relative strength. The franchise summary leads into the roster, lineup, depth, capacity, draft rights and seasonal plans.

Absence rows show both players, conditions and the signed projected change. For each independently modeled absence the incoming identity comes from the difference between two legal optimal lineups. The entrant can occupy a different slot. Changed assignments remain available underneath. If an older observation lacks the stable IDs needed to explain the rearrangement, the interface qualifies it. Missing impact is unknown. Zero loss does not mean the absent player is expendable. Adding independent losses would count the same reserve more than once.

The lineup starts with submitted and suggested totals where supported, then who actually leaves and enters. Net changes exclude players moving between slots. The original combined gain stays attached to the complete change. Availability, first affected lock, reserves and exact assignments can be checked without guessing an individual contribution. Bye planning shows affected players. Picks retain year, round, origin, ownership, supported position, pricing basis and history. Report tiles lead to season and coaching evidence, strategy, offseason and draft planning, value, scenarios and roster tools.

Activity cards separate the franchise record from the manager’s verified tenure. Directional signs accompany completed movements only. In the large disposable history, the counts included 88 trades, 44 picks each way, 24 successful and 18 failed waiver claims and 210 additions and 210 drops. A missing historical period still limits the interpretation. Following a franchise without an archived season previously reached a 404. The scoped fallback now explains the absent history. Authorization still applies.

The source panel leads with coverage and freshness. Advanced evidence retains the first exact receipt and groups the other observations in sets of up to 12. Customers can inspect exact precision without reading a page of repeated timestamps. The underlying observation time, source order and calculations stay intact. Customer clocks remain Eastern with daylight saving, AM and PM.

## Which rank is shown

The badge answers how many season points a player scored against the measured group at the same primary position. It uses selected-league completed Sleeper results on independently observed NFL appearances. It begins with all available prepared player records, including players outside the selected franchise. It cannot establish a complete population of free agents or every NFL participant. A star and the period identify this limitation. About PPG and PROJ lists exact points and comparison size.

The reader checks league ID, season, scoring fingerprint, source generation and completed-week boundary. Games after the boundary, byes and unplayed weeks cannot supply extra points. Conflicting, duplicated or missing scores cannot silently become zero. PPG can use a partial matched sample with an explanation. The season badge requires a score for every recorded appearance and at least one completed game. A prior aggregate without native game rows cannot establish the rank.

The primary position is one of QB, RB, WR, TE, K or DEF. Flex eligibility does not give a player two ranks. Each position and season window needs at least two eligible players. Compare the summed totals at two displayed decimals. Equal totals share a place, so 1, 2, 2, 4 is valid. Negatives and verified zeros count. Weekly projections, points per game, value, personal order and the existing other rank definitions retain their meanings.

### Independent arithmetic

arithmetic.csv uses the earlier 8D frozen scoring records. The 28 totals and ranks cover seven players in each of four contexts through Week 16. The small QB, RB and WR cohorts only check arithmetic. score-reconciliation.csv adds 64 controlled QB, RB, WR and TE comparisons across four configurations, using independently calculated event points, negative results, ties, missing appearances and a bye. Three use recorded scoring settings. The separate Best Ball exercise uses controlled weights because the original private historical settings were unavailable.

| Evidence | Arithmetic | Interpretation |
|---|---|---|
| Granite QB | 8.00 − 0.30 = 7.70 | 3.85 PPG in two appearances. Tied second of four. |
| TE-1 | 6.90 / 9.90 / 8.40 / 5.40 | Granite, Arkham, Day Traders and controlled Best Ball respectively. Same event pattern with different scoring. |
| Browser RB pair | 49.70 / 7 = 7.10 and 58.10 / 7 = 8.30 | Third and second among eight measured RBs. Profile and Compare agree. |

The comparison fixture exposed ten roster ranks. The pool included six QBs, eight RBs, five WRs and two TEs across teams. comparison-proof.json records the titles, return and Shop filter. It is a controlled example. Production coverage is a separate measurement.

## Why a lineup warning disappeared

On 2373 the expiring recommendation and the underlying submitted-starter risk shared their lifetime. A timer replaced the recommendation in the page. The later brief could then see no active recommendation to protect and install a routine recommendation or a generic empty state. A fresh page built from expired lineup evidence could reach the same outcome. Returning through history made response timing visible to the user.

The server now tracks a submitted managed-lineup concern independently of advice freshness. Current league state, week, completion, participation, availability and known game locks determine whether a recheck remains relevant. A verifiable current decision can lead. Expired evidence loses its substitution. An unresolved open concern retains the recheck ahead of a routine brief. Without a reliable kickoff the notice can request verification but cannot authorize a move. A verified healthy submission, a finished period or a known lock can retire the concern.

Home keeps this state across delayed updates and a browser return even after the original element is replaced. Requests are scoped to the current league and franchise. My Team and playoff readiness can show the reason. An incomplete submitted lineup, a gap in projection coverage and uncertain eligibility are different from a verified absence of cover. The controlled browser checks used delayed or reversed responses, a 16-minute age, refresh, both Back paths, resolution and lock cases. The test inventory also covers period and deadline conditions. This does not establish the exact sequence of events in a private production session.

## Navigation and copy corrections

History restores the franchise selector, relevant open sections, roster filter and relative scroll for the same context. In the matched selector exercise the previous page returned to option 1. The new page retained option 2 and the same 405.34 px anchor. A roster query that cleared on return now survives at all five widths. Concatenating a WR position and BUF team abbreviation had also produced a false RB match. The final deep roster returns seven actual running backs, down from eight matches. The permanent browser regression checks the position set and Clear.

Home uses available names for pick rights, corrects singular pick counts, separates value labels, reduces repeated comparison and activity language and spaces tool links. Closed deadlines retain access to analysis without promising immediate discovery. No trade search was run in production.

## Why some assessments stay blank

Weekly comparisons measure an eligible set of optimized lineups. The separate overall grading logic in src/core/intelligence/roster_grading.py explicitly withholds the overall assessment when its evidence contract is unmet. Replacing that column with a weekly rank would change its meaning. A future overall grade needs its own supported inputs and comparable model.

Current manager results need a compatible generation. A retained grade keeps its original calculation date and cannot qualify for the current peer table. Background preparation checks memory before admitting work. Reserving 512 MiB with a 256 MiB safety margin leaves a 1,342,177,280-byte usage ceiling on a 2 GiB service. Existing maintenance permits a bounded retry after 60 seconds on the same warm revision. A saved result cannot be relabeled fresh on retrieval.

grade.json records one completed preparation and five very short failed preparations in the baseline service. Adjacent memory observations 26–131 ms after those five failures exceeded the admission ceiling. No OOM was recorded there. This is consistent with resource deferral. The observations do not identify the private league or prove the precise admission instant. Confirming starvation would require a matching revision, admission reason and retry record for that league. No grading formula, safety reserve, force refresh or new model is part of this update.

## Visual checks and preservation

The baseline was inspected in authenticated disposable journeys before editing. The reference material included the Phase 8A archive and 8A.1 ledgers at aab06190, approved interactive reference 37c51efb, 8C 581533c8, 8D 1223ea10, 8G a0a241c2 and 8H.1 c0aac443. The phone gallery compares the real templates at two source identities. Its scenarios use prepared examples and show missing images where applicable. The two image archives contain 112 earlier and 120 candidate frames. Of these, 230 include recorded width checks with no horizontal excess. Two are image evidence only.

The widths were 320 × 432, 375 × 760, 390 × 844, 430 × 932 and 1366 × 940. The roster and activity sections now let the eye follow a position, a player or a number. The two portraits make replacement direction visible even where a long name wraps. Additional rows increase the initial scroll length. Expanded receipts can be read in groups. The lower tools do not depend on a horizontal strip. Responsive Chromium cannot prove iPhone Safari safe areas, keyboard positioning or physical touch comfort.

destinations.csv records 45 actual authenticated taps with destination inspection and visible returns. Each recorded relative offset was zero. disclosures.csv lists 35 exercised toggles including nested evidence. navigation-evidence.json includes filter, selector, account type and route scope. These are the paths reached in the controlled examples. Role-only, network-error, historical and data-dependent alternatives still need separate observations where absent.

preservation.csv retains 936 fields. interactions.csv retains 1,052 interaction records. new-contracts.csv adds six contracts for this change. Of 56 inherited individual obligations, 15 concern My Team and 14 concern Home. Fourteen entries gained a scoped demonstration. None has been closed across all conditions. inherited-queue.csv keeps all 56 outstanding with the original limits. No route response or test count is treated as proof of complete field parity.

## Matched performance

| Measure | Build 2373 | Build 2374 |
|---|---|---|
| 11 players, cold usable / load | 898 / 899 ms | 879 / 880 ms |
| Warm usable / load, median of three | 304 / 305 ms | 285 / 286 ms |
| HTML and requests | 163,565 bytes, 20 | 188,283 bytes, 20 |
| Server process high water | 143,100 KiB | 143,080 KiB |
| Initial / expanded height | 5,253 / 23,942 px | 6,444 / 23,862 px |
| 31 players, cold usable / load | 976 / 977 ms | 744 / 744 ms |
| Warm usable, median of eight | 388.5 ms | 373.5 ms |
| HTML and first requests | 200,409 bytes, 28 | 232,817 bytes, 27 |
| Server process high water | 186,132 KiB | 187,844 KiB |
| Initial / expanded height | 6,718 / 29,828 px | 8,392 / 29,292 px |
| Warm median filter / expand | 0.30 / 26.25 ms | 0.20 / 33.20 ms |

Each comparison used a 390 px viewport and identical controlled inputs. The small fixture was 19 ms faster on the measured warm median. The deeper one was 15 ms faster warm. Expanding its details took about 7 ms more. One earlier capture of the superseded revision was slower warm, so the spread matters. The initial roster grew taller with replacement rows, activity and planning links. Fully opening the deep roster used 536 fewer pixels. Subsequent height samples may include restored disclosures. HTML grew by 32,408 bytes on the larger fixture. The small fixture attempted eleven images each. Warm deep-roster requests ranged from 27 to 28 before and stayed at 27 after. No live Sleeper data request supplied the test. The sample cannot establish production latency.

The bounded calculation reads existing evidence. At 1,200 players over 16 weeks, the median of 20 runs was 20.14 ms for extracting samples and 6.51 ms for ranking. At 320 players, the equivalent costs were 5.36 and 1.60 ms. See rank-cost.csv, deep-roster.csv and performance.csv for CPU, requests, image and size details. No permanent data copy or background refresh was added.

## Corrections during validation

The initial checkout lacked room for the managed image. The new release uses independent hosted runs under the standing policy. Infrastructure eligibility was measured before application work. An application assertion never authorized a fallback.

Earlier focused attempts exposed fixture adapters, test clock and presentation problems. A previous revision also hid the first exact source receipt and parts of the transaction qualification. Restoring the visible details made the unchanged browser checks pass. The large-roster position search then required a separate source correction. All superseded application revisions were excluded from release evidence. The next run at 573d4d84 then exposed a decorative text arrow in the accessible names of Season Performance and Franchise Value. A border now draws the arrow without changing either accessible name. The original tests failed before that change and passed afterwards. See prior/README.md and prior/earlier-canonicals.json for both complete superseded archives, their SHA-256 manifests and remote verification.

The superseded primary had one further 15-second wait timeout at the 1280 px saved-offer context after reload. Its independent peer completed that test. A local diagnostic reached a different failure before the initial verdict. All eight variants were refused on capacity because the shared host exceeded the 2 GiB admission threshold. The original wait, resource limit and test stayed unchanged. On the corrected source both canonical executions and the 429-test public browser job passed the test. The wait is tracked separately below. See prior/trade-reload.json and the two original [failed archives](https://github.com/Richarddavis47/dtos/tree/4969f69cedf8140793e0f65fa94a9a11a4b3a81c/.task-evidence/phase-8h2-2374/attempts/573d4d84).

The elapsed scoring microbenchmark and independent arithmetic tables are reused for the identical calculation code. Complete application acceptance and performance captures use the corrected stylesheet. No entitlement from an earlier build or test outcome was carried over to admit a different tree.

On the final source the first independent attempt also timed out waiting for the saved-offer context, this time at 375 px. The canonical PR run and the 429-test browser job passed. Both runners logged 24 workspace reads and eight evaluations for this test. The server returned the workspace successfully before the wait expired. The original logs establish neither a failed save nor the precise browser cause. This intermittent wait remains a finding for Scout to check independently in a disposable environment.

The repository permits a complete retry of the failed stage on unchanged inputs after investigation. The [first attempt](https://github.com/Richarddavis47/dtos/tree/7f1890869ca6dbc830f8a27b2fbf73dd3ef9dba1/.task-evidence/phase-8h2-2374/attempts/e9ac72eb/1) was read back in full before reusing the original independent run ID. No successful stage was replaced to obtain a pass. The successful second attempt is the only independent execution admitted beside the original primary.

## Independent validation

| Measure | Hosted PR | Independent fallback |
|---|---|---|
| Workflow | [Run 53227704590](https://github.com/Richarddavis47/dtos/actions/runs/53227704590) | [Run 53227723377](https://github.com/Richarddavis47/dtos/actions/runs/53227723377) |
| Original artifact | 18441431588 | 18446100499 |
| Executions | 5,221 | 5,221 |
| Unique IDs | 5,200 | 5,200 |
| Successful gates | 10 of 10 | 10 of 10 |
| Elapsed validation | 99.09 minutes | 82.56 minutes |
| Peak bytes | 1,686,577,152 | 1,773,498,368 |
| Manifest entries | 962 | 962 |
| Runner | GitHub Actions 1000012402 | GitHub Actions 1000012410 |

Both runs matched the expected 5,215 baseline executions plus six new ones. Starts, stops and multiplicities agree. The inputs and resolved dependencies match. Runner and boot IDs differ. Kernel records show 2,147,483,648 bytes, no swap, two CPUs, zero OOM events and completed cleanup. controls/ holds the source binding, inventory, gate names, digests, runtime, resource samples, check IDs and original archive identities. The immutable release is the long-term location for original run archives after Actions retention ends.

The four PR workflows include [Run 53227704615](https://github.com/Richarddavis47/dtos/actions/runs/53227704615) for product and browser journeys, [Run 53227704578](https://github.com/Richarddavis47/dtos/actions/runs/53227704578) for the Linux Market lifecycle, [Run 53227704591](https://github.com/Richarddavis47/dtos/actions/runs/53227704591) for validation tooling and the original canonical run. The product-browser job logged 1,112 tests. All 13 applicable checks and 15 original artifacts were reconciled. These counts overlap the canonical population and are not a unique test total.

### Additional gates

The standing visual run was [Run 53227711994](https://github.com/Richarddavis47/dtos/actions/runs/53227711994). Its 28 captures join 48 canonical captures in a separate 76-image comparison with build 2373. See standing-visuals.csv and standing-review.json.

Fourteen isolated procedures included 232 focused and source tests plus the runtime procedures. Maximum peak was 1,831,698,432 bytes. See controls/supplemental.json for original IDs, hashes, source, limits and membership cleanup. Runtime procedures do not add a unit-test count.

| Procedure | Workflow | Time and scope |
|---|---|---|
| preflight | [Run 53227723358](https://github.com/Richarddavis47/dtos/actions/runs/53227723358) | 5.0 s · runtime |
| restoration-unused | [Run 53227723358](https://github.com/Richarddavis47/dtos/actions/runs/53227723358) | 12.2 s · runtime |
| actuals-restoration | [Run 53227723358](https://github.com/Richarddavis47/dtos/actions/runs/53227723358) | 13.3 s · runtime |
| resident-refresh | [Run 53227723358](https://github.com/Richarddavis47/dtos/actions/runs/53227723358) | 51.4 s · runtime |
| focused-exact | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 113.5 s · 126 tests |
| capital | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 23.2 s · 2 tests |
| feature | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 50.8 s · 34 tests |
| partner-history | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 44.7 s · 9 tests |
| team-need | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 49.2 s · 10 tests |
| protections | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 25.9 s · 4 tests |
| fixture-isolation | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 141.5 s · 10 tests |
| harness-contract-exact | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 2.8 s · 4 tests |
| data-focus-exact | [Run 53227723387](https://github.com/Richarddavis47/dtos/actions/runs/53227723387) | 38.6 s · 12 tests |
| source-preservation | [Run 53227723389](https://github.com/Richarddavis47/dtos/actions/runs/53227723389) | 3.5 s · 21 tests |

## Requirement assessment

| # | Topic | Result | Scope |
|---|---|---|---|
| 1 | Baseline | Verified | Verified main, build 2373, 26 rollback assets, design references and earlier phase records. See initial.json. |
| 2 | Presentation | Implemented | Franchise crest, player portraits, visual statistics, activity, replacement and report links. See Phone-gallery.pdf. |
| 3 | Investigation | Sampled | Authenticated inspection including 45 destination returns, 35 disclosure checks and a second, deeper roster. Conditional routes vary. |
| 4 | Header | Implemented | League-specific identity and fallback, franchise and manager attribution, record, standing, owner and title evidence where available. |
| 5 | Season ranking | Partial pool | 28 historical checks and 64 controlled results. Ranks require a matching scoring period and complete recorded appearances. No claim of full NFL coverage. |
| 6 | Availability | Implemented | Compact status, fantasy designation, exceptions, portrait fallback, PPG, projection and pricing. See full2374-problems.png. |
| 7 | Outlook | Implemented | Optimal coverage and comparable teams qualified against total franchises. Submitted list remains independent. |
| 8 | Depth | Implemented | Modeled absence, legal entrant, projected cost and linked slot moves. Older saved evidence may lack replacement IDs. |
| 9 | Provenance | Implemented | Exact first timestamp and expandable groups up to 12. Source observations and stored UTC unchanged. |
| 10 | Lineup | Implemented | Net personnel changes, combined effect, lock and uncertainty, all slots and reserves. Verified against existing optimization. |
| 11 | Byes and picks | Implemented | Affected players, weeks and portraits, grouped draft rights, owners, pick dossier and price basis. |
| 12 | Lower page | Implemented | Planning links, history fallback, trade and waiver counts, directional completed moves, attribution and source coverage. |
| 13 | Home | Corrected in fixtures | Expired warning retained, fresh advice separated, verified resolution and locks, return state and language. Natural live transitions require independent observation. |
| 14 | Rankings and grades | Investigated | Separate assessment model withheld. Saved grades can persist during preparation pressure. No change to evidence thresholds or rankings. |
| 15 | Preservation | Open items | 936 fields, 1,052 interaction records, six additional contracts. All 56 inherited obligations retain their exact limitations. |
| 16 | Acceptance | Sampled | Responsive Chromium at five widths, four formats and supplemental cases. Physical iPhone Safari still open. |
| 17 | Validation | Reconciled | Exact sources, original receipts, ten gates twice, pinned environment, limits, cleanup, supplemental controls and timings in controls/. |
| 18 | Publication | Pending | Guarded preparation, readback, exact merge, publication and production checks must follow validation. |
| 19 | Handoff | Staged | Detailed report, phone gallery, preservation ledger and independent Scout instructions. Acceptance belongs to Scout and the owner. |
