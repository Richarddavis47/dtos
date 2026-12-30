# DTOS Phase 7F • What happened after kickoff?

**Recommendation for managers.** Use the projection to choose a lineup, then check who is available and how soon the backup locks. Give a small projected edge less weight when the higher option might miss the game. In the verified sample, even a player projected to add 15 to 20 points averaged 11.54 actual points. That result comes from one selected football week. It cannot predict what the next questionable player will score.

**Product decision.** Keep the projection model. Put the actual result next to the historical forecast. Indicate small edges and uncertain starts at the decision. A forecast-selected lineup that lost points deserves the same visibility as one that gained. Avoid assigning a win probability, repricing a pick or changing trade eligibility on this evidence.

## 1 • What changes for a manager

A saved forecast can be compared with two different outcomes. First, how many points did those specific projected starters deliver? Second, how high could an optimizer have scored using the results? Mixing the two flatters an advisor every time it misses a breakout. In the signed-in demonstration, switching the QB projected **15 more**. The submitted lineup scored **57**. The alternative scored **34**, a loss of **23**. The best lineup in hindsight also scored 57. Build 2365 showed the forecast edge and the ceiling. Build 2366 shows the loss too.

Season Performance counts higher, lower and tied outcomes for weeks with a supported projected upgrade. Weekly Coaching and manager reports show the score and the difference. A tie after a projected advantage counts as a tie. An unchanged lineup earns no substitution credit. These are replays of saved projections. The app cannot prove the manager saw or acted on a recommendation. It makes no claim about management skill.

Before kickoff, a 0.20 edge remains actionable with a short explanation of how close the lineups are. A questionable or doubtful entrant gets a conditional start instruction. The earliest affected deadline still matters. One point is a display description, with no threshold on expected value, qualification or statistical significance. The card keeps the names and the exact change behind the existing disclosure. No trade, sync or roster automation was added.

## 2 • What makes a forecast

The source inventory gives 26 stages with files, revision and byte digests. Here is the decision path.

| Layer | Inputs and computation | Interpretation |
|---|---|---|
| Weekly NFL evidence | Sleeper bulk weekly player rows including projected stats, season, role, week and provider update time where present. Normalize the response and quarantine conflicting identities. | A prediction with a revision clock. The provider can update a historical week. |
| Player points | Apply the league's verified scoring weights per statistic, accumulating decimal contributions and applying the primary role once. | DTOS computes fantasy points from the provider's football predictions. A second eligibility tag does not earn another reception bonus. |
| Availability and coverage | Use the applicable generation, status, scheduled game and supporting fields. Preserve supported zero and negative scores. | Unpriced evidence, uncertain participation and a known absence have different meanings. |
| Submitted and optimized lineup | Score the recorded starters separately. Maximize the sum of supported players over eligible distinct slots including FLEX and Superflex. | An optimum under these inputs can lose in real life. |
| Bench, injury, bye and QB | Remove the affected player, check available substitutes and reserve restrictions. Keep conditional play distinct from dependable cover. | A scenario cost has no implied chance of occurring. |
| Games and playoffs | Matchups use the applicable period, current scores, remaining opportunities and known locks. Longer windows use the supported weekly projections. | A projected margin assumes the remaining players and schedule. A multiweek round is unfinished until the applicable games are complete. |
| Trade and roster | Compare each side's pre and post assignment by week. Keep immediate, weekly mean, playoffs, capacity, partner and reserve effects separate. | A season total, an average, a spot start and an absence shock answer different questions. |
| Strategy and history | Team strength, depth, age, draft holdings, standings, deadline and opponent evidence inform competitive and franchise judgments. | A window or manager assessment is a judgment. Market and player trends are observations of changes over time. No championship probability follows. |

The projection service attaches the evidence and scoring identities to the published generation. It refreshes through the existing synchronized provider path. The player feed uses freshness bands under one hour, under six hours and older, with separate unknown handling. Refresh success, cadence and source update time can differ. Read-only consumers use the prepared generation. The ingestion and calibration helpers are not evidence that a fitted DTOS forecast replaced the active Sleeper calculation. The audit found no prospective customer sample in the standalone actual-recording interface suitable for proving performance.

**Confidence audit.** The service assigns 90, 70 or 45 to scored projections by freshness and can assign zero to missing evidence. Conditional scoring withholds the numeric rating. The matchup summary uses High from 75 and Medium from 50 on aggregated evidence and leaves win probability unset. Market coverage and agreement, data freshness, strategic conviction and a player's chance to play measure different things. None of those scores was validated as a frequency. Planning should continue to show the actual condition. In particular, a fresh projection for an uncertain player can still miss badly.

## 3 • Historical record and leakage controls

The research used league results available on 30 December 2026 UTC, stat feeds through Week 16 and previously published archives. The four league histories cover 15 league-seasons, 251 league-weeks and 2,678 team-weeks with 74,083 player entries. Day Traders reaches 2021, Granite 2022, Arkham 2026 and Dynasty Best Ball 2024. Season lengths, rules and membership vary. Early Day Traders settings differ. The history matrix records the differences. No production account was queried for hidden history.

| Class | Usable evidence | What it can establish |
|---|---|---|
| A | 0 complete contemporaneous advice and submission pairs | There is no defensible customer adoption or benefit rate. |
| B | Phase 6D, 228 forecasts with a primary standard position, 225 scored. Phase 6A, 54 selected forecasts, 50 scored. | Dated player estimates with incomplete supporting context. Keep these samples separate. There are 214 distinct matched player-week identities across them. |
| C | 9 distinct frozen pre-trade lineups, 94 replacement comparisons, 28 sides of 14 trade scenarios, and 53,334 lagged-score comparisons | Controlled what-if decisions, conditional on the supplied pool and alternatives. The inputs and case selection are correlated. |
| D | 140 paired availability cases per build, three scripted browser situations across five sizes on two builds, plus regression fixtures | Reproducibility, arithmetic, timing rules and usability. |
| E | 2,466 player rows across six weeks from the later provider snapshot | Revision and coverage diagnostics only. |

The [Phase 6D receipt](https://github.com/Richarddavis47/dtos/tree/5f191c4b390eed0bb5f173dc79a2e71559e31678/.task-evidence/phase-6d-2357/production) sealed the player pools by December 21 at 04:38 UTC. Its Week 16 source clocks preceded the published commit. Games occurred December 24–28. The sample was selected through historic research into qualifying offers. Repeated package variants contribute one player per league and week. Of 265 distinct pool entries, 30 lacked scoring statistics, six had unsupported scoring, and one dual DB/WR was outside the primary position analysis. That player's WR eligibility still counts in lineup assignment. We matched 224 through league points and one by supported raw statistics. Three lacked a usable return. A zero required evidence.

The [Phase 6A release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.138) published on December 20 at 07:28 UTC. We used the archived changed-player sample and the documented Allen example. Only Week 16 or games strictly after publication day in Week 15 were admitted. Name and position had to match uniquely. Of the 50 scored estimates, four were in Week 15. Selection for a scoring correction favors kickers, defenses and players with special scoring. These are different populations and some players overlap.

No present team assignment or final standing was used to generate an earlier expectation. NFL game dates establish the time ordering for the admitted sample. Exact injury-update, lock, game-end and first actual publication timestamps were not universally preserved. The research therefore uses a conservative day boundary and skips same-day cases. One historical association by name can be less reliable than a persistent identifier. Team-week final submissions are postgame observations. Intervening management, late news and scoring corrections remain unknown. All postgame identifiers and individual scores are used solely for outcome matching or separate diagnostics.

**Why a historical endpoint is insufficient.** In the later Week 16 feed, 303 of 412 rows carried a source update after the listed game date. A raw re-score of 227 of the 228 comparable earlier rows differed from the archived value. This comparison also allows differences in normalization and precision. It does not attribute every difference to a provider revision. None of those reconstructed forecasts enters the accuracy calculations.

## 4 • Scoring before forecasting

Each independent actual-score check used the league's rules and the reported NFL stat line, with the specific primary role bonus, field-goal distance and missed kick handling. The source of comparison was the league's published player score. This checks a scoring transformation against the same provider's league outcomes. It is not independent evidence about what happened on the field.

| Format | Stat joins | Without join | Verified zeros | Negative |
|---|---:|---:|---:|---:|
| Day Traders, managed Superflex | 4,041 | 724 | 957 | 28 |
| Granite Gridiron, managed one QB, kicker and defense | 4,494 | 666 | 941 | 42 |
| Arkham Asylum, Superflex and additional scoring | 3,720 | 656 | 765 | 13 |
| Dynasty Best Ball, automatic Superflex | 4,109 | 676 | 951 | 28 |

Of 16,364 joins, 16,242 matched before cent rounding. All 16,364 were within half a cent plus floating-point tolerance. The 2,722 unjoined entries were excluded. The field table separates passing, interceptions, receiving, rushing, returns, special teams, bonuses, kicking and defensive components. It includes 58 nonzero missed-kick contributions at Granite. Arkham included 472 passing, 1,018 rushing and 1,680 receiving first-down contributions and 190 kickoff and 86 punt return-yard contributions.

In contrast, the later forecast snapshot showed 174 positive passing first-down estimates, 1,326 receiving and 1,122 rushing. Respectively 153, 758 and zero exceeded paired opportunity counts by more than 0.01. All three sets were within 0.011 of yards divided by ten. Positive kick-return yards were absent. There were 260 positive punt-return rows. These are observations of the feed. They do not document provider intent. No cap, inferred return or zero fill was added.

The archived Allen example projected 22.57 passing first downs on 18.74 completions, contributing 11.285 points at 0.5. His actual 12 passing first downs contributed six. The full conditional estimate of 43.2114 finished below his 46.89. One component's error and the whole projection can have opposite signs. Preserve the qualification and ask for field definitions and versioned pregame samples before changing mathematics.

## 5 • Player outcomes and independent comparators

Error is forecast minus actual in the applicable league's points. MAE averages absolute errors. RMSE weights larger misses more heavily. Average ranks handle ties in Spearman correlation. The descriptive large-miss count uses ten points. The study does not divide errors by a score near zero.

| Phase 6D Week 16 | Rows | MAE | Signed bias |
|---|---:|---:|---:|
| QB | 27 | 5.17 | +2.12 |
| RB | 71 | 6.09 | +0.83 |
| WR | 79 | 5.65 | +1.95 |
| TE | 42 | 5.07 | +3.78 |
| K and DEF | 3 each | 3.95 and 2.43 | +0.93 and −0.02 |
| All | 225 | 5.56 | +1.92 |

The median absolute miss was 4.42 and RMSE 7.15. Signed errors at the tenth and ninetieth percentiles were −7.71 and +9.99. Forecasts ran high in 152 cases and low in 73. There were 34 absolute misses of at least ten and rank correlation was 0.478. The 0–5 band averaged 2.85 projected and 3.21 scored. The 10–15 band averaged 12.04 and 8.98, the 15–20 band 16.85 and 11.54, and the 20-plus band 22.05 and 18.63. Samaje Perine scored 31.6 against 9.685. Bijan Robinson was questionable and delivered a recorded zero in two leagues. Count that as one football event.

Among 191 active rows MAE was 5.13. The 11 questionable rows averaged 9.61 absolute error, with ten estimates high. The 16 out and four IR rows averaged 7.65 and 8.85. These are advance estimates conditional on playing. They are not recommendations to start confirmed absences. A few correlated games cannot establish permanent injury adjustments. Rookie, recent-role, injury-return and multiple comparable forecast horizons lacked dated history for reliable splits.

| Identical scored observations | DTOS | Previous played game | Prior four | Season mean | Position mean |
|---|---:|---:|---:|---:|---:|
| Phase 6D, 225 | 5.56 | 7.21 | 5.96 | 5.80 | 6.20 |
| Phase 6A, 50 | 4.53 | 6.70 | 5.81 | 5.46 | 5.99 |

The second sample has median absolute error 4.13, RMSE 5.90, bias +1.34 and correlation 0.491. Baselines on both samples stop at Week 14 so no Week 15 result enters the predictors. Position means use previously rostered participants with a compatible role. Historical scores available today can include corrections. Repeating league views does not multiply independent games. In 1,000 resamples grouped by the 176 Phase 6D player identities, the central 95% of MAE estimates ran from 4.79 to 6.31. The paired MAE difference versus season average ranged from −0.62 to +0.10. These intervals describe this selected week only. Shared games and week shocks limit generalization.

A separate rolling test used the four most recent *recorded league scores* including observed zeroes. It required four earlier observations and restarted by season. Among 39,813 prior-season comparisons, last score, trailing four and season average gave MAEs of 6.19, 5.45 and 5.57. Weeks 5–12 of 2026 gave 6.87, 6.09 and 6.09 for 8,941 observations. Weeks 13–16 gave 6.28, 5.45 and 5.73 for 4,580. These comparisons omit players with inadequate history and use no DTOS forecasts. There is no fair way to declare a winning projection model by comparing errors across the two different populations.

## 6 • Decision quality

The independent slot check uses an augmenting path to place distinct players in legal positions, processing the highest supported scores first. It can reassign a FLEX player to another eligible slot without counting a second decision. All 56 pre and post lineups in the archived Week 16 controlled trades reproduced their projected scores. Nine unique pre-trade lineups remain after de-duplication. All nine overshot the actual score of their frozen starters, by 44.66 points on average. This severe result comes from a small, conditional trade pool. It makes a case for rechecking availability close to kickoff.

**Managed lineups.** Four comparisons had all final starters in the projected pool. In the following table, the projected choice column is what the selected players actually scored. The trailing-four baseline uses only prior games. The diagnostic ceiling uses available results in the research pool. Legal eligibility at every live lock cannot be established.

| Group | Final submitted | Projected choice | Trailing four | Known-score ceiling | Entrants |
|---|---:|---:|---:|---:|---:|
| C03 | 156.04 | 121.54 | 106.98 | 162.04 | 3 |
| C04 | 80.82 | 82.02 | 89.82 | 116.92 | 1 |
| C08 | 141.72 | 141.72 | 134.30 | 167.76 | 0 |
| C09 | 166.24 | 146.06 | 153.06 | 178.34 | 2 |

The three changed comparisons gained 1.20 once and lost 34.50 and 20.18. Mean −17.83 and median −20.18 excluding the unchanged lineup. Including the unchanged case gives mean −13.37 and median −10.09. No changed comparison flipped the result holding the opponent fixed. These are retrospective comparisons with a final submission. Authentic adoption, advice success, harm frequency and causal wins are unmeasured.

**Start or sit.** Holding other starters fixed as a set, a fresh legal assignment replaced each selected player with the best available active option. The higher projection beat the alternative in 30 of 39 managed comparisons. The five sub-point cases went two higher and three lower. There were 94 distinct conditional comparisons across 96 unique players, including 55 automatic-league combinations. The same fallback can appear in many scenarios. They cannot be added as realizable lineup gains. The gap bands are descriptive. In particular, they do not warrant a confidence percentage for an individual choice.

**Timing.** A backup locking Thursday can require a decision before a questionable Sunday starter is cleared. A late inactive player may have no unlocked replacement. The existing urgent backup order, submitted slots, lock expiry and period boundaries remain. Preserve late FLEX flexibility when eligibility permits. Live points or a first playoff leg change the remaining problem, but a mean alone cannot identify the safer option or the best upside play. There is no reliable distribution of conditional outcomes here.

**Best Ball.** Five frozen lineups belong to automatic scoring. Three had final contributors fully represented. The automatic lineups outscored the frozen selections by 22.76, 35.46 and 61.40. Three, five and five other players contributed respectively. Their totals equaled the optimized actual scores in those three pools. The other two had different membership or unsupported alternatives, so no defensible full pair is claimed. The 34 higher and 21 lower single-option comparisons here measure depth. No manager gets a coaching penalty.

**Replacement.** There were 25 distinct league and substitute combinations. The eight QB rows had MAE 3.79. A reserve estimated at 10.26 scored 3.64 even with a recorded start. That player contributes in more than one league. Four RB rows had MAE 3.88, six WR rows 4.04 and five TE rows 2.71. The remaining two involve kicking and a dual-role player. A roster spot, projected participation, documented start and productive substitute are separate facts. No universal point floor was fitted for backup value.

**Trade consequences.** Fourteen archived proposals gave 28 side comparisons. Score only the original contributor swaps, freeze later transactions and hold all other decisions constant. We found 15 directional agreements, nine reversals and four flat cases. Counting each distinct contributor exchange once within a league gives eight agreements, seven reversals and two flat. One side projected to add 2.435 and its contributors produced 11.04 more. Its partner was projected to add 1.416 but the contributors delivered 7.80 fewer. Both sides need scrutiny. These are hypothetical scenarios with pregame inputs. We lack a series of completed recommendations linked to later management, remaining-season and playoff results. Market fairness and championships cannot be inferred.

**Rebuild.** The earlier 32-choice review judged 16 holds, 13 negotiations and three purchases worth pursuing as offered. These historical judgments remain separate from calibration. For a veteran RB, target-heavy WR or scarce TE, look for the replacement who can take a real assignment now, then measure the weeks lost before the first available compensation. An early selection can restore flexibility without covering the next Sunday. The production error observed here makes a promised date of recovery unsupportable. Reserve qualification and broader rebuild changes for further product review.

## 7 • Prospective accountability and privacy

The ordinary Sleeper synchronization already stores bounded weekly lineup evidence. This release reuses it. The record binds league, season, roster, observed lineup, slot eligibility, scoring, projection generation and clocks. Up to three observations are kept for a team and week, with bounds of 18 weeks, 32 teams and 64 members per team. The first, latest fully open and latest observations serve different purposes. Never combine two rosters to build an imaginary bench. No new personal tracking, provider mirror, permanent table, per-view event stream or background work.

Check source and forecast times against capture and player kickoff. A game marked as started or complete at capture cannot create a new pregame assignment. A confirmed unavailable starter can have an actual result without a usable forecast. Withhold comparisons that lack required evidence. Preserve separately verified compatible historical snapshots. Solve with forecast points alone, compare the exact selected identities against final scores and keep hindsight separate. An authentic zero, negative score or adverse result must survive. This is an opportunity replay. It cannot recover missing decision timestamps, prove an alert was read or identify whether a customer followed it.

Use future complete, contemporaneous weeks to evaluate close decisions. Preserve the independent unit of analysis, the eligible opportunity denominator, time to lock and coverage failures. Report managed and automatic leagues separately. If actual recommendation delivery or durable cross-account outcome analytics are desired later, establish privacy scope and retention before collecting anything additional.

## 8 • Release time and safeguards

The original 2365 report gives 8 h 31 min 43 s. File timestamps independently bound 8 h 29 min 39 s from the recorded preflight to the final checksum receipt. The endpoints differ. The timestamps do not identify every minute of work. The critical path went through repeated local attempts, final local validation, the local recovery suites and guarded release. Adding concurrent job durations would overstate elapsed time.

| 2365 stage | Recovered measurement |
|---|---|
| Workspace, source, dependencies, initial investigation and changes | 7 min 22 s between recorded preflight and the first candidate file. Research continued alongside validation. Individual durations for these overlapping activities are unavailable. |
| Superseded local executions | Five containers spent 15,394.67 seconds in aggregate before final validation. They include a 9,008 s container with a 9,000 s watchdog and 4,796 completed tests. No credit was given. Other receipts reflect stopping, source replacement, the clock issue or browser failures. |
| Final local | 8,084.55 s inside the validator and 8,086.20 s container time. The longest test module was the full Trade browser journey at 302.18 s. |
| Final hosted | 4,322.90 s inside the validator and 4,542 s job time. Product Browser ran 1,989 s concurrently. The 13 final jobs totaled 9,508 runner seconds. |
| Provider capture, benchmarks and screenshots | Separate runners overlapped the critical path. The earlier two benchmark executions recorded about 2,634 and 2,671 s. Manual visual time was not separately instrumented. |
| Recovery and packaging | 913 s elapsed after local exit to the supplemental log and 142 s more to the plan. CPU time for compression, checksums and fixture creation cannot be separated from these wall intervals. |
| Preparation and deployment | 754 s preparation job, about 799 s including readback. Publication job 240 s. Merge to checksum receipt 292 s including overlapping deployment checks. |

The original timeout and browser failures have different signatures. The timeout contained no recorded failed test. A delayed browser history fixture depended on an observation clock outside its prepared period. Other failures found no expected cards despite an HTTP response. A response alone does not prove the page was ready. Core contention can increase durations without explaining every assertion. No unexplained waiting interval has been assigned to CPU, reviewer or developer activity.

**What changed in the work for 2366.** This is high risk because scoring inputs, availability and historical evidence interact. The independent canonicals remain mandatory. We used the existing pinned local image and committed harness, kept the local two-core placement, reserved other CPUs for lightweight analysis and serialized other local Docker work. We started the independent hosted jobs immediately, rather than waiting for local completion. The same frozen inputs feed both sides of each comparison. We reused the verified historical archive, released redundant working copies using Git and checksum comparisons, and kept new evidence outside the application tree. Every original validation artifact is source-bound. A historical release result never counts as current validation.

Source-record to local invocation took 22.7 seconds versus 714.4 seconds for the final 2365 candidate, about 11 min 32 s less startup delay. These intervals include scheduling, so this is an observed difference only. No claim is made that the optimizer or validator became faster. The largest opportunity is to keep the final revision stable, capture diagnostics on the first failure and avoid running competing browsers on the same two cores. The module timing ledger identifies where to focus. Do not shard stateful tests before proving independence.

**Future selection policy.** During development use a documentation check for isolated prose, render checks for isolated visual work and the touched unit, integration and browser paths for contained functional work. Treat unknown dependencies, scoring, trust, storage, isolation, projections, resource and release changes as high risk. Retain the existing mandatory release gates. If a later policy separates documentation-only changes, limit that to a positive path allowlist, verify the application tree and dependencies are unchanged, and route any uncertainty back to full validation. No such waiver is active.

## 9 • Which decisions changed

The product change concerns how managers read forecasts and evaluate completed decisions. A small edge can still justify changing the lineup. When availability is uncertain, make the change conditional on the player being able to play. When a projected alternative scores fewer points, show the loss. This is consequential for a reader deciding whether to repeat yesterday's choice. No numerical forecast, Neutral or Custom price, discovery budget, eligibility rule or partner assessment was changed.

### One common input set

The before and after sides of [study 52658689424](https://github.com/Richarddavis47/dtos/actions/runs/52658689424) each used the same frozen observations, four league configurations, 42 teams, 1,203 roster assignments, 438 picks, 15 prepared weeks, recorded standings and isolated open trading windows. The formats are Day Traders (0), Granite Gridiron (1), Arkham Asylum (2) and Dynasty Best Ball (3). These simulations have no effect on any owner's trades. Exact identities and full customer decisions count separately from repeated evaluations. A primary can have multiple visible choices. Optional offers remain optional.

| Panel | Searches | Full evaluations | Primary | Visible | Empty |
|---|---:|---:|---:|---:|---:|
| Established | 102 | 13,180 | 44 | 70 | 86 |
| Designated Win Now, included above | 54 | 7,915 | 24 | 34 | 45 |
| Separate comparison | 38 | 5,085 | 104 | 175 | 9 |
| Additional probes | 8 | 1,918 | 3 | 5 | 7 |

Both builds agreed in each row. The established sample yielded 32,123 constructions, 10,177 distinct evaluated packages, 83 credible assessments, 67 credible visible choices and three optional choices. Fifty strategic structures underlie those 70 choices. The other assessments include 3,198 missing evidence, 1,874 partner limitations and 7,905 strategic rejections. Both builds made zero prepared evaluation provider calls. The 1,606 separate reference observations cover 630 independent, 629 previous reference and 347 fixed examples. Fourteen historical cases are reported separately. No customer offer was gained, displaced or reclassified by the code. The empty changes exports deliberately contain headers.

The previous release report counted 68 visible, 89 empty and 46 empty Win Now. The new run on the released code alone changes those counts. The player, weekly and Market files have different digests. The former rosters retained 302, 322, 270 and 292 common assignments respectively. Seventeen choices appeared and 15 disappeared when the observations changed. The separate refresh review assesses each changed appearance with its exposure, compensation and partner evidence. Five merit pursuit, 13 negotiation and 14 holding. These are independent judgments about specific offers. A missing offer cannot be attributed to an individual field without an additional controlled intervention.

### Football controls

- **Succession.** Goff for Jones and the exact club 2 third in 2027 still gives up 508 for 497. The seller loses 18.95 immediately, 10.07 weekly and 22.17 in the playoff period. Both McCarthy conditions retain Hold Your QB. A speculative pick cannot cover the open slot. The 140 paired availability cases across four configurations and 28 compensation and strategy variants preserve the distinction between uncertainty, confirmed absence and real alternative cover.
- **Insurance.** Young for Smith offers 8.974 points now. In the Allen absence scenario, exposure rises from 2.6366 to 31.5174. Net effect in that scenario is −19.9068. Protect depth. The healthy case and the absence case both matter. A zero probability or certainty of absence would misstate the evidence.
- **Acquisition.** For the captured Young purchase, the Kupp construction costs 510 against Brown's 696 with the same first. Both buyers improve by about 7.96 per week. The partner gains only 0.29 or zero while losing cover in seven weeks. Discuss cover first and protect Brown. The separate Mayer and first route to Daniels still offers about 8.67 a week, with seller cost and lost reserve weeks that need negotiation. This supported personal gain does not resolve their incentives.
- **Conditional evidence.** The historical Allen, Tremble and original club 2 second in 2029 package for Lawrence and St. Brown remains strategically poor on the refreshed capture. The earlier replacement depended on Stroud and could not count an unavailable Lawrence. Cousins for Green or either Higgins package lacks required evidence here. A different year or round cannot create an active quarterback. The Goff acquisition controls still distinguish buyer interest from missing evidence or a weak seller case.
- **Price and production.** In Phase 7D the 554 London and 321 middle second totaled 875 against 915 for JSN. Five generic fourths totaled 925. Neither sum establishes legal ownership, enough usable players, a replacement receiver or a reason to accept. The exact club 2 second there priced at 291. Keep estimated and exact assets separate. These are dated comparisons. No sale, timing probability or expected rookie points follow from them.
- **History.** Preserve the saved 480 Nix, 475 Young and 211 original 2028 third against 776 Burrow and 390 Skattebo, equal 1,166 totals and +15.10 and −20.05 effects. An explicit current evaluation may disagree. Back, failed Balance, incomplete evaluation, Compare and Scenario must keep the recorded terms. The separate 995 against 75 loss, 400 against 400 improvement, credible strategic premiums, protected assets, active roster capacity and opponent reversal remain distinct controls.

### Custom and league isolation

The paired study checked 1,599 personal slots and 960 probes. In the dedicated disposable account suite, 23 scenarios per build include the historical 592 saved and 694 eligible pattern. Independent slot calculations agree for 4,196 observations. Exact pick ownership, supported missing prices, revised personal positions, concurrent reads, saved terms and independent Neutral totals remain separate. Disposable owned coverage uses 37 player and one pick examples. The prior owner's 31 plus seven and the earlier named prices are historical records only. Their personal preferences were untouched.

## 10 • Cost, presentation and recovery

The complete paired research workload took 3,009.92 and 3,011.18 seconds wall, 3,006.19 and 3,007.39 CPU seconds, with peaks of 478,298,112 and 479,113,216 bytes. This is a practical tie. The established 102 searches alone took 1,321.27 and 1,320.13 seconds. The smaller probes below show the first call followed by the warm median, in milliseconds. The sample is small, especially the two search calls and three saved offer restorations. See performance-comparison.csv for CPU, count and execution environment.

| Operation | 2365 first / warm | 2366 first / warm |
|---|---:|---:|
| Lineup optimization | 0.078 / 0.059 | 0.071 / 0.062 |
| Replay | 0.721 / 0.617 | 0.628 / 0.467 |
| Season week view | 2.439 / 0.443 | 2.420 / 0.432 |
| Strategy and absence | 115.8 / 27.6 | 124.9 / 28.0 |
| 694 price map | 0.507 / 0.426 | 0.497 / 0.426 |
| Concurrent reads | 40.4 / 42.5 | 39.5 / 39.0 |
| Full Custom trade | 160.3 / 75.0 | 161.4 / 75.9 |
| Custom search | 666.6 / 657.6 | 660.3 / 648.5 |
| Restoring saved offer | 648.6 / 302.2 | 607.1 / 322.4 |
| Signed-in Chromium | 261.6 / 186.1 | 180.4 / 193.8 |

Replaying projected selections uses the already captured weekly records. Storage limits, provider traffic and account permissions stay the same. The four 412-player transforms, historical reconstructions and separate saved insurance sensitivity calculations include uncapped Python runs. These demonstrate functional behavior only. Resource findings rely on the separately measured cgroups. Raw week ingestion and scoring have their own labeled timing rows. Timing differences here cannot establish a speedup.

Thirty authenticated disposable captures compare both builds for a close choice, conditional entry and a completed unfavorable result at 320×432, 375, 390, 430 and desktop. I inspected the rendered screens. A manager can see a narrow projected benefit, identify the uncertainty and check the loss without turning hindsight into a forecast. On the shortest viewport the fixed navigation occupies part of the scrolled view in both builds. Scroll to read the full card. No horizontal overflow, browser exceptions or extra trade requests were recorded. This is responsive Chromium evidence. No physical iPhone test or owner interaction is implied.

### Original attempts

The first focused run had five errors and one assertion failure in eight tests. We corrected the test context and equivalent slot ordering, then all eight permanent tests passed. A local attempt to prepare the disposable research browser also encountered memory admission. The bounded research capture subsequently ran on GitHub under run 52659537395. Research never substitutes for a release gate.

The first local canonical encountered MarketWarmingError in the current production browser fixture. Peak at that interval was about 1,463 MiB with 849 MiB anonymous, against 1,004 and 865 in the earlier build. The difference was concentrated in nonanonymous charges. We reclaimed duplicate clean working copies while preserving commits and archives. The same case in the complete rerun used about 937 MiB with 845 MiB anonymous. These are interval measurements. They do not isolate the cause of each page charge. Admission, limits and assertions remained intact.

The first hosted canonical under run 52658629762 passed all 5,167 tests. Its live HTTP gate then detected a TCP listener without an observable PID during startup, refused to claim ownership and failed cleanup verification. A race in process inventory is plausible. The available log cannot prove it. The attempt is failed and its original 105,060,432-byte archive is preserved. A fresh complete hosted canonical was required. Unrelated passing jobs on the same source remained valid.

### Standing visual acceptance

I inspected all 76 current renders across 18 standing families using reduced contact sheets, plus paired crops of every changed region. The four Commissioner Desk visit timestamps moved by a day. The other 72 images matched the prior release in RGB. Trade showed both 1,166 totals, the neutral zone, distinct signed effects and a separate partner objection. Expanded details retained the exact third, keyboard focus and reserve concern. Incomplete rankings gave explicit recovery options. I also inspected the separate quarterback captures for hold and succession exceptions. The publisher verified the image records and source bindings. This is fixture review. It cannot establish ease of use on a physical phone.

The initial local check of the proposed release plan rejected a handoff file containing the short release description. That description lacked the candidate and tree identifiers. We preserved the failed plan log, replaced the attachment with the complete independent Scout instructions and rebuilt the recovery archive. No application files, validation results, assertions or draft identity changed.


## 11 • Release record and verification

The baseline was [2365](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.150), main e8004ee34ba31d4e68907701f19d93c2da5a8a2c, tree 4fa0e7cf18ceae5b11b5bf4353783328ddb0fa5b. [PR 456](https://github.com/Richarddavis47/dtos/pull/456) supplied af267cf3e0672eb26bf7ae8af0b515caa7fabfe2. The verified [squash merge](https://github.com/Richarddavis47/dtos/commit/784d8614769f4f3166b596a05d7171ccc386d22c) and immutable [v1.22.151 build 2366](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.151) both reference the validated tree 5532cfe8d8eb863676875ac52a8ea14c0c653561. Release ID 503465982. Main, remote and tag agree. The prior tagged release is available as a rollback target. No rollback was exercised.

### Independent checks

| Execution | Elapsed | Kernel peak in bytes | Test starts and completions | Gates |
|---|---:|---:|---:|---:|
| Local | 8,817.88 s | 1,647,452,160 | 5,167 each | 10/10 |
| [Hosted attempt 2](https://github.com/Richarddavis47/dtos/actions/runs/52658629762/attempts/2) | 4,315.81 s | 1,676,337,152 | 5,167 each | 10/10 |

The independent boot and run identities differ. The inner cgroups reported 2,147,483,648 bytes, zero swap and CPU quota equal to two cores. Each included Python, Node and Chromium descendants with no OOM event or remaining child. Both original ordered event files balance starts and completions. Execution multiplicities agree across runs. This count includes repeated suite entries. All 13 hosted jobs passed. Product Browser recorded 833, 38 and 239 executions. All 15 original hosted ZIPs matched source, byte count and SHA-256. The publisher checked the separate local controls, including 126 focused, ten fixture isolation and four harness integrity checks, metadata-only preflight, unused recovery, refresh ownership, draft capital and retained history. The original 2365 release supplies a comparison only. No location exception or policy change was used.

A publisher regression rejected a first transport total of 544,425,454 bytes against the existing limit of 532,676,608. We stored 180 byte-identical PNGs once in the immutable set, indexed by digest and original location. The supplied restoration utility verified all 338 files of the interrupted invocation. No log, receipt or result was substituted. The new transport totaled 514,517,508 bytes, saving 29,907,946 bytes. The full 184 publisher tests passed. The sealed original draft remained 503465982.

### Delivery and service observation

Publisher revision 1481f445541adc73e19c5fc81a523c290f6a7a13 ran [preparation 52686785177](https://github.com/Richarddavis47/dtos/actions/runs/52686785177) and [publication 52687711133](https://github.com/Richarddavis47/dtos/actions/runs/52687711133). The draft readback verified 23 attachments at 2026-12-30T05:33:30.138422+00:00, then the merge completed at 2026-12-30T05:33:58Z. Publication time was 2026-12-30T05:39:45Z. The public readback verified 23 attachments totaling 515,205,150 bytes. Use release-checksum-receipt.json to verify each one. The portable archive includes verify-study.py for independent recalculation with standard Python. Separate certificates are included.

Render dep-dcq9fi6c6qcc73f6re7g moved from start 2026-12-30T05:34:00.392059Z to live 2026-12-30T05:35:14.701848Z. The observation series contains 2 pre-merge and 6 post-merge probes. The post-merge counts by response were 2 at HTTP 200 on build 2365, 3 at HTTP 502 on build unavailable, 1 at HTTP 200 on build 2366. The first observed target readiness was 2026-12-30T05:35:23.365662+00:00. The last old-build success occurred at 05:34:22 UTC. Readiness returned HTTP 502 at 05:34:37, 05:34:52 and 05:35:07. The samples span about 30 seconds between first and last error, with 61 seconds from last old success to first new success. This is a measured interruption with uncertain endpoints. The direct probe record stands even where Render filters show fewer matches. Readiness and liveness passed. Three protected page reads and two protected JSON reads denied anonymous access. Two independent reads checked the same 3 frontend assets against the merged source. Public welcome and demo checks covered 320, 375, 390, 430, 1280 pixels. Render log queries returned 0 error or fatal matches, 0 traceback matches and 0 HTTP 5xx matches from 2026-12-30T05:34:00.392059Z through 2026-12-30T05:40:21Z. Log visibility depends on service retention and access. No production discovery or customer changes occurred.

### Elapsed time and remaining uncertainty

From the preflight timestamp to the public checksum receipt, 2366 took approximately 3:53:04 versus 8:29:39 for 2365. The measured difference is 4:36:34 shorter. This includes queueing, packaging, retries and overlapping work. The final local canonical itself was about 733 seconds slower. The first local attempt consumed 2,464 seconds and the failed hosted job 4,075 seconds in overlapping intervals. The second hosted job finished while local validation was still running. The final local run and the 960-second local supplemental interval drove the later critical path. Packaging through plan took about 218 seconds, preparation through readback 389 seconds and merge through independent public checksums 402 seconds. Exact job and module details are in validation-timings.csv and module-timings.csv. This comparison cannot separate machine load and earlier failed attempts from scheduling benefits.


## 12 • Requirement assessment

PASS indicates the stated protection, implementation or investigation was verified at the indicated scope. PARTIAL flags a substantive limit to the available football evidence or to device acceptance. There is no claim that passing software tests proves reliable forecasts.

| Section | Result | Evidence or remaining limit |
|---|---|---|
| 1 Baseline | PASS | Immutable 2365, PR 455, main, Render, dependency and resource checks, prior research references. |
| 2 Objective | PARTIAL | DTOS can report realized outcomes of supported projected choices. We cannot estimate the effect of following delivered advice across customers. |
| 3 Timing | PASS | Wall intervals, hosted jobs, interrupted runs and local module timing. Missing intervals remain unallocated. |
| 4 Efficiency | PASS | Scheduled independent work, reused frozen inputs and verified artifacts, preserved failed attempts and reduced duplicate storage. No policy waiver. |
| 5 Architecture | PASS | Forecast inventory and source digests from ingestion to customer display. |
| 6 Historical recovery | PARTIAL | Fifteen league-seasons and dated snapshots. Incomplete original clocks, status histories and pre-lock roster states. |
| 7 Hindsight | PASS | A through E populations, timestamp exclusions, separate reconstruction and ceiling. |
| 8 Scoring | PARTIAL | Four configurations and 16,364 joined results. Unjoined rows and ambiguous projected fields remain open. |
| 9 Players | PARTIAL | Dated cohorts with position and availability analysis. Inadequate coverage for a season, rookie, role change or recovery trend. |
| 10 Comparators | PARTIAL | Previous game, rolling, season and positional benchmarks. No licensed independent long-run pregame feed established. |
| 11 Lineups | PARTIAL | Four managed comparisons with final submissions. Zero verified full decision pairs for a causal claim. |
| 12 Start or sit | PARTIAL | Legal substitution probes and gap bands. Too few independent decisions to calibrate a cutoff. |
| 13 Matchup timing | PARTIAL | Clock, locked player, urgent contingency and playoff controls. No calibrated trailing or protecting-lead policy. |
| 14 Best Ball | PARTIAL | Automatic scoring separated. Five diagnostic cases with only a subset covering the full final scoring group. |
| 15 Replacement | PARTIAL | Controlled comparisons and observed outcomes. Limited independence and NFL role histories. |
| 16 Trade forecast | PARTIAL | Estimated contributor changes on both sides of 14 offers. No realized causal championship or transaction return. |
| 17 Rebuild | PARTIAL | Historical individual judgments and replacement paths inspected. Future pick outcomes remain unknown. |
| 18 Confidence | PARTIAL | Evidence strength, availability and forecast margins distinguished. Probability calibration remains unsupported. |
| 19 Model selection | PASS | Chronological comparisons and sensitivity analysis support retaining current numbers. No multi-season superiority claim. |
| 20 Accountability | PASS | Bounded stored snapshots, provenance exclusions, exact starter replay and separate hindsight. |
| 21 Customer experience | PASS | Conditional lineup and close-call wording plus signed realized differences. |
| 22 Multi-league | PASS | Four isolated formats and paired evidence, including scoring and roster differences. |
| 23 Protections | PASS | Exact-source regression, fixture, browser and research controls. Historical observations retain their original dates. |
| 24 Benchmark | PASS | 102 plus separate 38 and eight. Subset of 54 Win Now. Common frozen inputs and separate refreshed comparisons. |
| 25 Valuations | PASS | Isolated partial Custom accounts and Neutral comparison. No changes to the owner's data or pricing. |
| 26 Resource safety | PASS | Independent kernel receipts, subtests and bounded research. Uncapped work labeled separately. |
| 27 Validation | PASS | All required checks, independent full runs, supplemental, visual and publisher controls. |
| 28 Release | PASS | Verified guarded preparation, draft readback, squash merge and immutable publication in order. |
| 29 Production | PARTIAL | Public and technical checks passed. No existing signed-in production session available here and no physical iPhone Safari acceptance. |
| 30 Delivery | PASS | Source-bound investigation, original release receipts, portable research tables, browser package, hashes and Scout instructions. |
| 31 Product standard | PARTIAL | Realized loss is visible. Sustained predictive value still requires multiple independent weeks. |

## 13 • Recommendations for Phase 7G

1. Review a rolling sample of complete pre-lock opportunities from the bounded records. Publish coverage by league and time to lock before evaluating results. Separate weekly choices from duplicate exposures to a single NFL game.
2. Check multiweek reserve activation and non-QB succession in the historical Rebuild offers. Compare actual usable replacements, playoff availability and time to supported compensation with the cost of holding. Keep future rookie points unknown.
3. Revisit first-down and individual return projections only when a provider specification or an independent contemporary stat line resolves the fields. Check bonus boundaries in each league.
4. Investigate the cost of missing a replacement deadline before changing close-call language or recommending upside. Separate explicit game status from projection freshness.
5. Explore a small bounded retry for transient ownership inventory in the validation harness only after proving fail-closed behavior for genuinely unidentified PIDs and cleanup. Keep it separate from predictive work. No such validation change was made here.

The source references and numerical tables are provided for audit. Repeated franchise or player observations should be grouped before inference. The signed-in fixtures in the browser archive are synthetic. Production owner data, raw synchronized rosters, private credentials and private provider archives are excluded. The evidence branch contains portable comparison tables and verifiable receipts, without sensitive feed replication. Independent acceptance is still a separate task.
