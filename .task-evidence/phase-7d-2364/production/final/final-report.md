# DTOS Phase 7D | What a fair trade price can tell you

## Executive verdict

**Keep the quoted asset prices. Make the limits of the total visible.** The strongest case for a change is the way a multi-piece offer can look even while leaving the other manager with no replacement for their best starter. The evidence also shows real compression between high and lower prices. It does not establish the right additional charge for an elite player.

On the 29 December 2026 capture, Drake London (554) and a projected middle 2027 second (321) total **875** against Jaxon Smith-Njigba (915). A difference of 40, or 4.37% of the larger total, falls inside the raw Even band. London is 361 below JSN. The second contributes its entire price, yet supplies no starting receiver. In the controlled Superflex exchange the buyer improved, the seller lost substantial projected points and the package did not qualify. I would negotiate for useful production or hold JSN. No evidence establishes that a first is always necessary or sufficient.

[PR 454](https://github.com/Richarddavis47/dtos/pull/454) adds a short, expandable price breakdown to the current Calculator, clarifies the effect of package checks, centers the labeled blue Even range between red and green, and scopes the personal-price notice to the active team. It changes no player, pick, package price, recommendation threshold, strategic policy or search budget. This is a customer comprehension correction. A higher offer count was never a goal.

## Source boundaries and prior work

The released comparator was [v1.22.148](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.148), build 2363, PR 453. Main, live readiness, Render deployment dep-dcpika95efls738bmdq0 and immutable release 501813019 agreed on e0c0ea05f0a61bf0daea206ba6f9ca84f811266a, tree 1cb84ae4196cd27cf8864b08e2f110bf20b039b8. The exact candidate is [fc168734](https://github.com/Richarddavis47/dtos/tree/fc168734337c791353f44e075e08b61451758593), tree 30e1ba91c841344e616bc7b23b85ae98b0747c87. The six changed files cover release notes, changelog, app metadata, workspace script and CSS, and the new regression module. The evidence includes the patch and app identity. The publisher travels on a separate protected path.

The original intelligence review identified the distinction between evaluation, discovery and negotiated deals. Phases 6A–6C.2 supplied the qualification and search controls, 6D and 6D.1 replacement and incomplete-depth protections, 6E strategic context, 6F independent assessments, 7A franchise safeguards and 7B package efficiency and recorded advice. [7C](https://github.com/Richarddavis47/dtos/tree/cfc037b88bf2e86035592a9422bb7315416ffbf4/.task-evidence/phase-7c-2362/production/final) and [7C.1](https://github.com/Richarddavis47/dtos/tree/dd1e6b48b746c1dc657f77f162ba9565e769a7ca/.task-evidence/phase-7c1-2363/production/final) supply the discovery and Custom controls. Both 2363 handoffs and its evidence archive were recovered. The rejected longer search stayed out. The only visual alignment with the 8A planning evidence is the requested Market bar. Earlier studies inform case selection, never contemporaneous quotes.

# Pre-change valuation audit

Baseline [e0c0ea05](https://github.com/Richarddavis47/dtos/tree/e0c0ea05f0a61bf0daea206ba6f9ca84f811266a), tree 1cb84ae4196cd27cf8864b08e2f110bf20b039b8. Completed before source edits on 29 December 2026 UTC.

## Price formation

- src/core/data_platform/provider_activation.py prepares public dynasty feeds. The primary reference is 12 teams, two-QB proxy, full PPR. A manager’s starting positions, private rankings and player projections never redefine that unit. Player mapping requires compatible identity. Unmatched or conflicting observations must stay unresolved.
- src/core/valuation/config.py and normalization.py use 0–12,000 FantasyCalc and 0–10,000 DynastyProcess. For a prepared source population of at least ten, use p = (count below + half tied) / n and round 1000 × (0.70 × bounded linear ratio + 0.30 × p). Smaller populations use the linear ratio. Bound to 0–1000. Python integer rounding ties to even. Identical source values can tie. A change in the provider population can move a price even with raw value held constant. Generation and population checks protect retained normalization. A quote at the top of the DP scale can saturate. Source confidence × reliability (0.90 or 0.82) × freshness determines weight. consensus.py requires positive usable weight, one vote per underlying evidence family and compatible keys. Incompatible sources fall back to the primary or no price. A compatible weighted mean rounds once. Do not count provider agreement as independent validation.
- src/core/data_platform/pick_quotes.py parses year and round, exact slot, band and generic round separately. FantasyCalc IDs must agree. Receipt and effective time must pass age (48 hours by default) and future checks. A compatible specific quote precedes generic fallback, then source priority and verified normalization matter. A current-owner change does not change the original franchise. src/core/intelligence/pick_context.py estimates ranges from the original team. It cannot guarantee a slot. Exact quote, estimated tier and generic round are different levels of evidence. The legacy rookie multiplier table does not further discount these normalized quotes.
- A current price belongs to its publication. Older evaluations use retained facts. services/personal_rankings.py and personal_order.py preserve the customer's saved positions, explicit moves and compatible additions. services/trade_intelligence.py re-evaluates customer preferences separately, restores canonical evidence, partner strategy, plausibility and package context, and keeps the personal unit and revision distinct. Missing evidence can affect an individual asset without invalidating unrelated ones.

## Package and recommendation

- market_balance.py under src/core/trade_intelligence sums finite nonnegative individual prices through decimal strings. A partial subtotal does not establish a total. Difference is received less sent. Ratio is unavailable when sent is zero. Ownership and duplicate checks belong to the proposal boundary. static/js/trade_workspace.js compares exact decimal units with an inclusive 5% of the larger total. 922 vs 897 is 25/922 = 2.71%, inside that band. The UI makes no statement about acceptance. The wider first-pass bilateral interval of 0.80–1.25 and optional 0.92–1.12 branch in bilateral.py serve separate purposes. Neither defines the gauge.
- Engine path matters. src/core/valuation/packages.py has a legacy decreasing multiplier max(0.45,1−0.08i), applied in descending order with secondary prices below 300 multiplied again by 0.65. A legacy floor uses 0.72 and a 1.12 extra QB factor. Crossing 299 to 300 would produce a large discontinuity. services/trade_intelligence.py routes live Calculator to evaluate_bilateral, targets to construction_only, Recommended to services/recommended_trade_search.py and Balance to its own raw-price objective. Do not apply the legacy discount to this calculation.
- package_quality.py flags a major player gap when the outgoing top player reaches 750 (600 for a top QB when an extra QB can start) and the incoming player benchmark is below 85% (QB-only in that scarce case). These are policy cutoffs. Ties for outgoing lead break on asset ID. The check does not measure the price of a guaranteed deal. It examines capacity, distinct roles, supported depth including Best Ball, meaningful production, rebuilding compensation and a possible ≥5% Market surplus plus meaningful draft gain. An unknown counterparty direction with material loss needs concrete support. Raw totals never receive an additional charge. Presence of an extra pick cannot alone establish a credible recommendation.
- strategy_dimensions.py separates severe loss below 0.50, Win Now and other support branches (including 0.65 and 0.85), production evidence, capacity, reserve effects, competitive conflicts, franchise and partner checks. A weekly materiality test uses max(1,3% of baseline). A participant may benefit even with an obstacle on the other side. Projections, roster legality and capital should not be priced twice. A search result also has to survive generation, qualification, ranking, grouping and budget controls.
- Observed test on the frozen Day Traders format with a simulated open window, London plus exact 2027 second from club 2 (late estimate) for JSN. 554 + 291 vs 915. Buyer Worth Pursuing, seller LIMITED with loss, generated eligibility false. The price gap cannot be read as permission to send. A raw display needs to say who receives the highest-priced asset, how much the other pieces add and what the gauge omits. The existing evaluated heading “Package adjustment” can imply a numerical change. The general Custom warning is keyed to account-wide partial evidence even with full coverage on the active roster.

## Decision before code

The 398 historical observations contain 170 usable paired pre-trade DP proxy totals including 102 uneven transactions. For 28 later uneven cases the unadjusted mean absolute log ratio was 0.821. Discounting the larger side by 5% gave 0.843 and by 10% gave 0.872. Discounting secondary pieces by 20% gave 0.864. Neither this proxy exercise nor the unmatched owner snapshot supports a new exchange rate or a universal cliff. Retain prices, strategy, eligibility, discovery and historical records. Address the distinction between individual sums and strategic package checks, missing-price scope and accessibility of the centered band. Protect with regression coverage and a matched replay.

## Reading the decision thresholds

The archived numerical source index links constants to their exact enclosing functions. It includes ordinary numeric literals as well as policy values. The key difference is when each test runs.

- The provisional view in bilateral.py treats a package with at least three incoming pieces, best return below 60% of the outgoing centerpiece and at most one piece worth at least the larger of 20 or 35% of that centerpiece as poor. Three extra spots can raise a capacity question. The preliminary extra-QB check uses an outgoing QB at least 650, replacement below 85% and total below 115% of that QB. Provisional reasons include a lineup change above 0.25, 5% price upside, at least 250 incoming pick value with a pick increase, or a liquidity gain of 25. Neither a reason nor the preliminary fairness category is the final recommendation.
- Detailed evidence replaces preliminary package labels on the supported path. The production test, availability, coverage, slot pressure, partner direction and major player gap are separate. The capital test requires the net pick movement to reach the larger of 100 points and 10% of outgoing price for a meaningful change. Missing ownership, year, round, original team or price invalidates capital evidence. There is no separate forecast of rookie points.
- For complete supported capital changes, the strategic return floors are 0.65 for Win Now production, 0.85 for Retool production or capital, and 0.80 for Rebuild compensation. A separate Retool option can use 0.85–1.15 without material loss, positive horizon changes or lost depth. Other conditions still apply. The below-half severe-loss rule protects both pick and player-only paths. For players alone, a material gain with complete reserves and no production or depth loss can support a premium. A full comparison with price cost and no material improvement can be unfavorable. Missing evidence may leave the decision open.
- At reconciliation, legality, package blocks, strong or plausible partner terms, an affirmative recommendation and confidence above Limited are distinct requirements for generated eligibility. Franchise protection, timing and subsequent selection still matter. A fair range is neither an acceptance estimate nor permission to trade.

Take 95 for 100. The bar is Even. At 94.99 it crosses the visual boundary while both ratios remain in the provisional bilateral range. On the other end, 800 for 1,000 is at a boundary in that provisional test and well outside the gauge. Raw price differences may be affordable to a contender and still leave their opponent with no reason to agree. The thresholds are implemented policy. This study did not independently calibrate any of them as an optimal negotiating limit.

# Evidence outside the Calculator

## Sources and format compatibility

The dated price study uses the 29 December 2026 UTC research capture. See source-provenance.csv for retrieval details, archive revisions and digests. We used existing authorized public reads for analysis, created no runtime integration and redistributed no full provider database. Access to a public page or API does not imply a general right to republish it.

| Evidence | What it measures | Limits |
|---|---|---|
| [FantasyCalc](https://fantasycalc.com/about) | Modeled values informed by actual trades. Public current dynasty responses for twelve format combinations. | Direct input to DTOS. The current price is not an observed closing price. Some Sleeper transactions may overlap. |
| [DynastyProcess](https://dynastyprocess.com/values/) and [public archives](https://github.com/dynastyprocess/data) | FantasyPros expert-consensus based model, with separate one- and two-QB columns, historical revisions and ID crosswalk. | Also used within DTOS. Project GPL terms do not establish independent rights to upstream data. Price files are sensitivity evidence. |
| [KeepTradeCut](https://keeptradecut.com/frequently-asked-questions) | Rankings, crowdsourced decisions and real-trade evidence. Its published reference assumptions include 12 teams and half PPR. | No dated, compatible adjusted result for this offer was verified. No automated calculator collection or reuse right was assumed. |
| [Sleeper](https://docs.sleeper.com/) | Authorized league history, actual completed transactions, current rosters and context. | Four linked histories are a convenience sample. A trade is an agreement under unknown incentives. Submitted and declined terms are unobserved. |
| Owner and independent review | Historical 922 versus 897 report, original controls and signed-in acceptance of 2363. | No contemporaneous provider generation, exact pick, account replay or matching KTC adjustment was available for the original example. |

The open Market reference uses a fixed 12-team, two-QB, full-PPR proxy. Compare within a source before crossing scales. In format-sensitivity.csv the 421 common FC entries shift a median 47 native units when switching to 12-team one-QB at full PPR. The median QB shift is 652 and the biggest is 4,590 for Allen. At two QBs, switching to ten teams at full PPR moves the median 8 and the QB median 44. Changing from full to half PPR at 12 teams and two QBs moves the median 3. The direction and size vary by asset. A Superflex slot does not force a second quarterback into a lineup. Best Ball, tight-end bonuses, taxi, scoring, bench depth and local trading culture remain imperfectly represented by the price reference. Use actual lineup and replacement effects to judge fit. Publishing a league-specific price scale in place of the universal reference would require a separate product decision.

The four application fixtures use Day Traders (ten, Superflex, TE bonus, 15 bench), Granite Gridiron (twelve, one QB, K and DEF, 10 bench), Arkham Asylum (ten, Superflex, TE bonus, 12 bench) and Dynasty Best Ball (ten, Superflex, TE bonus, 19 bench). Indices 0–3 follow that order. See capture-coverage.csv for the census. Trading was simulated open offline. Current availability, schedules and projections support comparisons on a common state. They cannot establish what was known before a past kickoff.

## Completed transactions

We followed the four league lineages over 15 accessible league seasons, weeks 0–18. One predecessor returned 404. After deduplicating transaction IDs, **398** completed rows remained. We retain repeated package patterns separately, flagging three repeat occurrences. Teams, players and negotiating partners recur, so the rows are correlated. There were 88 one-for-one, 103 one-for-two, 43 one-for-three, ten one-for-four, 36 two-for-two and 32 two-for-three structures. The mixed group contained 207 transactions, players against picks 116, player only 45 and picks only 30. Forty-seven rows contained quarterbacks on both sides. That fact alone cannot establish a tier-down. Some non-comparable rows are included in the inventory.

For each transaction we used the last available archived publication preceding the earlier of creation and status update. The archive contains dated revisions, not a guarantee of the exact quote available to a manager. Player name and position yielded 170 complete bilateral proxy comparisons, 210 missing quotes, 11 with budget consideration, five empty and two multilateral exclusions. The separate ID analysis links unique Sleeper and FantasyPros IDs to a unique quote per asset, checks the observation date and prices draft rounds generically by year. It supplies **194** complete positive comparisons, 112 uneven. A later crosswalk reconciles identities only. The values are historical. Do not add the two samples. The exact pick's originating club is preserved in the inventory, but the historical quote is a round proxy. Unknown draft slots, draft-room timing, injuries at the time, availability and championship leverage remain unknown. Two historical JSN trades did not establish a direct JSN/London comparison.

The price test measures distance from equal totals as the mean absolute natural log of the ratio of side totals. It is symmetric under reversal. This measures balance of observed agreements under a model, **not predictive accuracy**. Files completed-trades.csv, trade-inputs.csv, trade-models.csv, archive-sensitivity.csv and archive-models.csv separate identity methods, source units and model variants. Pair components in trade-inputs by case number, with smaller sides first. Neither model recreates historical DTOS publications.

## What the evidence supports

In the first pass on native DP units, the 28 later uneven deals gave 0.821 residual with raw sums. Multiplying the more numerous side by 0.95 gave 0.843, by 0.90 gave 0.872, and shaving 20% off secondary assets gave 0.864. The median ratio of the larger package to the smaller one was only 0.697. Discounts made average agreement worse.

Then we isolated **scale sensitivity**. On the ID panel we constructed a DP-only proxy of the bounded linear and player-rank formula using the archive population with eligible IDs. We used 2021–24 for exploration and 2025–26 as a chronological comparison. This is a retrospective check with a small later panel, not a preregistered trial. At 30% rank weight over 47 later observations, the residual was 0.421 versus 0.441 at 10%, 0.451 at 50% and 0.999 on the rounded linear scale (46 observations, one zero excluded). For the 30 later uneven observations alone the 10% blend did better at 0.327 versus 0.417 at 30%. Here the median more-pieces ratio was **1.419**. A 10% count penalty on this transformed scale brought residual down to 0.327. That reversal is why choosing a package correction based on one scale is hazardous.

A flat count penalty has a structural defect. Starting from a one-for-one at 100, adding a positive piece worth one makes that side worth only 90.9 with a 10% unequal-count charge. A smoother alternative is the power norm, raising each price to p, summing and taking the p-th root. It preserves order, positivity, reversal and singletons. At p = 2 the 82 earlier uneven cases improved from 0.417 to 0.197, and the 30 later ones from 0.417 to 0.191. Twenty-five later cases moved closer to equality, five farther away. Only eight were inside 5%. See concentration-study.csv for the whole grid. The earlier high-price group was closest around p = 1.3 on this grid. There were just two later high-price cases. Two pieces of 450 each become 636 at p = 2, even if both fill major starting holes. Also, splitting or repackaging changes the norm. A manager could receive inconsistent exchange quotes across bundled and separate offers. This model is worth continued **offline** testing on matched contemporaneous DTOS prices. It is unsafe to treat its best retrospective fit as a market clearing premium.

## Tiers, draft capital and adversarial tests

The leading normalized FC prices in tier-density.csv are 946, 915, 863, 834, 789, 758, 751 and 740. Adjacent gaps vary sharply, from seven to 52 across these leaders. There is no stable universal rank cutoff. A raw value already reflects some scarcity. The linear-plus-rank transform compresses the top relative to middle prices. Every added piece contributes its own rank component. For example, the 2027 mid second receives 110 linear points and 211 from rank rounding. That alone explains why a raw sum can close the apparent gap much sooner than a native provider comparison. Charging once again for scarcity, for player count and for cutting a player would risk counting the same difficulty three times.

| 2027 quote | Early | Middle | Late | Generic | 2028 generic | 2029 generic |
|---|---:|---:|---:|---:|---:|---:|
| First | 589 | 456 | 403 | 418 | 375 | 337 |
| Second | 360 | 321 | 291 | 307 | 289 | 267 |
| Third | 263 | 230 | 211 | 222 | 208 | 200 |
| Fourth | 197 | 187 | 178 | 185 | 184 | 182 |

Five generic 2027 fourths would sum to 925 versus 915 for JSN. This arithmetic stress case establishes no ownership, usable roster space, supported partner incentive or acceptance. Four later picks can be meaningful for a rebuilding team. The 438 exact selections in draft-values.csv retain their identities and projected bands when supported. No forecast becomes a slot guarantee. A 12-team second covers a different set of actual selections than a ten-team second. The current estimates do not price every such difference. Unsupported later rounds have no manufactured floor. Future selections carry no current production. At rollover the season, original team, owner, availability and quote generation must still agree.

Across seven randomly sampled shapes, 1,500 each, order and positive-addition checks had zero errors. Comparing the single-source native totals and normalized sums gave **504 direction reversals** and 743 changes in the three-way raw classification. These are diagnostics on a sampled price population, not real proposals or a defect rate in recommendations. Raw totals telescope over a closed sequence at a fixed generation. Adding an asset with nonnegative value cannot reduce them. Rounding can make distinct inputs tie. The same 5% test permits a gap of 5 at 100 and 50 at 1,000. The side of the cutoff is exact even when the displayed percentage rounds. Strategic outcomes may change discontinuously when a starter disappears, a reserve is lost, or a policy boundary is crossed. A legal package and valid prices are prerequisites. Unverified values never supply free production.

## JSN and London in the actual evaluator

The original 922 versus 897 would favor the London package by 25, or 2.71%. That historical observation and the fresh example land in the same Even range despite opposite signs. The raw KTC comparison was reported, and no independent adjusted KTC result is available. The new comparison uses different dated inputs.

JSN's FC input of 10,568 contributes 616.47 linear and 298.87 rank points, rounding to 915. London at 4,753 contributes 277.26 and 276.95, rounding to 554. A mid second at 1,882 contributes 109.78 and 210.83, rounding to 321. On a purely linear scale the shortfall is 3,933 in the native source, about 37.2% of JSN. In the app it shrinks to 4.37%. Non-additive normalization across individual pieces explains the difference. The contemporaneous DP two-QB model still has JSN ahead by 2,838 in its own units and the one-QB model by 2,748. These models are not votes. Across all twelve FC format combinations, the same native gap ranges from 3,722 to 3,946.

The table shows the Superflex buyer sending London plus the listed piece. Positive gaps favor the side receiving JSN. The external columns are native units, never denominated in DTOS points. The three rounds of early, middle and late selections here use **counterfactual ownership** from actual priced selections. No slot is guaranteed.

| Extra in 2027 unless stated | Sent | Gap | Raw bar for buyer | FC gap | DP two-QB gap |
|---|---:|---:|---|---:|---:|
| None | 554 | 361 | Receive more | 5815 | 3183 |
| Early first | 1143 | −228 | Give more | 561 | −1936 |
| Middle first | 1010 | −95 | Give more | 2356 | 737 |
| Late first | 957 | −42 | Even | 3100 | 1963 |
| Early second | 914 | 1 | Even | 3592 | 2548 |
| Middle second | 875 | 40 | Even | 3933 | 2838 |
| Late second | 845 | 70 | Receive more | 4229 | 2988 |
| Early third | 817 | 98 | Receive more | 4455 | 3068 |
| Middle third | 784 | 131 | Receive more | 4631 | 3112 |
| Late third | 765 | 150 | Receive more | 4767 | 3138 |
| Late fourth | 732 | 183 | Receive more | 5035 | 3167 |
| Late second and late third | 1056 | −141 | Give more | 3181 | 2943 |
| J.J. McCarthy | 907 | 8 | Even | 3662 | 2245 |

Raw total plus numeric adjustment equals raw total in every row. The separate seller assessment is Limited. The buyer's favorable Win Now verdict and a bilateral recommendation answer different questions. With London and a pick the buyer gained 14.472 in the immediate window, 9.1594 per week and 31.325 over the playoffs. The seller lost 18.086 immediately and 34.846 in the playoff window. A bigger pick increases long-run compensation without repairing this season. The more useful next offer would address the missing production or wait for a verified change of objective. If I owned JSN on this evidence I would hold. A buyer should avoid adding a first just to make the bar turn the other way.

Of 32 detailed comparisons across the two leagues with distinct owners, nine fell in the raw Even band. No proposal qualified. The one-QB buyer lacked a full immediate comparison. The two other roster sets did not supply a distinct buyer and seller. JSN-London.csv identifies each original pick club and simulated transfer separately. The only transfer is in an isolated copy with refreshed projection bindings. No league changes occurred.

## Other players, controls and counterexamples

The additional 112 bilateral comparisons include 16 named players across four formats and 48 seeded selections (729347). The partner supplies the nearest priced positive player at another position on another team. These are difficult, sometimes repeated comparisons. This screens the assumption that similar prices imply similar desirability. It does not estimate the prevalence of good deals in discovery. See named-prices.csv and elite-and-blind.csv. Seven customer verdicts were favorable, 23 unfavorable, eight Reject and 74 had no complete customer conclusion. None qualified as a generated offer. Preserve the unassessed category.

- **Hold** Jameson Williams for Bo Nix in the first fixture. Sending 457 for 452 looks even while immediate production falls 8.28. An additional quarterback is only valuable in that lineup if he plays.
- **Negotiate specific terms** for the Maye and Jefferson exchange. The buyer improves 12.857 now and 27.572 in the playoffs, while the seller gives up 8.512 and 28.254 respectively. Price parity does not answer who replaces Jefferson.
- **Hold** on the one-QB Williams for Chase route as proposed to the seller. It gives the buyer almost 30 playoff points at a seller cost above 39. A QB-centered offer needs a real opening at QB.
- **Insufficient evidence** on Prescott for London in that league. The buyer's postseason gain cannot establish the partner's immediate change.
- **Negotiate specific terms** on Allen for Chase in Arkham. Both teams improve in the immediate calculation, yet the partner loses more than 21 in the playoffs. The same price pair in a different lineup did not have the same recommendation.

No one should infer that all elite exchanges fail. The existing credible bilateral, succession and supported overpayment controls test the opposite. Every production change in this release stays downstream of those decisions.

### Can a pile of picks buy a cornerstone?

I ran 28 additional bilateral tests per build in a disposable Superflex copy. I reassigned real pick identities only inside the copy, reconciled the ledger and rebuilt the compatible projections. The buyer offered one through six fourths, one through five thirds, or one through three firsts. I repeated each offer with London. All identities, prices, legality and football results agreed between versions. Four offers fell in the raw Even band.

| Send for JSN at 915 | Raw points | Buyer gap | My judgment |
|---|---:|---:|---|
| Five distinct fourths | 926 | −11 | Hold JSN. Five roster decisions and no supported immediate replacement. |
| Four distinct thirds | 901 | +14 | Hold JSN. The arithmetic cannot establish a path back to a starting WR. |
| Two projected middle firsts | 912 | +3 | Negotiate specific terms if the seller is actually rebuilding. For a contender seek production. |
| London and two fourths | 919 | −4 | Negotiate a useful second piece. The buyer has a good reason to ask. The seller still has a large lineup loss. |

All four were legal in this copy. None of the 28 qualified. The solver gave the partner a limited assessment. For picks alone it left the buyer verdict unset. With London and two fourths it favored the buyer, while London plus three firsts was rejected. The final pick count does not establish that a different rebuilding seller would reach the same conclusion. A pair of firsts offers considerably more future choice than later picks, a distinction the simple total misses. The test took 25.57 and 25.80 seconds respectively with peak cgroup memory below 158 MB. See accumulation.csv and accumulation-kernels.json.

# Matched decision audit

[Research workflow 52453688413](https://github.com/Richarddavis47/dtos/actions/runs/52453688413) verified both checkout commits and trees. Its 05:06:40 UTC freeze used 20 requests and had 412 matched players across 1,203 roster entries, 438 picks, 42 clubs, standings for all and 15 matchup weeks. DP matched 368 players and FC 355. Research-only timings include two concurrent containers, each limited to two CPUs, 2 GiB and zero swap. Each replay used identical inputs without provider requests. The independent market matrix used a separate 04:57:08 UTC freeze. Both have matching player and exact ownership inputs. Market and some weekly records have different digests. All paired comparisons stay within the same freeze.

A primary means a returned top-level offer. Choices include distinct exact nested options within each group. Multiple structures, repeated searches, different origins and identically priced variants are not independent wins. A coarse structure keeps sides and player identities but drops draft IDs. Search occurrences, package identities, technical eligibility and manual judgments are different units.

| Per build | 102 panel | Designated Win Now | Separate 38 | Blind and personal |
|---|---:|---:|---:|---:|
| Searches | 102 | 54 | 38 | 8 |
| Constructed | 32,229 | 19,872 | 9,641 | 4,147 |
| Full assessments | 13,122 | 7,907 | 4,941 | 1,730 |
| Distinct exact packages | 10,107 | 7,842 | 4,334 | 1,560 |
| Credible assessments | 87 | 48 | 249 | 19 |
| Primaries | 41 | 26 | 110 | 5 |
| Renderable choices | 66 | 36 | 174 | 12 |
| Player structures | 51 | 27 | 138 | 10 |
| Empty | 87 | 44 | 8 | 7 |

The 54 are a subset of the 102. Across all 148 searches there were **zero changed decision records**. Each build performed 19,793 evaluations across those panels. No added, downgraded, displaced or reclassified offers, changed negotiation alternatives or price changes came from this patch. The header-only added-displaced.csv is intentional. The 102 contain 7,921 strategic rejections, 3,177 missing-evidence results, 1,821 partner limits, no hard-invalid and no optional assessments. The 25 additional visible variants behind 41 primary results are not optional assessments. Requests, stages, returned groups, exact identities, neutral pools, price evidence, recorded effects, partner assessments, strategic warnings and guidance were compared. Transient execution IDs are excluded. Twenty-nine deeper probes matched after isolating an execution ID difference. The release changes the interpretation shown beside the gauge, not the underlying advice.

### Reconciling earlier counts

The historical 7C comparison used 14,752 versus 13,576 assessments and 76 versus 105 renderable entries. It counted 38 Win Now entries on either side. The 7C.1 run refreshed the provider and roster inputs and reran 2362 itself alongside 2363. Both produced 13,129 evaluations and 67 visible entries including variants, 42 primaries and 36 Win Now choices. Thus the apparent drop from 105 to 67 cannot be assigned to the Custom patch or to simply switching from variants to primary cards. The panels are captures of changing evidence, not an unbroken time series. We did not recreate every original 7C provider row.

The 7D refresh changed the market digest, player digest, one league definition and weekly projections compared with 7C.1. The number of FC matches increased by one. The same released 2363 now shows 66 entries. Across the main panel 21 older exact search/offer combinations disappeared and 20 appeared. These movements appear on both branches. The historical-to-current inventory is isolated in refresh-only.csv. Examples include a different year of fourth for Hubbard, altered draft terms in the Bijan and Mahomes sale and the disappearance of a Darnold and Brown rebuild route. Do not attribute those changes to the candidate. No change in the source explains their distribution within the fresh pair.

### Independent quality assessment

I reviewed each of the 66 choices and the twelve returned blind controls from the additional panel. The test for pursuing was a credible football objective and plausible return for the other roster with tolerable exposure. Negotiation requires an identifiable repair, often a replacement player, preserved pick or different timing. Hold means that a sacrifice lacks supporting benefit or a better route is available. Missing evidence remains a separate outcome.

I would **pursue eight**, **negotiate 28** and **hold on 30** from the main panel, even though all 66 cleared the technical checks. The twelve blind choices produced eight negotiations and four holds. These counts include variants. They measure neither acceptance nor customer accuracy. See individual-review.csv for terms, effects, recommendation, risks and individual reasons. The additional 38-control panel had no material recommendation changes. Its rows remain separately identifiable in all-visible.csv.

The 1,603 reference submissions included 629 prior cases, 347 fixed (282 independent and 65 previously reviewed) and 627 independently constructed probes. Each is kept by panel, including overlaps. Respectively 22, 21 and 22 cleared technical qualification. Twenty-six input errors, including 24 with stale or unavailable assets, agree across both builds and remain unavailable. The fourteen named reference replays in case-review.csv also agreed. They include four Goff acquisitions, both Higgins years, Green, the Allen exchange and the two Drake London alternatives. Several need negotiation or lack evidence despite a positive buyer projection. Signed effects in the files are directional and never added across overlapping windows.

## What still worries me

**Goff, Jones and the original club 2 third.** The previous 2363 capture withheld endorsement. In the fresh pair, the seller gives 508 for 497 and loses 18.9514 immediately, 10.0713 weekly and 22.1718 over the playoff period. Both builds report Worth Pursuing under Rebuild. I would **hold**. This is a real limitation of the existing recommendation system even though it is not a change caused by this release.

The Week 13 depth detail still flags loss of the final projected bench quarterback. services/trade_depth.py marks a lineup conditional when any starter lacks active status. services/trade_franchise.py ignores conditional comparisons when establishing a reliable succession loss. In the isolated 04:57 fixture, J.J. McCarthy's Questionable designation makes at least one side conditional in every week from 12 through 18. A controlled change to active status alone restores Hold Your QB on both builds, with exactly the same −10.0713 weekly effect. This establishes sensitivity and does not predict his availability. See goff-readback.json and both goff CSVs. The existing conditional exclusion protects against treating uncertain outcomes as guaranteed. Replacing that strategy rule or applying an arbitrary pick penalty would exceed this pricing change. The next strategy review should test an explicit “verify cover before selling” outcome for unresolved cases.

**Kupp or Brown for Young.** The same Arkham first costs 510 in combination with Kupp or 696 with Brown, for Young at 502. The buyer gains about eight weekly either way. Both leave the partner without a projected bench QB for seven weeks. The modeled Burrow-absence cost goes from 11.99 to 41.14. Start with Kupp only if the partner has a way to cover. Brown consumes 186 more and does not repair that problem. No injury probability is implied.

**Other football controls.** The Young for DeVonta Smith blind result improves the ordinary immediate forecast by 8.974 for the buyer and 2.193 for the partner while still requiring QB protection. The historical Daniels purchase could rationally favor the costlier Mayer alternative because the buyer retained McCord. McCord is absent from the current Best Ball rosters, so that exact contrast remains historical. For Allen, Tremble and the club 2 second in 2029, the refreshed projection still puts Stroud and St. Brown into the lineup. Lawrence receives no invented immediate replacement credit. The partner's loss supports caution. A favorable personal or raw price never resolves missing availability for the Cousins variants.

## Personal value and saved decisions

In disposable accounts each build reproduced 17 supported prices in the unreconciled legacy 592 against 694 case. The 32 missing saved items plus dependent slots and 134 additions explain why the counts do not subtract directly. After explicit adoption, all 694 current items priced, with excluded preferences retained and 726 supported if all 32 return. Market-based initialization, one to 694 moves, upper and lower omissions, gaps, restored values, both methods and reversal were exercised. All 23 paired states agree with no read drift or change to the associated Neutral digest. The independent arithmetic export covers 8,392 rows. In the four league probes three movements each displaced prices on 24, 28, 44 and 29 entries respectively. All 773 Custom assessments matched independently summed personal values. The neutral pool remained separate. These figures are test evidence, not claims about the current state of any real account.

The signed-in 2363 acceptance supplied by the owner remains a dated reference. There was no write to that account. The controlled six-asset Trade screen distinguishes full owned coverage from unverified potential incoming prices, while incomplete owned coverage retains the warning. The My DTOS management view can still flag unsupported saved assets. The Calculator's price disclosure only appears for complete, owned, multi-piece selections. A tie does not pick a winner. Current evaluation details explain the role of package checks. Previously stored evaluations retain the values and explanations recorded at the time.

The only live product code edits are in the workspace JS and CSS. Price preparation and player detail, Market, My Team, franchise totals, Balance, suggestion search, eligibility and negotiation consumers have no new numeric input. The recorded evaluation, Compare, Scenario and Trade Back contracts did not change. The Burrow control stays Nix 480 plus Young 475 plus the exact club-origin 2028 third 211 against Burrow 776 and Skattebo 390. Both sum to 1,166 with +15.10 and −20.05 historical effects. This calculation must survive restoration even if current quotes change. A fresh evaluation is an explicit customer action.

## Measured performance and release gates

Each value pair is baseline then candidate. In a second offline replay with one container per build, the 32 JSN core comparisons, 14 later-year variants, four conditional cases, 112 other exchanges, 438 exact picks and 64 player rows agreed field for field except elapsed and CPU times. Wall time for this script was 161.56 and 166.84 seconds. CPU was 160.09 and 165.04 seconds. Total process-tree peaks were 322,039,808 and 322,019,328 bytes. Both environments read 2,147,483,648 bytes, zero swap and 200000/100000 CPU at entry and exit with zero OOM events. No provider was reachable.

| Operation | First ms 2363 / 2364 | Repeat median ms 2363 / 2364 |
|---|---:|---:|
| Normalize prices | 50.86 / 57.16 | 50.81 / 50.25 |
| Read a price field | 0.00115 / 0.00132 | 0.00032 / 0.00031 |
| Qualitative package check | 0.0696 / 0.0665 | 0.0124 / 0.0125 |
| Bilateral evaluator | 624 / 729 | 708 / 644 |
| 694 personal prices | 0.514 / 0.509 | 0.459 / 0.458 |
| Calculator bootstrap | 20.67 / 22.77 | 18.29 / 18.16 |
| Concurrent account reads | 39.41 / 41.66 | 39.04 / 39.64 |
| Custom search including workspace | 660 / 664 | 653 / 656 |
| Restore a recorded offer to view | 502 / 479 | 223 / 241 |

These are first observed calls and repeated work in each process. A cold operating system cache was not guaranteed. Only three recorded-offer runs per build and four bilateral trials limit conclusions. The 102 searches took 1,208.36 and 1,212.19 seconds, 1,208.17 and 1,211.96 CPU seconds, maximum process RSS 409,325,568 and 409,313,280 bytes. The first main-panel search took 16.114 and 16.124 seconds, with medians of 11.747 and 11.748 for the other 101 requests. Those are different requests. The separate Custom repeat control is a closer warm comparison. Prepared provider calls remained zero. No material slowdown or evidence of a causal speedup was established. Separate CSVs retain timings and scopes. No external request, database column, new stored dataset, extra optimizer pass, infrastructure or cache was added to production.

### Visual and functional checks

Disposable Chromium journeys exercised 320×432, 375, 390, 430 and desktop. They cover the expanded and collapsed breakdown, exact identities, signed effects, fully priced team alongside unavailable unrelated quotes, and saved-state controls. Reviewed the 25 focused package images and the Custom captures separately from the 76 standing images in 18 families. Seventy standing images were pixel-identical to the prior release, four showed timestamp differences, one a small desktop paint difference by Back and one the intended blue center. The original totals and partner objection were readable. The narrowest view needs scrolling for details. The overview sheets reduce long pages. No material overflow was observed. These are controlled accounts and layouts, without a physical iPhone or a live owner session.

The original standard local and hosted runners completed the same 5,143 tests each with matched starts and stops and all ten gates. Both enforced 2 GiB, two CPUs and zero swap. Local peak was 1,714,610,176 bytes and hosted peak 1,757,261,824 bytes. Neither had an OOM. All 13 mandatory GitHub checks passed, including Product Browser. All 15 original hosted archives were verified. Supplemental checks covered isolated fixtures, the harness, acquisition, native memory recovery, restored metadata, resident ownership, draft capital and history. No earlier execution exception was used.

The first hosted canonical attempt experienced a Playwright TargetClosedError during a navigation in the projection freshness browser test. Its peak was 1,601,462,272 bytes without an OOM. The root trigger remains uncertain. [Attempt two](https://github.com/Richarddavis47/dtos/actions/runs/52453635749/attempts/2) reran the entire gate on unchanged source. A research fixture initially paired a simulated pick reassignment with an old roster projection and stopped. The corrected run prepared the compatible roster first. A preliminary publisher test before draft-plan assembly lacked the required plan. Only the finalized run can authorize preparation. Failed attempts are preserved separately.

## Scope of the shipped correction

The merged feature branch was feat/market-context-2364. It was removed locally and remotely after protected publication. The six files in the application patch are CHANGELOG.md, RELEASE_NOTES.md, app_metadata.py, static/css/trade_workspace.css, static/js/trade_workspace.js and tests/test_market_package_integrity.py. The independent publisher is excluded from the app tree. The new tests check reversal and reordering, positive addition and fixed-generation cycles, invalid and unavailable inputs, equal totals with a costly partner loss, different leading assets, ties and incomplete evidence, and owned versus incoming Custom coverage. Existing release controls continue to cover stale generations, ownership, reserve eligibility, exact identity, historic values, deadlines and saved results.

Beyond the two 5,143-test executions the release evidence records 1,110 Product Browser checks across three batches, 126 focused preservation tests, 10 isolation tests, four harness tests and 184 publisher regressions on the complete plan. There is overlap in coverage, so these counts should not be added into a single test population. The archived recovery package contains 1,544 indexed inputs, including the prepublication study. The supplemental study files in the final evidence directory add the paired local market timings, later-year variants, conditional examples and the additional pick stress test. No valuation code changed between runs.

## How to reproduce the findings

1. Verify SHA256SUMS and the evidence archive's internal checksums. Read the frozen input digests, source IDs, methods and workflow receipts before comparing any totals. The research archive preserves de-identified results and calculation scripts. It deliberately excludes customer accounts, private source feeds and reusable provider databases. Obtaining a fresh quote may produce a different answer.
2. Use JSN-London.csv, JSN-future.csv and accumulation.csv for the player, quoted pick band, actual or simulated ownership and each side's impact. A positive raw gap means the buyer receives more. An empty assessment means the corresponding verdict was unavailable. A LIMITED partner result can coexist with an attractive buyer verdict. Never total projected changes across overlapping windows.
3. Inspect completed-trades.csv and trade-inputs.csv separately. The seasons overlap. Use the archive-specific quote dates and coverage filters in each study. Source-specific external gaps are kept in original provider units. Their magnitudes must not be compared with the 0–1,000 DTOS scale.
4. Recount 102-searches.csv. The 54 designated Win Now runs are already included. Join further evidence by panel, search and exact package in all-visible.csv, individual-review.csv and reference-universe.csv. Use refresh-only.csv to isolate changes between two different input captures. added-displaced.csv contains only its header because the current matched builds produced the same decisions.
5. Compare performance-market.csv with performance-comparison.csv using the operation and sampling scope. The browser and visual archives keep before and after captures distinct from standing visual checks and live public observations. Open SCOUT_HANDOFF.md for a separate acceptance pass.

# Publication and production

**DTOS [v1.22.149](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.149), build 2364**, published 2026-12-29T08:01:42Z. The immutable release ID is 502032916. The [merged source](https://github.com/Richarddavis47/dtos/commit/2b1353386fd683c0f8af6c0d8df4a619c8fcbc17) is 2b1353386fd683c0f8af6c0d8df4a619c8fcbc17. Its tree is 30e1ba91c841344e616bc7b23b85ae98b0747c87, equal to the exact candidate. Local main, origin/main, the PR, annotated tag and release target agree. The merged HTTP fixture passed. The previous immutable v1.22.148 release and its 23 assets were present as a rollback target. No rollback was performed.

[Preparation 52475429168](https://github.com/Richarddavis47/dtos/actions/runs/52475429168) and [publication 52477065151](https://github.com/Richarddavis47/dtos/actions/runs/52477065151) used publisher 1cb4a281527bc16ae1b7e34c29a6d7d51c8982f9 on the isolated release branch. Both recorded the authorized owner actor. The preparation certificate bound the candidate, draft and tree. Before the merge at 2026-12-29T07:56:37Z, independent downloads had verified every draft attachment at 2026-12-29T07:56:13.297672+00:00. A second independent read after publication verified all 23 immutable attachments, 504,744,872 bytes, by name, size and SHA-256. The release SHA256SUMS covers the other 22 files. The outer evidence checksum file covers the downloads in this report directory.

Render deployment dep-dcpmfdi9lscs73eim2b0 started at 07:56:38 UTC and was marked live at 07:57:57 UTC on 29 December 2026. The previous ten minutes of available traffic records showed no visible activity. Sparse logs cannot establish absence of users. **An interruption was observed.** The previous build answered ready at 07:57:01. Three readiness samples returned HTTP 502 at 07:57:16, 07:57:32 and 07:57:47. The first healthy sample for 2364 was 07:58:03. The failed samples span about 31 seconds inside a roughly 62-second observation interval. Exact continuous downtime is unknown. Deployment was triggered by the merge while immutable publication was still running.

The production readiness response named the new commit. Liveness and welcome returned 200. Three signed-out private page probes redirected to sign-in and two private APIs returned 401. Live reads of four scripts and two styles matched the validated source byte for byte. Public Chromium verified three demos, account form navigation and no overflow across five widths using GET only. The signed-in write-dependent checks were run in isolated accounts. No signed-in owner session or physical iPhone was available. The 2363 acceptance record cannot verify the 2364 live signed-in experience.

Render log checks from 2026-12-29T07:57:57.525654Z to 2026-12-29T08:02:13Z returned 0 error/fatal app records, 0 traceback matches, 0 HTTP 5xx request matches and 0 detected 5xx among 57 sampled application completions. See post-deploy-log-summary.json for filters and pagination scope. This post-live interval excludes the handover. These filters cannot rule out unlogged or later errors.

## Requirement assessment

PASS means the specified check or research question was addressed within its defined scope. PARTIAL identifies a material evidence gap even if the associated release gates passed.

| Phase 7D section | Status | Evidence and limits |
|---|---|---|
| 1. Baseline | PASS | Release, main, Render and readiness matched 2363. Retrieved historical studies and both 2363 handoffs. Standard runner preflight passed. |
| 2. Product objective | PASS | Raw price, package concerns and football consequences are separated. No claim to know a manager's asking price. |
| 3. Original example | PARTIAL | Historical arithmetic is reproducible. Original quote date, format and adjusted KTC outcome are unverified. |
| 4. Architecture | PASS | Pre-change audit, source references, generation, weighting, rounding, legacy and active paths. |
| 5. Outside sources | PARTIAL | Two price models and completed transactions supported comparisons. Neither model is an independent ground truth. |
| 6. Formats | PARTIAL | Four leagues and 12 FC formats. No isolated estimate for every bench, TE bonus, draft structure or Best Ball effect. |
| 7. Completed trades | PARTIAL | 398 observations, 194 ID-linked proxy comparisons. Acquisition context and transaction-time prices are incomplete. |
| 8. Elite tiers | PASS | Measured density, normalization and gap sensitivity. No supported new premium. |
| 9. Consolidation | PASS | Compared count penalties, secondary discounts and smoother concentration. Kept roster costs separate. |
| 10. Picks | PARTIAL | 438 exact holdings, year and band checks. Historical quote support is generic, and rollover cannot predict future slots. |
| 11. Fairness | PASS | Distinguished the inclusive raw band from strategy, overpayment and partner review. No acceptance probabilities. |
| 12. JSN / London | PASS | 32 core and 14 later-year two-sided comparisons. Observed and hypothetical holdings are flagged. |
| 13. Other cases | PASS | 112 named and seeded cases plus conditional controls. Incomplete conclusions retained. |
| 14. Invariants | PASS | Seven new tests, existing negative cases and 10,500 sampled comparisons. Properties apply to valid fixed-generation prices. |
| 15. Layer separation | PASS | No premium was added to the evaluator or to the individual quotes. |
| 16. Custom | PASS | Reconciliation, ownership, 23 paired states, 773 evaluated cases and controlled warning checks. No owner edits. |
| 17. Customer screens | PASS | Five responsive widths. Focused before and after captures, labeled Even band and standing comparisons. |
| 18. Discovery | PASS | Same budgets, eligibility, recorded evidence and resulting offers. No discarded experiment reintroduced. |
| 19. Football controls | PARTIAL | Established tests passed. Reproduced the conditional Goff risk on both builds. Some original assets have moved. |
| 20. Matched study | PASS | 102 main, 54 designated subset, 38 separate, eight extra, 1,603 references. No material candidate changes to advice. |
| 21. Evidence threshold | PASS | Retained pricing and corrected an observed communication problem. |
| 22. Resources | PASS | Cgroup receipts, independent executions, zero prepared calls, bounded controls and performance CSVs. |
| 23. Validation and release | PASS | Two complete canonical passes, original logs, supplemental controls, readback, protected merge and guarded publication. |
| 24. Production | PARTIAL | Verified public deployment, authentication boundary, immutable assets and scoped logs. No signed-in production or physical Safari confirmation. |
| 25. Evidence | PASS | Report, data exports, receipts, images, checksums and separate Scout instructions. |
| 26. Product standard | PARTIAL | Improved visibility into package differences. The market evidence cannot settle the true clearing price of a rare asset. |

## Priorities for Phase 7E consideration

1. **Protect quarterback succession under uncertainty.** Reproduce the Goff status change with unrelated and directly affected starters. Compare a conditional hold or verification step against real depth, legitimate succession and strong rebuild compensation before changing eligibility.
2. **Measure package compression with contemporaneous quotes.** Retain a permitted research sample pairing actual historical offers and accepted trades with as-of market components, format and roster capacity. Stratify by league and year. Reserve untouched leagues and seasons and report missingness. Two later elite cases cannot calibrate an elite curve.
3. **Test format sensitivity on trade decisions.** Start with one-QB versus Superflex. Preserve a common Neutral reference unless the product contract changes. Distinguish lineup effects already reflected in the evaluation from incremental open-market evidence.
4. **Check comprehension.** Ask independent phone users to identify the raw difference, the missing starter and the other manager's objection in a mixed player/pick trade before measuring the usefulness of any additional advice.

These are recommendations only. No subsequent phase, visual redesign or permanent policy change was started.
