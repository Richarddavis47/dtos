# DTOS Phase 7E • Franchise strategy and quarterback protection

**[v1.22.150](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.150) · build 2365 · 30 December 2026**

**Released and verified on the public service.** DTOS previously treated the uncertainty of a single starter as a reason to ignore a serious loss of quarterback depth. A manager could see a better recommendation simply because a player was marked Questionable. The same proposed sale now earns **Hold your QB** with either status. A credible successor or meaningful compensation can still justify taking a risk.

In the final 102 paired searches, 72 visible choices became 68. The four fewer primary offers came in Win Now. The same 89 searches were empty. That is a targeted change in judgment, with a cost. A safer construction was displaced in a separate panel, and a number of non-QB Rebuild sales remain difficult to defend. The individual reviews describe where I disagree with the app.

**Acceptance boundary.** Disposable authenticated tests and public production checks passed. Readiness returned HTTP 502 during the deployment and recovered. No authorized signed-in production session or physical iPhone was available here. Scout has a [separate acceptance brief](SCOUT_HANDOFF.md).

# When a quarterback sale earns a hold

## The decision for the manager

**Keep the starter in the recorded Goff deal.** Jones plus the exact club 2 third has almost the same Market total. On this roster it offers one modeled start and leaves the seller down about ten points a week. The buyer gains about 26.39 a week. Ask for a quarterback who can credibly start, retain a usable reserve, or negotiate a stronger future return before reconsidering. No pick can fill this week’s starting slot.

The change matters even if every questionable starter plays. A manager can choose to rebuild from a strong position. The return still has to explain how that roster gets competitive again. The correction changes which proposals reach the customer. It leaves Market, personal values, scoring, trade deadlines, roster rules and search budgets intact.

## Two observation dates and one isolated test

The earlier [Phase 7D investigation](https://github.com/Richarddavis47/dtos/tree/0638345af3e3d8f2d2647f16e0b2fb8901451d1f/.task-evidence/phase-7d-2364/production/final) documents the reversal on builds 2363 and 2364. I checked the 57-file prior manifest, linked the earlier source records in history.csv and ran released 2364 and the new source against the retained 04:57 UTC capture. This was an isolated, reopened trading window for Week 12. A later standings snapshot cannot establish a Week 12 playoff berth. The recorded 10–4 record and second place in scoring describe the franchise at observation. The replay has no verified Competitive Window label.

| Observed in the earlier capture | Seller | Partner |
|---|---:|---:|
| Neutral sent | 508 | 497 |
| Immediate change | −18.9514 | +18.9514 |
| Mean weekly change, Weeks 12–18 | −10.0713 | +26.3895 |
| Playoff change, Weeks 15–18 | −22.1718 | +82.8326 |

Jones was worth 267 and the exact 2027 third was 230. The seller recovers 497 / 508, about 97.8%. The draft component exceeds the recorded meaningful capital threshold of 100. The production shortfall exceeds the existing materiality threshold of 7.6252. The seven changes are −18.9514, −11.5180, −17.8580, −4.9964, −1.9992, −8.7562 and −6.4200. Their sum is −70.4992. The last four, counted once each, sum to −22.1718. Weekly files match byte for byte between builds.

In Week 12 McCarthy stays at 40.5228. Goff at 49.2248 gives way to Jones at 30.2734. From Week 13 through 18 the modeled quarterbacks are McCarthy and Herbert. In Week 13 McCarthy contributes 38.1002 to each side of the comparison. Goff at 46.7086 becomes Herbert at 35.1906. Starting the last projected backup spends the insurance. Nothing about changing McCarthy’s label to Active improves that return.

| Only change | Released 2364 | Phase 7E | Sales eligible after correction |
|---|---|---|---|
| McCarthy Questionable | Worth pursuing | Hold your QB | No |
| McCarthy Active | Hold your QB | Hold your QB | No |

### Where the protection failed

1. The projection service resolves availability, then the legal lineup engine constructs a supported plays scenario. The lineup detail service checks source and identity. Depth joins these weekly entries to compatible projections, exclusions and byes. A projected starter and an active reserve have different evidentiary requirements.
2. The old depth object collapsed every uncertain starter into one flag. The depth summary still counted the lost Week 13 backup, while both the franchise exposure loop and the succession loop skipped all seven conditional weeks. This was a disagreement between consumers of a valid comparison.
3. A meaningful capital gain could qualify a Rebuild return with at least 80% of outgoing Market after earlier gates. With no usable succession check, the favorable result survived classification. The general trade policy and targeted acquisition path both depended on the withholding decision. A note about insurance downstream could not reverse the eligibility outcome.
4. The correction attributes uncertainty to actual starters, separates conditional from unverifiable bench evidence and carries that evidence only within the evaluation. Each admitted week is assessed independently. A questionable non-QB keeps the caveat but no longer erases the QB roles. An uncertain incoming QB cannot prove active succession. A later week with a hole still counts when the incoming QB starts earlier.
5. In a multi-QB rebuild with material production loss and no premium first, the decision checks the observed loss of usable options, the quality of the successor against the actual reserve, repeated reliable younger starter evidence and the remaining compensation. A possible reserve gets an explicit if-he-plays comparison. A departing reserve with incomplete evidence cannot create a presumption of sufficient cover. An unchanged unknown bench player is not a demonstrated loss.
6. Withholding updates the live headline, reason and generation flag together. Both normal classification and the targeted path honor it. A softer coverage check can still influence sorting without blocking a proposal. Saved evaluations retain their recorded evidence. New conclusions require a new evaluation. No stored customer record is revised by this release.

The relevant source is in services/trade_depth.py, services/trade_franchise.py, services/trade_strategy_review.py and services/trade_intelligence.py. The unchanged consumers include services/trade_search_policy.py, services/trade_efficiency.py, services/trade_lineup_detail.py, the projection service, decision_depth and the capital and strategy dimension modules in src/core/trade_intelligence. See candidate.patch for the exact changes.

## What uncertainty means

| Observation | Effect on the decision |
|---|---|
| Active, compatible score | May support a legal starting assignment or reserve. A zero or negative score is numeric evidence. Coverage quality still depends on the replacement calculation. |
| Questionable or Doubtful | Retain the supported conditional starting role. Projected reserves may inform a conditional comparison but receive no active insurance credit. |
| Out, IR, PUP, suspension, inactive or retired | Unavailable states take precedence over conflicting conditional flags. An unavailable asset may retain dynasty value. |
| Bye or excluded player | Excluded from usable replacements for the affected week. |
| Missing status, incomplete roster or unsupported projection | Cannot establish active cover. A missing starter can prevent a supported comparison. A missing estimate never contributes guessed points. |
| Stale or incompatible observation | Existing compatibility checks apply. A standalone old timestamp alone does not trigger a new freshness policy. The paired tests demonstrate this limitation. |
| Unsupported legacy conditional flag | No attribution means no confident localized comparison. A saved decision keeps its original scope. |

The decision compares the same retained QB missing in the same week, once on each roster. Let g be the healthy projected gain and d the increase in the optimal-lineup cost of that absence. Relative to holding, the adverse result is g − d. The pre-existing severe exposure rule applies to a positive gain when d − g is at least g, with supported starter and last-backup facts, for an eligible Win Now or Retool context. This is a conditional stress test. It assigns no injury likelihood and deducts no expected points from the normal forecast.

In the retained Young for Smith example the Week 12 gain was 8.974. The cost of an Allen absence rose from 2.6366 to 31.5174, an increase of 28.8808. The adverse comparison is therefore −19.9068. The weekly means still favor both teams by 7.34 and 7.05. Under Win Now and Retool the previous conditional invitation becomes Protect your QB depth. Negotiate another structure if it preserves cover. The original Kupp plus first route costs 510 against Brown plus the same first at 696, with equal buyer improvement of 7.96 in this capture. Keep Brown if the cheaper route is mutually workable. The counterparty still needs a viable QB plan. The Daniels acquisition control remains favorable under Win Now. Neither raw arithmetic nor the counterparty’s preferences are rewritten.

### Paired controls

The two builds ran 35 named conditions in each of one-QB, required two-QB, Superflex and Best Ball with Superflex. These are controlled examples, not 140 independent leagues. All 140 pairs preserve individual Market totals, modeled lineup assignments, weekly changes and completeness between versions. The 45 verdict changes are 15 in each multi-QB format and zero in one-QB. Each changed favorable outcome is withheld on both paths. The detailed CSV records the comparison parent, lineup changes, evidence, original and new eligibility, status, reason and independent assessment.

A–I cover active, each unrelated skill position, four distinct QB roles and combined uncertainty. J–R cover actual absence, missing starter or reserve forecasts, zero, old status, conflicts, a bye and recovery. S removes viable starters. T gives the seller a genuine successor. U provides a first. V is a bilateral improvement. W–AI add negative production, missing status, Doubtful, IR, PUP, suspension, partial evidence, an old Active observation, absent QB evidence and interaction and price controls. T, U and V retain favorable paths. A first permits consideration without guaranteeing approval. In the original Goff replay all three tested first-round variants remain counterparty limited. Four non-first variants now lose eligibility. Different picks with the same terms keep distinct identities.

The tests do not model injury recovery, multiple simultaneous injuries, access to waivers or every possible season. The numeric reserve test protects the distinction between an observed zero and missing evidence. A supported reserve with low utility can still require separate judgment.

# Franchise strategy audit

## Distinguishing roster strength from this season

Competitive Window is a relative roster classification. It requires current, overall and future strength plus depth, youth, draft capital and risk. Missing required inputs produce Unavailable. The engine rounds a championship index of 45% current, 25% overall, 20% starter and 10% depth. The playoff index uses 60% current, 25% overall and 15% depth. The rebuild index uses 35% inverse current, 25% future, 15% youth, 20% capital and 5% inverse risk. These indices are not probabilities. Starter strength defaults to current if missing. Current strength thus can affect the same index twice. The classification separately checks current and overall thresholds of 85 and 80 for Elite Contender, 70 and 65 for Contender, then current of at least 52 for Playoff Team. Current below 25 with future below 35 gives Full Rebuild. Other current scores below 40 give Rebuilding. The remaining range gives Re-tooling. Age, asset value, depth and seasons are related signals. They do not establish championship readiness.

Trade uses that window where available, alongside the weekly optimal lineup, reserve movement, chronological matchup evidence, actual elimination and customer goal. The roster window and the current playoff picture answer different questions. There is no need to force the customer into a different strategy to surface a conflict. The added season note requires a current synchronized season, a complete bounded field of teams, scoring and verified standings, and a matching completed record. It counts strictly higher and lower point totals, preserves ties and presents the record alongside scoring rank when a strong scorer selects Rebuild or a weak scorer selects Win Now. A tie in the number above and below is inconclusive. It does not assert a future playoff result, change the roster window, substitute a goal or infer schedule difficulty.

| Circumstances | Judgment |
|---|---|
| Strong scoring, poor record | Preserve credible starters. Check points against and remaining opponents before treating the record as roster failure. The new note presents the conflict. It does not infer luck. |
| Weak scoring, favorable record | Look for a supported starting upgrade. Do not spend picks solely because of wins. |
| Elite starting lineup, thin bench | A window label can overstate resilience. Check the lineup without the same starter before and after the deal. |
| Aging playoff roster | The present opportunity can justify a premium. A Retool should still show usable succession and the cost in points. |
| Young, pick-rich, limited current production | Keep the goal. Verify pick timing, rookie capacity and likely roles before calling future flexibility current strength. |
| Contender missing the next two firsts | The opportunity may still be real. Compare a cheaper package and name what remains before surrendering the next flexible asset. |
| Eliminated with strong roster | Treat the remaining games separately from the long-term roster assessment. No automatic teardown. |
| High Market total, weak scoring | Compare actual starting slots and replacements. Asset prices cannot supply missing production. |

Points against, strength of schedule, multi-season development and roster age remain context to verify. The change adds no strength-of-schedule correction, new opponent classifier, odds or multi-year production model. A supported lead reversal still favors checking timing. A tentative future matchup can merit waiting even when the app only discloses a concern. The system should not infer who a future playoff opponent will be.

## How goals affect a transaction

Package integrity, roster feasibility, legal assignments, projection coverage, the manager’s strategy and the opposing team’s incentives remain separate. Strategy influences construction and capital trade-offs. A missing goal can leave an analysis unresolved while Market and lineup facts remain usable. The partner does not inherit the customer’s strategy or personal ranking. Depth reporting and the efficiency comparison consume the same weekly lineup evidence, but only the franchise layer can withdraw a previously qualified offer for this risk. A new score or an extra optimizer pass would have duplicated existing work.

- **Win Now.** The capital path requires a material production gain with no losing horizon and a Market return ratio of at least 0.65, subject to the other protections. A justified premium can clear that path. Insurance-only acquisitions have no guaranteed production gain and may be underrepresented. Check the actual entering starter, supported periods and the cost if a retained QB cannot play. The new logic preserves the existing severe-loss test on conditional weeks.
- **Retool.** The corresponding production branch uses 0.85. Meaningful capital gain can support a transaction that preserves current scoring. The balanced optional path permits a nonmaterial cost within 0.85 to 1.15 subject to its horizon and depth checks. The new review explicitly identifies whether a draft gain keeps weekly production level or sacrifices points. Where a material sacrifice conflicts with near-term competition it asks for a starter. Youth alone is insufficient.
- **Rebuild.** The capital rule can accept a production loss. Its highest label additionally requires no losing horizon, no depth loss, verified reserve coverage and no Market shortfall. A competitive roster without a younger supported return can need a better offer, especially for distant compensation. The specific QB hold now uses the evidence even in a conditional lineup. This leaves some non-QB and first-heavy liquidations too optimistic. It does not grant every first the power to resolve an insurance problem.
- **No explicit goal.** Preserve the original analysis requirement for unresolved future-capital choices. Do not treat the observed roster classification as permission to spend or sell.

# Matched application study

A separate common capture at 22:26:52 UTC on 29 December 2026 supplied both builds. The counterfactual kept observed roster and availability evidence and opened an isolated trading window. It is unsuitable as a historical pregame forecast. The four leagues were Day Traders, Granite Gridiron, Arkham Asylum and Dynasty Best Ball. Across 42 teams the capture contains 1,203 roster assignments, 412 matched distinct players, 438 picks, team standings and 15 schedule weeks per league. Two managed Superflex configurations, a managed one-QB league and a Best Ball Superflex league contributed observations. The synthetic required two-QB cases are separate.

This later capture values the Goff package at 507 versus 496. The seller’s immediate, weekly and playoff changes are −18.9514, −9.6819 and −19.4458. The same correction holds. Changes relative to the earlier 508 versus 497 snapshot are input differences. The 2364 historical 102-search file had 13,122 evaluations and 66 visible choices. Use the freshly executed 2364 control below for causal comparisons.

| Study segment | Evaluations | Credible | Primary | Visible | Empty |
|---|---:|---:|---:|---:|---:|
| 102 searches, released | 13,123 | 88 | 46 | 72 | 89 |
| 102 searches, candidate | 13,123 | 84 | 42 | 68 | 89 |
| 54 designated Win Now, released | 7,917 | 50 | 29 | 40 | 46 |
| 54 designated Win Now, candidate | 7,917 | 46 | 25 | 36 | 46 |
| Separate 38, released | 4,927 | 256 | 106 | 181 | 10 |
| Separate 38, candidate | 5,124 | 259 | 105 | 183 | 10 |
| Eight additional, released | 1,531 | 6 | 5 | 6 | 7 |
| Eight additional, candidate | 1,733 | 8 | 4 | 8 | 7 |

The 102 comprise 56 original, 30 additional franchise holdouts, 12 goal controls and four repeats. The designated 54 are a subset. Primary means returned rows. Visible includes the displayed alternatives, with exact identities deduplicated within each displayed group. The study generated 32,063 candidates, evaluated 10,118 distinct packages and went from 55 to 51 visible structures when pick variants are collapsed. The 26 nonprimary choices remained 26. No study choice was an optional endorsement. Warnings are included in advice and do not all veto. The eight controls include a blind perspective, and separate comparisons also check Custom. The three panels overlap in customers and transactions.

### Win Now and changed advice

The 46 empty designated searches contain 6,539 evaluation appearances. They divide into 3,978 strategic rejections, 1,967 missing required evidence and 594 counterparty limitations. None qualified in those searches. No additional empty search resulted from this fix. Missing evidence is an unresolved opportunity cost. A bounded search cannot establish that every potentially useful offer was examined.

Four Win Now packages now lose eligibility. Three involve selling Allen and spending the last 2029 first. A fourth sells Lawrence, Dalton and the 2028 second for Daniels and Likely. In this fourth package the teams exchange equal 1,070 totals, but missing Purdy reverses the gain. The separate Mayer and first control for Daniels still qualifies. The healthy gain is worth considering, but the additional cost of a Burrow absence is larger than twice the supported week’s benefit.

| Return | Weekly change | Stress week | Gain | Extra absence cost | Decision |
|---|---:|---:|---:|---:|---|
| Smith-Njigba | +14.00 | 14 | +14.90 | 31.97 | Hold |
| Williams and Purdy, also sending Ferguson | +9.32 | 12 | +14.06 | 29.15 | Hold |
| Chase | +7.92 | 12 | +13.75 | 28.88 | Hold |
| Daniels and Likely | +7.21 | 14 | +4.10 | 13.03 | Hold |

The other two changes in package selection involve the same Best Ball club. For Nix, Howard plus the 2027 first costs 641 instead of 569 for McKee and the same first. Both produce +6.99 weekly and +24.30 playoff points with a partner cost of 0.96 weekly. The extra 72 retains Week 17 coverage. I would consider that purchase for a contender able to spend the first. In the Mayfield route the displayed choice moves the other way, to McKee plus the 2028 first at 488 against 560 with Howard. The +6.00 weekly and +21.05 playoff points are identical, but the cheaper construction now carries a coverage check. I would negotiate to keep McKee if possible. A Fannin and Mayfield package retains its identity with revised negotiation and insurance advice.

Across all panels 48 customer-facing appearances changed. In the main study six disappeared, two appeared and one changed terms or protection. The separate panel had six removed, eight added and twelve other changes. Extra controls had five removed, seven added and one changed. Independent classifications across these appearances were 25 negotiate, 17 hold, two wait and four pursue. The four pursue judgments concern only two constructions across related searches, including the Howard route for Mayfield that was displaced. See individual-review.csv for the old and current plan where supported and the specific advice. Transient source and evaluation identifiers do not count as football changes.

The extra Retool search exposed a remaining weakness. Several new Young sales add no normal weekly points and still leave thinner cover. In one Brown-plus-third return the opponent’s projected margin moves from a customer lead of 5.40 to a deficit of 0.81. The strategy review identifies the possible reversal, but the opening label is still favorable. My advice is to wait if legal and protect the backup. A favorable label alone is insufficient for this kind of offer. Additional searches reaching existing capacity after a withheld offer account for 197 and 202 extra evaluations on two panels. No budget was raised.

### Rebuild follow-up

The historical 28 appearances came from just five searches and 24 player-and-partner combinations, with about 7.15 points surrendered per week at the median. The final 102-search set contains 32 Rebuild choices. Of these, 31 receive picks and lose weekly points across five searches and 24 player-and-partner combinations. The median sacrifice is 10.60. The fresh count and loss are the same on 2364 and 2365. These are different observations from the earlier study. The numerical resemblance does not demonstrate a trend.

I would hold on 16 of those 31, negotiate 13 and consider two as offered for a deliberate long rebuild. The remaining positive weekly case brings McCarthy and two firsts. Verify McCarthy’s availability before acting. The CSV documents each choice. For example, Likely and later non-first picks do not show a convincing replacement path for Smith-Njigba. Conversely the earlier two-first return for Tate and Coleman sacrifices much less weekly production than the Sadiq alternatives. A draft selection preserves an option. It cannot be credited with a starting job. The concentration of variants, time to first use and retained core matter more than counting picks. Current non-QB liquidation remains the strongest reason to review the recommendation before acting.

### Independent checks and uncertainty

The reference file covers 629 prior, 347 fixed and 630 additional comparisons, 1,606 appearances in all. Eight have a changed assessment, including the Goff control twice. Five move into a protective outcome and three gain conditions. The 14 named historical replays have no build-to-build differences in the recorded measures. The CSV reviews separate missing evidence from rejection and from an unattractive seller proposition. Every common measured package preserves Market, personal totals, production windows, capacity, reserve flags and partner assessment. A separate slot calculation matched 1,599 quotes across the four prepared universes. Three moves per universe displaced 127 values in total. All 773 checked package totals followed the personal ordering. Raw Neutral values stayed separate.

This study measures decisions, not championship success. Correlated variants, current status applied to simulated periods and missing data constrain external validity. Pursue means I would open the negotiation under the stated evidence. Negotiate requires the identified condition, wait requires a timing reason, hold protects the current assets, and insufficient evidence means a necessary fact is absent. None estimates the other manager’s likelihood of accepting.

# Validation, cost and scope

## Application measurements

The frozen study recorded 2,633.57 seconds wall time and 2,630.65 CPU seconds on 2364. The corresponding figures on 2365 were 2,670.74 and 2,667.83. Peak cgroup memory was 476,016,640 and 479,780,864 bytes, respectively. No prepared evaluation requested a provider. This includes other panels running beyond some earlier stopping points. The elapsed difference of about 1.4% on this pair does not establish a general slowdown.

Disposable authenticated Calculator setup took 22.50 and 22.47 ms on the first observation and 19.61 and 19.44 ms on median repeats. A complete Custom evaluation including the workspace took 159.06 and 159.84 ms first and 77.49 and 76.77 ms on repeats. Concurrent two-account reads took 40.07 and 39.59 ms on median repeats. These are small operational samples. See performance-comparison.csv and performance-samples.csv for sizes and process RSS. First observations include the process state at measurement time. They do not simulate a full cold production restart.

## Release requirements

The exact application head in [PR 455](https://github.com/Richarddavis47/dtos/pull/455) was `253c21eb3983e8a269fbb4e168ddf3224cc0bcd0`, tree `4fa0e7cf18ceae5b11b5bf4353783328ddb0fa5b`. Production at the start was [2364](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.149), commit `2b1353386fd683c0f8af6c0d8df4a619c8fcbc17`, tree `30e1ba91c841344e616bc7b23b85ae98b0747c87`. The preceding immutable release and its 23 assets were checked. Its source remains the rollback reference.

| Gate | Result |
|---|---|
| Local canonical | 5,159 tests, ten gates, 8,084.55 s. Kernel peak 1,571,987,456 bytes. |
| [Independent GitHub canonical](https://github.com/Richarddavis47/dtos/actions/runs/52627044746) | 5,159 tests, ten gates, 4,322.90 s. Kernel peak 1,648,955,392 bytes. |
| Isolation | Separate kernels and original evidence. Each enforced 2,147,483,648 bytes, zero swap and two CPUs across the process tree. No OOM event or kill. |
| Repository checks | 13 required jobs passed. 15 original artifacts verified. [Product Browser](https://github.com/Richarddavis47/dtos/actions/runs/52627044653) covered 1,110 tests in its populations of 833, 38 and 239. |
| Additional local controls | 126 focused tests, ten fixture isolation and four harness controls. Metadata admission, unused-memory recovery, resident refresh, capital, history, attribution and source checks passed. |
| Release tooling | 184 publisher tests passed on the final plan. Separate bounded recovery and failed-attempt archives. No location exception. |
| Customer experience | 76 standing comparisons across 18 families and 16 authenticated disposable paired decision captures. The latter recorded one explicit evaluation each, zero overflow and no browser errors. |

Manual comparison with 2364 found 71 identical standing screenshots. Four Commissioner Desk clocks changed and the remaining paint difference was next to Back on My DTOS, without a control or layout change. Against the already reviewed intermediate source, 72 were byte identical and the four clock changes were checked again. The archive includes comparisons and the decision screens. A responsive Chromium result cannot establish iPhone Safari acceptance.

The application changes are confined to trade_depth, trade_franchise, trade_strategy_review and trade_intelligence in services, app_metadata.py, CHANGELOG.md, RELEASE_NOTES.md, and the beginner browser, Market history coverage and new QB succession tests. See candidate-changed-paths.txt and candidate.patch in the evidence archive. The release branch carries only the isolated publisher and its plan. The feature does not change the validation policy, production infrastructure, design system, availability feed or customer storage.

## Failures and corrections

- The first implementation allowed a reserve with missing evidence to escape the departing-player check. The final comparison distinguishes a disappearing option from a retained unknown. The permanent controls include both.
- The first full local browser failure observed zero matching cards when three were expected. Isolated repetition did not establish a fix. A hosted history fixture also depended on the real receipt clock after its simulated cutoff. The test now pins disposable timestamps, checks pre-receipt exclusion and retains the existing day boundaries. The browser waits for the submitted page.
- A superseded source timed out locally at the unchanged 9,000-second watchdog after 4,796 completions with no OOM. A further local run failed after Back with zero cards where one was required despite HTTP 200. I stopped that run. The final test waits for the exact restored location and visible result before counting cards. Original cardinality checks remain. Execution scheduling preserved the two-CPU quota. Both final full runs started anew.
- The first release archive plan exceeded the unchanged aggregate transport test by 15,330,037 bytes. I stored only byte-identical repeated PNGs once across the immutable attachments. The failed runs keep their original outcomes, logs, metrics and source association. Reconstruction checked all 925 watchdog manifest entries and all 404 files from the interrupted run, including 476 and 222 shared images respectively. Restore scripts and byte indexes travel with the failed evidence. No earlier test result contributed to a pass.

# Publication and production

The [merged source](https://github.com/Richarddavis47/dtos/commit/e8004ee34ba31d4e68907701f19d93c2da5a8a2c) is `e8004ee34ba31d4e68907701f19d93c2da5a8a2c`. Its tree `4fa0e7cf18ceae5b11b5bf4353783328ddb0fa5b` matches the tested head. Local main, remote main, PR 455 and the annotated release tag agree. The previous immutable build, 2364, remains available. The feature branch was removed after synchronization. Application code contains no publisher exception.

[Preparation 52652166129](https://github.com/Richarddavis47/dtos/actions/runs/52652166129) and [publication 52654165550](https://github.com/Richarddavis47/dtos/actions/runs/52654165550) used isolated publisher `6728c950e4abe4095614f0145de4072a369ef35b`. Both recorded the authorized owner identity. The preparation certificate verified the candidate, tree and draft. I downloaded and verified all 23 draft assets before the protected squash merge at 2026-12-30T01:23:54Z. The immutable release ID is 503256257, published at 2026-12-30T01:27:56Z. A new readback verified all 23 files, totaling 517,847,061 bytes, against both certificates and the release checksums.

**Interruption observed.** Render deployment `dep-dcq5qatbedkc73f3heqg` started at 01:23:55.994 UTC and was marked live at 01:25:21.035 UTC on 30 December. The previous ten minutes of available request and request-completion logs showed no traffic. That cannot rule out active users. The last sampled success on 2364 was at 01:24:11.846. Four readiness checks returned 502 between 01:24:26.991 and 01:25:12.425. A 200 response named 2365 and the expected commit at 01:25:27.550. These observations span about 45 seconds from the first to last sampled failure. The interval between successful probes was about 76 seconds. The exact outage duration and number of affected customers are unknown.

Liveness and readiness returned 200 after recovery. Four JavaScript assets and two stylesheets matched validated bytes. Three signed-out private pages redirected to sign-in and two private APIs returned 401. Public Chromium checked welcome and three demos per width at 320×432, 375×667, 390×844, 430×932 and 1280×900 without horizontal overflow. These observations do not establish an authenticated Day Traders result.

From 2026-12-30T01:25:21.03478Z to 2026-12-30T01:28:24Z, Render reported 0 matching error or fatal application logs, 0 traceback matches, 0 matching 5xx request logs and 0 detected 5xx in 57 sampled application request completions. Those checks start at the live transition. They exclude the independently observed earlier gateway failures. No production trade discovery or customer writes were performed.

# Requirement assessment and remaining decisions

| Phase 7E request | Result and basis |
|---|---|
| 1. Baseline and readiness | Pass. Standard local and hosted process, predecessor and source-bound evidence checked. |
| 2. Customer decision | Pass for the targeted decision. The manager retains their goal and gets a different recommendation when protection fails. |
| 3. Conditional QB protection | Pass. Isolated Goff pair reproduced and corrected on both recommendation paths. |
| 4. Uncertainty | Partial. Position, role, availability, bye, missing and adverse cases distinguished. Source age alone cannot certify current availability. |
| 5. Regression matrix | Pass. A–V plus additional paired controls across four configurations. |
| 6. Strategy audit | Pass. Source, consumers, common evidence and divergent decisions documented. |
| 7. Competitive window | Partial. Conflicts in record and scoring are surfaced. Schedule difficulty and future roster quality remain unquantified. |
| 8. Customer authority | Pass. An unusual goal remains selected. The explanation identifies a supported trade-off. |
| 9. Win Now | Partial. Serious conditional losses now affect eligibility. Insurance-only purchases and timing remain imperfect. |
| 10. Retool | Partial. Capital versus present production is explicit. The extra panel exposed a timing conflict on an otherwise favorable opening. |
| 11. Rebuild | Partial. The QB protection is materially stronger. Review of other sales still found unsupported paths back to production. |

**Priorities for the next product review.** First, require a clearer path to replacing foundational non-QB production when a return consists mostly of picks. Compare compensation year, usable roster slots and retained producers. Second, reconcile timing language and favorable opening labels for the next direct matchup. Third, distinguish a verified insurance upgrade from a player who simply fails to enter the normal lineup. Fourth, improve status freshness attribution and independently test a wider set of franchises before generalizing this sample. No additional phase is implemented here.

**How to use the files.** Start with paired-availability.csv, goff-2364.csv and goff-2365.csv for the defect. Use 102-searches.csv and 54-win-now.csv for the main counts. The latter is a subset. Keep 38-search-panel.csv and additional-searches.csv separate. Use individual-review.csv and rebuild-review.csv for the decisions. The longer archive adds raw paired observations, methods, execution records and failure evidence. The immutable release contains original validation archives. SHA256SUMS covers the downloadable files. Only synthetic or sanitized research evidence should be shared.
