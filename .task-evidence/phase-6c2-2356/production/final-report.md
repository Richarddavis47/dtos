# Which good trades never reached review?

DTOS Phase 6C.2 · v1.22.141 / build 2356 · [PR 445](https://github.com/Richarddavis47/dtos/pull/445)

**Yes. Price-based selection and a crowded queue hid some useful combinations.** In 56 paired searches the new constructor brought four additional packages through the existing recommendation checks. Those four packages came from two decisions, acquiring Lawrence and moving Cousins. One Cousins variant deserves particular caution. The other 23 Win Now searches still produced no qualifying recommendation. The clearest remaining gap is Superflex Best Ball, where the independent sample contains several interesting ways to acquire a quarterback.

**Decision for a manager.** In the illustrated Superflex roster, moving Allen only works because the owner already has Burrow and Stroud. The receiving team would give up substantial playoff production. Ask whether the premium quarterback and future second meet their needs. If they need immediate scoring, keep looking. The calculator cannot establish a manager's willingness to trade.

[Baseline 6eced5a8b1f98ea10345afe4545ae8d53a100658](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.140) · baseline tree 3d653e410d518c5ffa882bd446a1069580c8a046  
[Candidate 86fe13f2e0a004ac1d5dea959058ab1fdbbf9efc](https://github.com/Richarddavis47/dtos/commit/86fe13f2e0a004ac1d5dea959058ab1fdbbf9efc) · application tree c3c0f7e0612238586fe9db032c4d1d5557ac9d19

## What was measured

I checked the earlier decision review, 6A, 6B and 6C downloads against their checksums. The original 56 searches covered 42 teams. They produced 6,689 full assessments, 5,639 distinct packages, 18 returned rows representing 16 different offers and 48 empty searches. All 24 Win Now searches were empty. Phase 6A changed 1,424 evaluation rows without changing the surfaced offers. Phase 6B found that Win Now had exhausted qualifying candidates before ranking. Its supplemental evaluations exposed an exception outside discovery. The earlier 2355 run measured 6,695 assessments, 5,654 distinct packages and 13 primary rows. Of its 2,828 Win Now assessments, 1,288 failed execution or legality, 1,240 strategy, 187 partner fit and 113 evidence. Those categories count each assessment once. Overlapping reasons in the supporting records cannot be added.

**The new comparison uses a fresh frozen input on both trees.** The archived studies do not include a complete replayable provider database. For the December 20, 2026 capture beginning at 22:13 UTC, all four league, roster and traded-pick hashes and the NFL state matched the earlier capture. Prices, player information and projections can change. The scripts use provisioned league settings, rosters and exact transferred picks with anonymized roster numbers. They use the same stored projections and Neutral prices on both sides of the experiment. No personal Custom board was assumed. See inputs/origins.log, inputs/source-hashes.json, inputs/configurations.json, inputs/prior.csv, inputs/diagnoses.csv and inputs/leaders39.csv. The original 110 exploratory cases and four additional controls were evaluated separately. Of these 114, 108 failed strategy, three failed partner fit and three qualified. A manual control passing does not imply it appeared in discovery.

All four leagues were closed in Week 15. In an isolated simulation only, the scoring leg was set to the last open deadline week and last completed leg to one earlier. Current standings, availability and price evidence were retained. This tests the search on comparable inputs. It cannot establish what a customer would have seen historically or justify executing a trade today.

| League | Teams | Starters / active limit | Format | Test week / playoff start |
|---|---:|---:|---|---|
| Day Traders | 10 | 11 / 26 | Superflex, three flex, 0.5 extra per TE catch | 13 / 14 |
| Granite Gridiron | 12 | 10 / 20 | One QB, two flex, kicker and defense | 11 / 15 |
| Arkham Asylum | 10 | 10 / 22 | Superflex, RB/WR and receiving flex | 12 / 15 |
| Dynasty Best Ball | 10 | 11 / 30 | Automatic Superflex, three flex | 13 / 14 |

## The Allen exchange, reconstructed

Day Traders, 2026, Club 2 to Club 6, Win Now, targeting Trevor Lawrence. Club numbers are franchise roster IDs within this study. The pick was Club 2's own 2029 second, still owned by Club 2. Both clubs had the players they would send. No new protections were imposed in the replay. This record has no authenticated owner intent, user rankings or guaranteed future pick slot.

| Sent by Club 2 | Neutral | Sent by Club 6 | Neutral |
|---|---:|---|---:|
| Josh Allen (4984) | 859 | Trevor Lawrence (7523) | 597 |
| Tommy Tremble (7694) | 198 | Amon-Ra St. Brown (7547) | 719 |
| 2029-R2-2 | 268 | | |
| **Total** | **1,325** | **Total** | **1,316** |

Raw difference −9. The earlier 6B assessment of the same directed assets, 7d548c646349, was 1,321 each, +8.6196 and −0.752 immediately and +6.51368 and −4.44656 per week. The 6C snapshot was 1,322 vs 1,318 and +5.84512 and −3.8692 per week. Mixing those price gaps would give incorrect shortlist counts. The earlier four-unit diagnostic is retained separately for audit.

**Independent lineup check.** Day Traders gives 0.04 per passing yard, four per passing touchdown, −2 for interceptions, 0.1 per rushing or receiving yard, six per rushing or receiving touchdown and a point per catch plus the TE bonus. The full configuration includes big-play bonuses. I used maximum-weight distinct-player assignments on the scored projections with legal slot eligibility, independently of the production optimizer. This verifies lineup arithmetic using the same scoring inputs. It does not validate future performance.

Club 2 initially started Allen, Rico Dowdle, Travis Etienne Jr., CeeDee Lamb, Matthew Golden, Justin Jefferson, Trey McBride, George Kittle, Dalton Schultz, Jordan Mason and Joe Burrow. St. Brown and C.J. Stroud enter for Dowdle and Allen. The other nine stay. Lawrence was marked Out in the capture. He doesn't cause the immediate improvement. **21.345 + 16.7636 − 8.896 − 20.593 = +8.6196**, from 167.3018 to 175.9214.

Club 6 started Matthew Stafford, Jonah Coleman, Kenneth Walker III, Jaylen Waddle, St. Brown, Jakobi Meyers, Gunnar Helm, Tony Pollard, Jaylen Warren, Jaxon Smith-Njigba and Jordan Addison. Allen enters the Superflex lineup as St. Brown leaves. **20.593 − 21.345 = −0.752**, from 161.3658 to 160.6138. See inputs/independent.json for both complete lineups by week.

| Period | Club 2 projected change | Club 6 projected change |
|---|---:|---:|
| Week 13, only regular-season week left | +8.6196 | −0.7520 |
| Week 14 | +12.0154 | −10.2962 |
| Week 15 | +0.0390 | +3.4228 |
| Week 16 | +6.5830 | −8.7920 |
| Week 17 | +1.2236 | −2.6876 |
| Weeks 13–15 total | +20.6740 | −7.6254 |
| Playoffs 14–17 total | +19.8610 | −18.3530 |
| Five-week average | +5.69612 | −3.82100 |

These windows overlap. Lawrence starts in the new optimum only in Weeks 16 and 17. The reserve comparison loses one supported backup slot for Club 2 in Week 13 and gains one for Club 6 in Weeks 13 and 15. Some reserve point comparisons lack coverage. Both clubs remain 26/26 with no cuts or reserve transfers, each retaining four quarterbacks. Club 2 goes from eight to nine receivers and four to three tight ends. Club 6 goes from ten to nine receivers and six to seven tight ends.

**Verdict.** Fully qualified, “Worth pursuing” under the unchanged evaluator. Club 2 clears its material gain requirement of 5.6164272 by about 0.08 points per week, while spending a second and giving up an elite QB. The receiver solves a credible starting need. For the partner the evidence is a premium QB and priced future capital. There is no independent knowledge of their strategy. The −18.353 playoff cost makes this a risky opener for a contender. The partner has no immediate scoring gain. Keep the caution visible and stop if the deal requires stripping the remaining QB insurance. The assessment is sensitive to availability and should be rerun against fresh evidence before reliance.

**Where discovery lost it.**

1. The correct owner was selected. The target and Allen were available. Neither ownership, a missing roster slot nor a closed-window error in the simulated run prevented evaluation.
2. In Trade For 0-main-6 the first 12-per-side shortlist omitted Tremble. At 18 and 24 all five assets were available. Three-for-two construction existed. The intermediate pass had 147 of 13,872 raw combinations strictly closer in price and the last had 561 of 46,552. These are price comparisons before all admission checks. Four and eight places per shape respectively strongly favored different packages. The captured proposals establish the exact offer never advanced. Only 65 of 240 full evaluations were used. Ranking could not have hidden it.
3. Recommended 0-main-8 also reached Club 6. Its earliest anchors differed. In later Lawrence-based passes the constrained combinations numbered 1,260 and 3,192, with 21 and 49 strictly closer. The offer was already missing before the overall 180-evaluation limit. It remains absent from that workflow. There is no promised parity of generated packages across different workflows.
4. The new late Trade For pass reached the complete assessment, 66 evaluations in total. The exact exchange passed without a scoring, ownership, relevance or recommendation exception. See inputs/construction-traces.json, inputs/tiers.log and results/changed.csv.

The price-perfect Allen, Dylan Sampson and Club 2's 2028 fourth for the same pair was 1,316 each. Same immediate lift, smaller +5.30972 average. It correctly failed the material gain condition. Burrow, Brian Thomas and the second gained +10.2538 immediately but failed compensation for the other team. The generator still misses some permutations that pass manually, including Allen plus Emanuel Wilson (11435) and the same second in inputs/tiers.log. Substitution affects the partner's weekly cost.

## What changed and why

| Workflow | Effective bounds and choice |
|---|---|
| Trade For | Normal 12, 18 and 24 asset shortlists and one, four and eight places per shape. At most two late Win Now probes use the last shortlist. Keep the target, choose the higher-priced same-position starter with the most starts, find a different-position starter coming back and try distinct depth positions going out. The exact pick must narrow the difference within the existing five percent raw comparison band. The upper bound remains 240 evaluated proposals. |
| Recommended | Six, 24 and 48 discovery leads across partners in three passes. Per-partner lead caps of two, 12 and 24. Per-position depths one, two and three. At most three, six and eight constructions per lead. Full evaluation limit 180. The last Win Now pass can propose two more leads within the existing allocation, before generic price neighbors. Compare at most 12 eligible candidates on each side and 24 available picks. Favor the stronger of the minimum gross improvements across both clubs when each receiving side has more supported improvement weeks than the donor has starts. This is candidate selection only. |
| Rebuild Recommended | Prioritize times a sale could help the buyer while the donor can sit that player. Require actual donor coverage. Rotate through positions before taking another player at a position. Resolve further ties using starter cost, gain, frequency, age and ID. |
| Shop | Still expands around a mandatory outgoing asset across permitted partners within 240 assessments. The new targeted probes apply only to Trade For. |
| Better Offer and Balance | Separate revision requests retain their 160 assessment limits. An owner must explicitly apply a change. Manual evaluation reviews the chosen package. No page load or Back action launches discovery. |

The regular per-partner rotation, target constraints, duplicate checks and stopping rules still apply. Five different qualifying groups can stop discovery early. Capital discovery still competes with players for positions in a limited queue. Roster restrictions complicate consolidation when a full counterparty would have to cut someone. A seed can narrow the price gap while leaving the partner worse off. Every new proposal faces ownership, availability, protection, identity, capacity, scoring coverage, bilateral lineup, replacement, partner, price and strategy checks. A partial profile cannot qualify as proof of an unused starter. The five percent test orders additional probes only. No global offer policy, evaluation budget, recommendation score, final grouping or partner behavior model changed.

## Study results

| 56-search measure | Build 2355 on current capture | Build 2356, same capture |
|---|---:|---:|
| Cheap construction checks, including repeat work | 7,469,505 | 7,376,365 |
| Proposals before full deduplication | 10,796 | 10,706 |
| Full evaluations / distinct directed packages | 6,706 / 5,648 | 6,711 / 5,652 |
| Qualified / share of full reviews | 39 / 0.58% | 43 / 0.64% |
| Primary rows / other visible choices | 15 / 18 | 18 / 19 |
| Optional visible / unendorsed exploratory | 0 / 100 | 0 / 100 |
| Searches with specific reasons to hold certain offers | 32 | 31 |
| Empty including one incomplete in each run | 52 | 50 |
| Empty Win Now | 24 of 24 | 23 of 24 |
| Searches at full budget | 19 | 19 |
| Sum of partners reviewed per search | 223 | 223 |
| Sum of different package structures per search | 2,544 | 2,548 |
| Prepared provider requests | 0 | 0 |

The same 6,641 assessments matched completely on the retained fields. Among 65 displaced assessments, 41 had failed strategy and 24 partner fit. None of the previously visible offers disappeared. Of 70 additions, four qualified, 37 failed strategy, 13 partner fit and 16 coverage. Count primary rows and alternatives separately. A single recommendation can include multiple credible packages. Exploratory choices, negotiation advice and a reason to hold a particular offer are separate. No new unqualified offer was reclassified.

For Win Now the full evaluations went from 2,827 to 2,832. The final exclusive results are 1,294 hard execution or legality blocks, 122 evidence gaps, 194 partner limitations, 1,221 strategic rejections and one qualification. Eight searches still hit their budget. The most common problem remains execution or legality. For example, a full roster can make the third incoming player a real cost. The empty-search explanation counts each package once in its primary outcome and can show secondary limitations. A limit reached is scoped to the search and an incomplete search never establishes that holding is best.

### All newly visible offers reviewed

* **Lawrence and St. Brown** for Allen, Tremble and a second. A real lineup upgrade for Club 2 under the tested assumptions. Future assets and QB quality give Club 6 a reason to listen, while its title-window opportunity cost is substantial. See the reconstruction above.
* **Cousins for Elijah Higgins and Club 10's own 2029 first**, Dynasty Best Ball Club 6 to Club 10, Rebuild. The old ordering gave scarce room to a one-week Carson Beck opportunity. Cousins helps the buyer in five weeks, three outside the seller's optimal lineup. He was crowded out before ranking. The revised package returns 36 + 337 = 373 for 327. Higgins replaces Travis Hunter immediately, +3.688. Cousins replaces Higgins, +8.7364. Means +0.39412 and +7.11216. The seller gives up depth and −1.7174 playoff points. The buyer gains +26.8244 playoff points at a meaningful draft cost. A title push might justify it, but a future first for an older QB is expensive.
* **Cousins for Higgins and the 2027 second originally belonging to Club 3, now held by Club 10.** This grouped alternative has the same production and returns 36 + 325 = 361. Earlier access to a prospect versus waiting for first-round upside is a real choice. The archived 355 and 343 were different observations. Neither time nor round alone identifies a superior package. The 2028 second plus Higgins passed separately in a manual test but did not surface here.
* **Cousins for Taylen Green and Club 10's 2028 second.** The other party can slot Cousins in for Greg Dulcich, +9.8894 immediately and +7.34276 per week. This is the least convincing recovery. The seller receives 44 + 282 = 326, no immediate gain and −0.62188 weekly. Green was marked Out and has no supported contribution here. The seller loses backup coverage in four weeks. The second is the credible rebuild incentive. I would prefer the Higgins offers and would not treat Green as evidence of a replacement. This is a strategic concern even though the offer passes the existing checks.

These are projected trade-offs. Neither a customer action nor manager acceptance was observed.

## Independent challenge set

I constructed a bounded search from full priced active rosters and exact transferable picks, separately from production shortlists. For each of two owners per format the candidate pool covered 37 directed opponent pairs across the leagues, 74 in total. The supplementary owner was the first unused full roster. The seed was 6171 + 10000 × league index + 100 × owner + partner. Each small two-by-two stratum evaluated the four single-player exchanges. Larger equal-size, cross-position, consolidation, expansion, player-plus-pick, QB replacement and paired compensation strata were sampled using price, lineup assignment and seeded diversity. The design excluded anticipated overflow in its initial screen and constrained picks to the current holder. The gross lineup screen is independent, while qualification uses the same full bilateral evaluator. The sampled universe has a price and coverage bias.

The research scripts include the initial sample, wider compatibility screens and corrected passes. The first export omitted some non-trade-pool roster members and did not fully express dual eligibility. I repeated the affected comparisons with full membership and eligible positions, including Travis Hunter. Duplicates are collapsed by directed asset identity. The final ten qualifying cases have independent weekly means matching the evaluator on both sides. Seven hard invalid assessments stayed excluded. Earlier test runs are preserved separately from the analysis. The challenge set informed development. It is not a blind accuracy estimate.

| Reference group | Distinct full reviews | Qualify | Before / after intersections with all assessed cases | Before / after qualifying overlap |
|---|---:|---:|---:|---:|
| Original Win Now owners | 1,830 | 1 | 25 / 26 | 0 / 0 |
| Four supplementary owners | 1,688 | 9 | 5 / 9 | 0 / 1 |

Out of 3,518 cases, the other outcomes were 3,028 strategic, 258 insufficient evidence, 215 partner and seven hard blocks. Only one of ten passing packages was recovered from this particular set. The Allen and Cousins controls are separate. Nine qualified examples still missed do not prove nine desirable trades.

**Additional recovery.** Best Ball Club 2 to 6, DK Metcalf and its own 2029 third for Jared Goff, 504 for 485. Goff and Tank Dell replace Stafford and Metcalf, +6.5358. Metcalf and Cousins replace Goff and Hunter, +1.1548. Weekly means +4.87636 and +1.77196. Both clubs can fill the opened roles, making this an attractive case for review. Giving up Goff still reduces quarterback insurance. This result belongs to the supplementary study only.

**Misses.** Two different 2028 seconds with Devaughn Vele for Goff carry different original owners. Metcalf and Emanuel Wilson for Goff has +4.87636 and +2.51576 per week and a different roster cost. Those cases deserve attention. Several other exchanges involving London, Olave, Young or Mayfield have negative partner averages. In Granite, Dak Prescott, Kayshon Boutte and Club 5's 2029 third for Anthony Richardson and Nico Collins passes at 873 vs 862 with +12.291 and −2.5498 immediately, +7.9633 and −1.6343 weekly. A one-QB partner already able to start Herbert may have little reason to surrender Collins. These are examples where a qualified false negative can still be a sensible football decision. See results/reference.csv and inputs/independent-effects.json.

I also selected the highest-numbered unused owner in each format after design, Clubs 9, 12, 10 and 10. These four separate searches used 690 full evaluations per version. All 20 qualified identities and nine primary rows were preserved. They showed neither additional recovery nor a lost qualified offer. No inference of league-wide recall or an acceptance percentage is warranted.

## Time and resource cost

* Offline replay used an actual 2,147,483,648-byte container cap. Peak 1,265,922,048 bytes across the shared research container. Zero OOM kills. Recorded peak process readings were 373,915,648 before and 373,776,384 after. Prepared evaluation used zero provider calls. No production pressure test, persistent data store or provider fan-out was introduced.
* Summed search time was 1,408.38 vs 720.33 seconds and generation time 13.69 vs 6.28 seconds. The first run overlapped offline enumeration and suffered scheduling contention. These figures do not establish a speedup. Inspect per-search values in results/all-56.csv, including memory after cleanup.
* For the isolated four-run Lawrence check the first complete response took 7.864 vs 8.022 seconds. Candidate generation on that first run took 114 vs 53 ms. Warm median for three runs was 3.432 vs 3.791 seconds. Fourth post-cleanup memory was 131,125,248 vs 131,989,504 bytes. This is a small sample. No claim of steady-state memory behavior. The server returns complete groups. The baseline produced an empty explanation and the candidate produced its first qualifying offer at response completion.
* 60 responsive Chromium runs (20 control, 40 revised), 100 captured views. At each of 320×432, 375×812, 390×844, 430×932 and 1280×900, the local workspace rendered recorded responses or controlled empty, hold and incomplete results. Each run recorded a single explicit Generate, no horizontal overflow and no browser errors. Touch at the smallest size, keyboard elsewhere, exact-pick choice, review and return were included. Local response-interception-to-render medians were 1,418 and 1,480 ms across different case mixes. These measurements include test harness waiting and cannot be added to estimate live click latency. Browser emulation, disposable canonical tests and public deployment checks have separate scopes. No signed-in owner or physical iPhone Safari verification is claimed.

## Next decisions

Keep the hard checks and the bounded budget. Use new independent weeks to assess whether spending fewer slots on repeated price-neighbor families helps obtain the remaining Goff alternatives without losing existing offers. In a separately authorized Phase 6D study, compare QB replacement scarcity across one-QB, Superflex and automatic lineups, test provider evidence for differences in pick timing, and quantify the risk of counting unavailable developmental assets as useful returns. Retain separate Neutral, Custom and lineup views. No league-specific repricing or competitor inference was implemented here.

## All 24 Win Now searches

The left count is build 2355, the right is the candidate. Cheap checks include repeated asset combinations and screening work. The leading result gives the most frequent customer explanation and its count in the revised run. Space can concern either team. A cost objection concerns what the team gives up for the return. These are search limits, not claims that every possible offer failed for this reason. The downloadable win-now-24.csv supplies both full distributions, exact new structures, qualified and optional counts, alternatives, resources, time, memory and next steps per row. Every Win Now row had zero provider requests, zero visible optional offers and zero grouped alternatives. Only Lawrence had a newly qualified recommendation.

### Day Traders

| Search | Cheap checks | Evaluated | New / displaced | Leading result |
|---|---:|---:|---:|---|
| Shop C.J. Stroud | 189724 → 189724 | 240 → 240 | 0 / 0 | Space 121 |
| Acquire Jaxon Smith-Njigba | 76944 → 76944 | 66 → 66 | 0 / 0 | Space 36 |
| Acquire Kenneth Walker III | 76944 → 76944 | 64 → 64 | 0 / 0 | Space 34 |
| Acquire Kenyon Sadiq | 76944 → 76944 | 66 → 66 | 0 / 0 | Space 44 |
| Acquire Trevor Lawrence | 76944 → 76946 | 65 → 66 | 1 / 0 | 1 qualified |
| Recommended | 390804 → 364196 | 180 → 180 | 4 / 4 | Cost vs benefit 161 |

### Granite Gridiron

| Search | Cheap checks | Evaluated | New / displaced | Leading result |
|---|---:|---:|---:|---|
| Shop Bijan Robinson | 231915 → 231915 | 240 → 240 | 0 / 0 | Space 165 |
| Acquire George Pickens | 76981 → 76981 | 79 → 79 | 0 / 0 | Space 60 |
| Acquire D'Andre Swift | 76981 → 76981 | 78 → 78 | 0 / 0 | Space 59 |
| Acquire George Kittle | 76981 → 76981 | 76 → 76 | 0 / 0 | Space 59 |
| Acquire Brock Purdy | 76981 → 76981 | 65 → 65 | 0 / 0 | Space 46 |
| Recommended | 390982 → 377674 | 180 → 180 | 2 / 2 | Cost vs benefit 92 |

### Arkham Asylum

| Search | Cheap checks | Evaluated | New / displaced | Leading result |
|---|---:|---:|---:|---|
| Shop Tee Higgins | 189738 → 189738 | 240 → 240 | 0 / 0 | Space 143 |
| Acquire Malik Nabers | 76981 → 76981 | 79 → 79 | 0 / 0 | Space 55 |
| Acquire Bijan Robinson | 76981 → 76981 | 69 → 69 | 0 / 0 | Space 42 |
| Acquire T.J. Hockenson | 76981 → 76982 | 73 → 74 | 1 / 0 | Space 60 |
| Acquire Patrick Mahomes | 76981 → 76981 | 74 → 74 | 0 / 0 | Space 53 |
| Recommended | 390807 → 350883 | 180 → 180 | 7 / 7 | Cost vs benefit 159 |

### Dynasty Best Ball

| Search | Cheap checks | Evaluated | New / displaced | Leading result |
|---|---:|---:|---:|---|
| Shop Ashton Jeanty | 189738 → 189738 | 240 → 240 | 0 / 0 | Space 120 |
| Acquire Amon-Ra St. Brown | 76963 → 76964 | 70 → 71 | 1 / 0 | Space 38 |
| Acquire Jonah Coleman | 76963 → 76965 | 73 → 75 | 2 / 0 | Space 39 |
| Acquire Tucker Kraft | 76963 → 76963 | 77 → 77 | 0 / 0 | Space 46 |
| Acquire Jordan Love | 76963 → 76963 | 73 → 73 | 0 / 0 | Space 34 |
| Recommended | 390771 → 377465 | 180 → 180 | 2 / 2 | Cost vs benefit 162 |

## Release and independent verification

**Released and verified.** [v1.22.141 / build 2356](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.141) · [production merge](https://github.com/Richarddavis47/dtos/commit/a94b0ba285581e86066149e678aad736f0ddf88a) · [readiness](https://dtos.onrender.com/health/ready)

* Candidate 86fe13f2e0a004ac1d5dea959058ab1fdbbf9efc on feature/2356-candidate-recovery, merged through PR 445 and branch removed. Production squash a94b0ba285581e86066149e678aad736f0ddf88a. The two Git trees are c3c0f7e0612238586fe9db032c4d1d5557ac9d19. The annotated tag object is 69264837591c9472fd2b00f07a2df954853620c5. GitHub release ID 490565124.
* [Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/runs/50689031080) · [Product browser journeys](https://github.com/Richarddavis47/dtos/actions/runs/50689031213) · [Validation tooling](https://github.com/Richarddavis47/dtos/actions/runs/50689031118) · [Linux Asset Market lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/50689031097). All 13 required jobs passed. Canonical ran 5,062 tests locally and 5,062 hosted with the same inventory and all ten gates. Do not sum overlapping runs. Actual 2 GiB kernel peaks were 1,983,598,592 bytes in 6,738.04 seconds locally and 1,611,833,344 bytes in 5,322.24 seconds hosted. Earlier approved peaks were 1,605,918,720 and 1,763,909,632 bytes. Local headroom was about 156 MiB. The higher local peak merits monitoring. These whole-suite readings do not isolate generator memory.
* Product Browser counted 1,110 tests in batches of 833, 38 and 239. Fifteen original job archives passed native verification. Supplemental controls passed 126 preservation tests, 10 fixture isolation tests and four harness tests. Six new generation tests are included in the canonical total. Matched acceptance compared 76 images. 68 were pixel-identical and manual inspection of the eight changed views found only Commissioner visit times and Trade preparation timestamps.
* Regression evidence covers exact asset restoration after Back, failed Balance and incomplete reevaluation, separate counterparty warning and no automatic resubmission. The historical fixture values 480, 475 and 211 against 776 and 390 total 1,166 each with +15.10 and −20.05. The 995 vs 75 Rebuild loss for +0.01 stays rejected. The 400 vs 400 bilateral +4 and +8 control, justified overpayment, concessions, Custom separation, protected assets, closed-window planning, scoring, playoff timing, planner, Home and isolation controls remain in the canonical suite. These are test inputs, not current Market observations.
* 184 publisher tests passed. [Preparation](https://github.com/Richarddavis47/dtos/actions/runs/50705102413) and [publication](https://github.com/Richarddavis47/dtos/actions/runs/50705859471) used publisher 46a9fe7c68ff72f80dd2c6896f91ef038c7ef4fb. Downloaded all 23 immutable attachments and verified size and SHA-256 independently against publication and GitHub metadata. [Release checksums](https://github.com/Richarddavis47/dtos/releases/download/v1.22.141/SHA256SUMS). See validation/release-checksum-receipt.json and the authenticated fixture checks in the original release archives. The prior trials retained in Prior-attempts.zip include exploratory diagnostics and the earlier price-gap assumption. No failed assessment was relabeled as a recommendation.
* Render dep-dck7osgm7kps73af218g went live for the merge. Five pre-merge traffic samples contained one HTTP 200. During the persistent-disk transition the last observed old-build 200 was 01:10:41.901 UTC on December 21, 2026. Readiness gave 502 at 01:10:57.031, 01:11:12.191 and 01:11:27.475. The first observed new-build 200 was 01:11:42.741. These samples bound the observation window. They do not give an exact outage duration or customer impact.
* Production verified all 6 selected frontend files byte-for-byte. Anonymous health, welcome and sign-in passed. Protected anonymous routes returned 401. Read-only welcome checks passed at 320, 375, 390, 430 and 1280. The merged local startup and HTTP route smoke passed. Private production searches, a real iPhone, owner-specific Custom values and private protection lists were not tested. No live owner preferences, lineups, Home reviews or trades were changed.

The evidence folder contains a reproduction guide, input classification, paired decision ledgers, reference results, screenshots, validation receipts and a separate Scout prompt. For line-by-line execution records download [Customer Experience](https://github.com/Richarddavis47/dtos/releases/download/v1.22.141/Customer-Experience.zip) and [hosted Canonical](https://github.com/Richarddavis47/dtos/releases/download/v1.22.141/canonical-original.zip). The evidence commit is a separate GitHub record and must never be confused with the deployed application tree.
