# DTOS Phase 7C.1 | Personal rankings that keep working

**v1.22.148 · build 2363**  
[Application PR 453](https://github.com/Richarddavis47/dtos/pull/453) · [Previous release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.147)

**A manager can start with the Market, move three names and leave the rest alone.** On a new list, My DTOS remembers those moves and fills the other places from eligible Market evidence. If an asset loses its quote it waits outside the priced list. That no longer makes hundreds of unrelated personal prices disappear.

**There is one choice for older lists.** Open My DTOS and choose **Update my list with Market** to link the existing order. Read the notice about older removals, then confirm only if you want the update. Keep your saved order. There is no need to restart or re-rank the roster. On a fixed list that has never been updated, the old price gaps can still appear. I made no change to the owner's list.

A disposable account reproduced the reported counts, including the surprising 17 supported personal prices. After the update all 694 currently eligible assets and all 38 owned assets had supported prices. The 32 absent assets stayed on file. These are measured test results. They do not predict an exact private-account count.

**Trade discovery stays as released.** The matched tests showed identical decisions. Testing a little more search recovered one of the six missed variants. It also removed four offers worth negotiating and introduced ten additions I would decline. That is insufficient evidence to ship the experiment. No changes to Neutral Market prices, general qualification, discovery budgets or Phase 8 design were included.

## Source and evidence boundary

| Identity | Git object |
|---|---|
| Previous production | `bb437b375cfb3d364eadc3d586a0da53db1ff820` |
| Previous tree | `a4196d219bbf54eb6342136ce15b3aebc8a23714` |
| Validated PR head | `a718acd558cd7f67974f8b08c6b2097c1c7c19fd` |
| Application tree | `1cb84ae4196cd27cf8864b08e2f110bf20b039b8` |

The research compares two application revisions. Release and deployment have separate receipts. The tables distinguish old observations, fresh common inputs, controlled missing prices, simulated open windows and isolated accounts. IDs in fixture reports identify synthetic assets or league-local clubs. No private account export is supplied.
# Why Custom prices disappeared

## What the numbers establish

On the released build the customer could have an unchanged, completely legitimate saved list and still lose almost all personal prices after one Market refresh. One missing quote can affect hundreds of other ranks. It is the position of a value in a sorted list that matters. Moving only a few assets is a supported use case.

The customer observation and the disposable reproduction are separate evidence. I did not read or publish an owner ranking document. The account's precise set overlap, deliberately changed assets, availability reasons and generation history remain private and unverified. In particular, counting 694 minus 592 cannot tell us how many assets joined. With an overlap of I, the two differences are 694 − I and 592 − I.

I constructed a disposable fixture in which 560 identities overlap, 32 saved identities lose evidence and 134 current identities are new. The old saved set contains 511 strictly descending high quotes, 49 equal quotes at 100 and the 32 missing identities at the tail. There are 37 owned players and one exact owned first. This is a demonstration of a sufficient cause, not a claim that the owner has this particular tie or missing cohort.

| Stage in the fixture | Observed effect |
|---|---|
| Saved identity lookup | 32 exact IDs have no current quote. None can receive a personal price. |
| Legacy Absolute Slot dependency | 543 of 560 otherwise compatible saved IDs have uncertain prices. The remaining 17 are verified. |
| New eligibility | 134 priced IDs are outside the old order. |
| Calculator | 0 of 38 owned assets are priced even though all have Market evidence. The server has already withheld the slots. |
| Linked list after confirmation | 694 of 694 eligible assets, including 37 players and the exact first, have personal prices. All 32 absent identities remain saved. |
| All 32 return | 726 priced, versus 592 with the old fixed list. |

For this reproduction those three disjoint causes explain the 677 unavailable eligible personal prices (543 + 134) and the 32 additional saved identities waiting for evidence. No incomplete manual setup, price serialization loss, silent reset, identity migration or interpolation failure is required. The 32 missing saved assets are outside the 694, not an additional subtraction from that denominator. The experiment cannot distinguish provider retirement from a temporary absence in a private account. Published evidence contains disposable IDs only.

## The arithmetic

The historical Absolute Slot contract reserves one slot per saved identity. Let K be its verified quote multiset, m the number missing and D the descending sort. At one-based position r, compare D(K joined with m zeros)[r] with D(K joined with m copies of 1000)[r]. Sorted order statistics are monotone in every input, so equality gives a price valid for every compatible completion. Unequal bounds leave the slot unknown. The asset itself must have a verified price. Neither bound is a price assigned to a missing player.

Here the low completion's 100 plateau covers slots 512 through 560. The high completion moves the plateau to 544 through 592. Their intersection is 544 through 560, exactly 17 slots. With distinct interior prices even a single gap can remove nearly all agreement. A full saved cohort without missing quotes already works on 2362. The legacy Relative method instead prices the compatible subset in saved order, leaving missing identities without a numerical slot. Neither old contract automatically brings new IDs into that list.

The new list uses a different, explicitly chosen population. For the compatible current assets A, excluding deliberate future removals, form V by sorting their observed Market quotes in descending order. Construct the personal order P over exactly A. Assign personal(P[r]) = V[r]. That assignment is a permutation of verified evidence. If the quotes are 995, 701, 600 and 0 and the third asset moves to first, it receives 995. The old first receives 701, the old second 600 and the tail stays at zero. If the moved asset disappears, the remaining curve contains only 995, 701 and 0. Its recorded preference survives, without a guessed value.

This avoids estimating a missing quarterback's value across a steep cliff. No interpolation, extrapolation, foreign source or coefficient enters the calculation. There is no estimate whose prediction error can be measured. Tests instead check exact price equality, order, restoration, ties, single and consecutive removals, a large interior gap, zero and missing boundaries. The eligibility check rejects negative, nonfinite, Boolean and out-of-scale numbers. A verified zero participates normally. A tied move can preserve the same number even when rank changes. Losing or gaining a quote can change other positions on refresh.

## What a customer does

A new customer opens My DTOS and creates Custom Rankings. The starting order follows the eligible Market. They can move a player or a pick without touching unrelated players. Successful single moves save automatically. The list marks deliberate moves. Review the method details before switching. A stale tab must reload instead of overwriting later work.

For an older fixed list, use **Update my list with Market** and read the confirmation before accepting. This one-time decision keeps surviving assets in their saved sequence and admits new assets in Market positions. There is no requirement to restart rankings. The historical list records the order, not the editing history. The app cannot know which two or three assets were originally moved. Treating the rest as disposable preferences could silently undo a customer's work. Without confirmation the old list, method and pricing rules stay intact. Using the fixed-list API directly without the new list option preserves compatibility. An older removal without a recorded exclusion can reappear after adoption. The confirmation flags this risk. There is no claim of a reversible undo.

For new lists the system records the identity and final requested slot of each deliberate movement. It fills other positions in current Market order. In Absolute Slot a constrained asset keeps its overall position where possible. Overlapping or out-of-range positions are resolved in saved sequence and bounded by the available spaces. In Relative the preference holds among surviving members before new arrivals interleave at their current Market positions. This distinction matters when a rookie enters ahead of a moved player. A later edit incorporates necessary displacement of prior moves. Existing converted orders preserve the inherited sequence of surviving IDs. New linked exclusions are explicit. Absent saved identities keep their place in the stored document and are left out of the numerical slots until the evidence returns.

## Data and safety boundaries

- Each read derives a view without saving a refreshed list. Identical publication and intent inputs give the same result. A new identity under the same purported immutable source and semantic generation is withheld until a consistent publication. A changed source during a read is rejected.
- IDs use a canonical player ID or draft year, round and original franchise. Ownership is separate. Names and similar prices cannot establish a replacement identity. Conflicting ownership, duplicate Trade identities and incompatible source evidence do not create a price. There is no fuzzy remapping. An unverified replacement ID is a newcomer and the previous preference waits with its old ID.
- The base ranking document remains readable. An additive, revision-bound account ranking intent record contains version, preservation choice, requested slots and exclusions. Combined encoded intent and ranking data must fit 512 KiB. The existing 10,000-asset ceiling, exact membership, session, CSRF, revision checks and transaction protect writes. The companion stores no provider snapshot or price history. A rollback that saves an old-format document cannot attach stale preferences from another revision.
- Existing historical evaluations are snapshots. A subsequent move or new Market generation changes a new assessment only. Saved Trade, Compare and Scenario retain recorded prices and reasoning. No route is authorized to fill a missing Custom price from the same asset's Neutral quote.

# Valuation consumers and customer checks

| Consumer | Effect and verification boundary |
|---|---|
| My DTOS | The eligible ranking builder checks exact identities, ownership and publication. The view merges current prices and saved intent. Change-method previews and writes use the same proposed order. |
| Calculator and Evaluate | The workspace uses the same computed account state for rows, prices and gap reasons and rechecks membership, revision and publication. Trade revalidates current evidence when requested. Unsupported inputs remain unavailable. |
| Recommended, Trade For, Build, Shop and partner search | The server resolves the selected price set. Supported personal values affect customer comparisons. Standard endorsements still require the existing bilateral safeguards. No new search, qualification or coverage threshold. |
| Balance, cheaper offers and counteroffers | Explicit commands use the same Trade context and protections. No automatic recomputation on disclosure, Back or stored review. Refunds of value or acceptance by another manager are never assumed. |
| Other manager | The customer's private ordering cannot set the partner's price. Neutral price evidence, projected legal lineups, counterparty plausibility, depth and strategic objections stay separate. |
| Franchise Value, opportunity details, Roster Space and scenarios | Existing personal price overlays call the shared resolver. Draft and planning views consume the projected order when one exists. No new private pricing layer is added to public Market or coaching surfaces. |
| Trade Back, shortlist, comparison and historical scenarios | Existing evidence is read as stored. Fresh session, wrong account, exact selection and recorded comparison tests exercise reopening. Explicit reevaluation is the route to current evidence. |

The scope includes source tracing, automated assertions and disposable visual observations. These provide different levels of evidence. A shared resolver is not proof that every route was manually exercised in every league. No owner preferences or saved offers were edited.

## Results from controlled accounts

The two builds used the same compatible Market rows. Initial Market-based orders and the 1, 2, 3, 10 and 25 move permutations agreed with an independent remove, insert and descending quote calculation. In the 3-move example 158 personal prices differed from Neutral because other assets necessarily moved, while all 694 were supported. No per-asset manual setup or imputation was required. The separate extended test edited each of 694 distinct identities through the authenticated write boundary and checked order and prices again across both methods and a reversal of Market quotes.

| Condition | Fixed Absolute on 2362 | Linked Absolute on candidate |
|---|---|---|
| No changes, no gaps | 694 / 694 | 694 / 694 |
| Three moves, no gaps | 694 / 694 | 694 / 694 |
| One high quote absent | 91 / 693 | 693 / 693 |
| One middle quote absent | 92 / 693 | 693 / 693 |
| One tail quote absent | 90 / 693 | 693 / 693 |
| Four consecutive or four scattered gaps | 45 / 690 | 690 / 690 |
| Full return after 25 edits | 694 / 694 | 694 / 694 |

The coverage export reports exact counts, problem codes, owned prices, order coverage and the Market digest. The independent arithmetic export retains each actual price, expected compatible-curve value and missing evidence separately. For the old mismatch its comparator describes what adoption would do, not the historical contract. All paired Market digests agreed and repeated reads produced no order drift. An absent price has no numeric replacement.

## Rendered experience

I inspected the disposable My DTOS and Calculator views at 320 × 432, 375, 390, 430 and 1280 pixels. The old green link abutted the last line of the explanation. The new inline-flex control measures 45 pixels high with a 12-pixel top margin across the five widths. A 320-pixel screen still requires scrolling. The update notice, method detail, automatic-save guidance and personal price appear in their existing panels. The 60 captured checkpoints reported zero horizontal overflow, unsolicited Trade requests and browser errors. The four format fixture sets separately show roster, lineup outlook and navigation. These are Chromium observations on disposable accounts. No physical iPhone Safari session was used.
# Trade discovery and independent review

## Study design

The [prior study](https://github.com/Richarddavis47/dtos/tree/cfc037b88bf2e86035592a9422bb7315416ffbf4/.task-evidence/phase-7c-2362/production/final) is the historical comparator. Its verified published tables show 14,752 to 13,576 evaluations, 76 to 105 renderable choices and 85 to 83 empty searches. Both sides had 38 Win Now appearances and 44 empty searches among 54 designated Win Now rows. Of 31 additions, 30 were Rebuild. The separate follow-up lost six previously pursue-rated variants. Those are findings from earlier captures.

[Fresh paired study](https://github.com/Richarddavis47/dtos/actions/runs/52420018879) ran the actual released and candidate application against a common capture made on 29 December at 00:50 UTC. Preparation made 20 provider requests. Replays were network-isolated, with HTTP attempts counted and rejected. The trading window was simulated open. This uses real rosters, standings and availability for comparative evaluation, not a forecast as of an earlier kickoff or a live invitation to transact. The four panels included 42 franchises, 1,203 roster assignments, 412 distinct matched players, 438 owned picks, 15 weeks of matchup records and standings for every franchise. DynastyProcess matched 368 and FantasyCalc 354 of the owned players. Roster matching does not guarantee a projection or quote. Missing evidence remains a separate outcome. League and common input hashes are retained.

The 102-search panel retains the original IDs. The 54 designated Win Now rows include original and holdout work. Other strategy, default and repeated controls remain outside that denominator. An omitted strategy uses the application default. A renderable choice counts the rows in the actual Shop groups or other returned list and their distinct nested alternatives, excluding duplicate exact packages within a group. A primary is a top-level returned proposal. Counts are opportunities available to display, not measured customer impressions. Structural counts collapse picks while retaining league, sides and exact player combinations, so they are an intentionally coarse indicator of choice diversity. Distinct packages retain exact draft IDs.

| Matched panel | Released 2362 | Candidate 2363 |
|---|---|---|
| 102 requests, constructed / assessed | 32,175 / 13,129 | 32,175 / 13,129 |
| Exact packages across the panel | 10,110 | 10,110 |
| Credible / optional assessments | 87 / 0 | 87 / 0 |
| Strategic / missing / partner limits / hard invalid | 7,866 / 3,188 / 1,874 / 0 | 7,866 / 3,188 / 1,874 / 0 |
| Primary / visible / distinct player structures | 42 / 67 / 50 | 42 / 67 / 50 |
| Empty searches | 86 | 86 |
| Designated 54 Win Now, evaluated / primary / visible / empty | 7,911 / 26 / 36 / 44 | 7,911 / 26 / 36 / 44 |
| Separate 38, assessed / credible / visible / empty | 5,093 / 264 / 174 / 8 | 5,093 / 264 / 174 / 8 |
| Four blind plus four personal searches, assessed / visible / empty | 1,917 / 11 / 7 | 1,917 / 11 / 7 |
| Prepared provider requests | 0 | 0 |

On the controlled pair no recorded candidate identity, order, price, production effect, qualification, partner assessment, verdict, warning, presentation or negotiation term changed. The check compared the ordered proposal trace and decision outputs, excluding invocation-specific IDs, timings and resource telemetry. No visible offer was displaced by this release. The full 38-search panel is separate because exact queries and opportunities overlap. Do not pool totals into a success rate. The historical 105 versus 67 now is a cross-capture change. The exact same build 2362 yielded 67 on the new evidence. Attribution to a particular injury or trade without isolating that input would be speculative.

## Independent evaluation

The reference CSV separates the 629 preserved proposals from a new 625-row sample built outside discovery. The latter samples adjacent clubs, tier-downs, consolidation, veteran sales, counterexamples and rotated blind club pairs with different goals and pick rounds. A third cohort replays the 282 independent proposals and 65 older reviews. Cohorts overlap. All three sets were submitted to each build. The outcomes matched on common inputs. Of 629 earlier rows, 20 were credible and 15 could no longer be submitted with their former assets. Of 625 new rows, 22 were credible and two could not be submitted. The 347 older rows had 20 credible and nine unavailable. Those errors stay in the denominator for coverage. A proposal can be credible to the evaluator but still be wrong for a team with fragile depth.

For each format I selected a deterministic different club, shopped its third-highest eligible priced player under Retool and repeated with three rank movements. I moved the shopped player to first, a second asset to twelfth and an exact pick to sixth. This small controlled universe uses the compatible priced Trade pools, not the owner's My DTOS universe. Across the four pools there were 422, 398, 393 and 386 quotes. The three movements shifted 24, 29, 45 and 30 personal prices respectively. Independent sorting and insertion matched every price and both sides of all 960 assessed Custom packages. All 960 had a personal total differing from its Neutral comparator on at least one side. Both builds agreed on complete lists. The new benefit is resilient personal coverage when evidence changes.

In Arkham the explicit preference moved Young from 503 to 946 in the controlled ranking. Eleven Neutral choices disappeared in Custom on both builds. This is a rational consequence of placing the asset first. The other three blind questions were empty in both modes. The extra choices and every experimental change have individual reviews. They are not application regressions.

## Why discovery stayed unchanged

Shop can stop when five diverse rows have been assembled. Earlier admissions can fill those slots before later package families receive full comparison. Other searches exhaust the ceiling or displace an eligible result in the visible list. A prior widening experiment spent 6,141 assessments versus 5,549 and about 518 seconds versus 465 without a convincing gain in exact recoveries. I did not turn it on.

I tested a narrower offline change on a separate copy of 2362. For Shop searches reaching diversity with evaluation budget left and a compatible projection snapshot, it allowed a further phase to examine at most one single-sale, player-plus-first candidate per partner. The same 38 requests and the original ceiling applied. No production branch includes this code.

| Metric | Released | Offline experiment |
|---|---|---|
| Constructed | 9,515 | 12,015 |
| Evaluated | 5,093 | 5,150 |
| Credible assessments | 264 | 285 |
| Visible / player structures | 174 / 134 | 189 / 146 |
| Primary / empty | 110 / 8 | 111 / 8 |
| Elapsed seconds | 383.01 | 365.17 |

The experiment ran after the matched pair without competing with the other build. Its shorter measured time does not establish a speed benefit. Construction grew by 2,500. It changed only Rebuild appearances. Of 22 additions I would pursue one, negotiate 11 and hold 10. Of seven disappeared choices, four warranted negotiation and three a hold. Another 16 changed position or recorded comparison. None of this demonstrates a Win Now benefit. The experiment recovered one previously missing variant while replacing several useful alternatives, including a Ferguson return with the same first and modeled effects as a lower-priced Singleton return. A strict offer quota would hide the deterioration.

## The six lost variants

The historical and fresh exports separate all six exact identities, counterparties and timing. Five never received a full 2362 assessment in the old follow-up. The remaining one was assessed but displaced.

- **Warren for Ekeler and club 2's 2028 first.** The same first alone was still shown with identical supported weekly consequences. That preserves the central rebuild decision. Check bench room before demanding the veteran. The fresh run exhausted 240 evaluations without the exact variant.
- **Williams for Ekeler and club 2's 2028 first.** The alternative Schultz plus a 2029 first sacrifices a year for about a tenth of a point per week of relief. The earlier variant remains missed.
- **Williams for Fields and club 3's 2028 first.** The extra pass recovered this one, with 58 instead of 49 assessments in the refreshed search. The first carries the long-run rationale. Do not rely on the quarterback for unsupported weekly cover.
- **Kincaid for club 6's 2029 first.** In the older evidence a 2027 second paid 25 more Market with equivalent production. The choice depends on timing and risk. The historical first-round opportunity is counterparty-limited in the new evidence. More search capacity cannot repair that.
- **Swift for Ewers and club 6's 2029 first.** A different club's first and McCord carry the same modeled seller loss but less total value. Trading partners and reserve assets are not interchangeable.
- **Swift for McCord and club 8's 2028 first.** The same player and partner with a 2029 first cost a year of flexibility and 39 Market. The bounded experiment missed this important comparison. Do not add the quoted gaps together as realized savings.

## Football controls and risks

In Arkham, the Kupp and Brown routes with the very same 2028 first from club 2 were both evaluated and visible. Fresh outgoing Market was 513 versus 696 for Young at 503. Both gained 3.7044 immediately, 7.9443 per week and 19.2622 across the playoff window. Kupp retained Brown for 183 less and gave the seller a small weekly advantage over the Brown variant. The seller still needs quarterback cover. Earlier studies recorded 494 versus 696, then 508 versus 696. Use the fresh prices only for the fresh question.

Selling Young for Coleman gave this seller a strong modeled gain but removed the final projected bench QB in seven weeks. The modeled loss if Burrow were absent rose from 11.99 to 41.14. That is conditional, not a predicted injury or a deduction from the point estimate. The older Young for Smith example increased that exposure to 40.54 despite a normal gain of 8.64. An efficient manager would seek cover alongside the gain. The historical Daniels example similarly allowed paying more to preserve McCord as real insurance. Neither demonstrates a general preference for the cheapest package.

Goff for Jones and the exact club 2 third again returned **Hold your QB**. Fresh evidence showed 505 sent, 497 received and a weekly loss of 9.97 with final backup cover disappearing in week 13. The four Goff acquisition variants now encounter missing or counterparty evidence. Buying and selling the same player are different questions. The old Allen case used Stroud while Lawrence was unavailable. This fresh Allen package improved weekly production for the customer but cost the other side 14.23 playoff points, leaving it strategically poor. Both Higgins packages and the Green package lack required evidence on this capture. A pick alone is no insurance. The 14-row review records both sides and individual conclusions.

The remaining regression boundaries include the severe 995-for-75 rejection, legitimate overpayment and bilateral 400-for-400 improvement, direct-opponent timing, roster capacity, protected assets, exact draft owner, and saved Burrow assessment with its original five prices. Those are controlled regression observations, not live Market quotes. Existing deadline and account protections remain in place.
# Cost and reliability

Each experimental run was isolated. The process tree had a 2,147,483,648-byte ceiling, zero swap and two CPUs. During the ranking controls, kernel peak was 122,830,848 bytes before and 121,929,728 after. The larger browser and 694-edit control reached 495,575,040 and 495,108,096 bytes. Neither logged an OOM event. The two full study processes peaked at 477,454,336 and 473,423,872 bytes. They consumed 1,984.58 and 1,980.43 CPU seconds respectively. The matched 102 requests took 870.91 and 867.93 seconds of elapsed time. This is too close to infer a speedup.

| Operation | 2362 first / repeat ms | 2363 first / repeat ms |
|---|---|---|
| Initialize 694 | 33.6 / single | 33.2 / single |
| Read 694 | 13.7 / 14.1 | 13.6 / 13.9 |
| Old cohort read vs adoption | 14.1 / single | 35.3 / single |
| Price map | 0.23 / 0.16 | 0.32 / 0.25 |
| Edit in 694-edit run | 43.1 / 42.6 | 87.0 / 48.0 |
| Move and refresh, 25 edits | 34.2 / 35.0 | 35.1 / 36.7 |
| Calculator bootstrap | 17.5 / 15.5 | 17.4 / 15.8 |
| Full Custom evaluation | 116.8 / 58.3 | 121.0 / 57.3 |
| Custom search | 496.6 / 505.6 | 507.5 / 499.9 |
| Saved offer visible | 485.6 / 249.9 | 499.9 / 246.0 |
| Concurrent account reads | 29.2 / 28.1 | 30.4 / 29.7 |

First is the first observation in the test process. Repeat is the median of the subsequent observations. Different calls share process startup costs. This is not a cold production boot. Adoption is a write whereas the old fixed-list check is a read. The individual edit run shows a measurable extra cost. Median elapsed time rose about 5.4 ms. The new path validates and commits additional intent. The isolated first edit is particularly noisy, with CPU time moving from 39.5 to 41.8 ms. No background refresh, speculative optimization or network call is required for that work. See performance-samples.csv for individual operations and performance-comparison.csv for sample counts and CPU timings.

In the disposable database, three edits occupied 208,896 and 217,088 bytes. The full-list reversal ended at 225,280 and 241,664 bytes. Those are SQLite file footprints, including page allocation. No permanent copy of the provider universe was added. The projection uses the prepared publication and bounded saved intent. It runs for personal ranking consumers. Ordinary navigation does not write rankings or request a new discovery pass.

## Browser acceptance

The 76 standing images cover 18 families. I compared the candidate images with the preceding release, inspected the contact sheets and examined each changed region against the original. Seventy-one images were identical in RGB. Four Commissioner Desk time labels changed and one Weekly Report control had an edge rendering difference. I saw no new clipping or action loss. The deliberately unavailable Custom fixture still provides retry, Market and Neutral routes. The saved Trade view still separates +15.10 for the customer and −20.05 for the partner, even with both Market totals at 1,166. The third still belongs originally to The Tankers. The figures are fixture observations. The independent Custom journeys additionally cover success, adoption and saving.
# Validation and recovery

The standard process ran on the PR head. The local Docker execution and original GitHub-hosted canonical execution had distinct boot and invocation IDs. Each logged Python, Node, Chromium and descendant membership. Each ended with zero surviving members and zero OOMs or OOM kills. The enforced controls were 2,147,483,648 bytes, memory.swap.max 0 and cpu.max 200000 100000. No execution-location exception was used.

| Execution | Tests started and completed | Gates | Kernel peak bytes | Seconds |
|---|---|---|---|---|
| Local 2362 reference | 5,126 | 10 | 1,615,880,192 | 7,603.31 |
| Local 2363 | 5,136 | 10 | 1,728,696,320 | 8,205.19 |
| GitHub 2362 reference | 5,126 | 10 | 1,651,191,808 | 3,929.35 |
| [GitHub 2363](https://github.com/Richarddavis47/dtos/actions/runs/52419976063) | 5,136 | 10 | 1,563,725,824 | 3,850.69 |

The current runs had identical test inventories. Each passed committed, working and staged whitespace, compilation, Ruff, dependency integrity, unit and regression tests, route and OpenAPI validation, tracked HTTP smoke and cleanup. Local elapsed time rose 602 seconds. Hosted elapsed time fell 79 seconds. This includes ten extra tests and different host scheduling. The matched application timings provide a more specific comparison.

- All 13 hosted jobs passed across canonical, [Product Browser](https://github.com/Richarddavis47/dtos/actions/runs/52419976141), [tooling](https://github.com/Richarddavis47/dtos/actions/runs/52419976022) and [Linux lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/52419976032). I checked 15 original artifacts. Product Browser ran 833, 38 and 239 tests, totaling 1,110.
- Separate local passes covered 126 focused tests, 10 normal fixture-isolation tests and four harness tests. The guarded metadata preflight, unused-memory restoration and resident-refresh checks passed. Capital and history captures, acquisition, comparison, retained history, and source checks form part of the source-bound evidence. The populations overlap and should not be added to the canonical count.
- The isolated publisher passed 184 regression tests. The restoration package contains 1,535 original members plus its manifest. It was split into three bounded parts. The prior-attempt archive is separate. Attachment names, sizes, origins and digests are in the receipts.

## What failed and how it was handled

The Docker writable layer left too little scratch storage in an early development run. Thirty-five errors came from the metadata free-space protection. I used the established disposable temporary mount without reducing the protection. Two browser failures led to moving additional wording into the method disclosure and keeping the preference labels together. A new movement assertion incorrectly expected a receiver to change positions after a subsequent edit. I corrected the expected position after tracing the insertions. The combined development run passed 186 tests. Both final-source canonical runs include all ten new tests.

A trial of the measurement harness outside its supported resource environment hit admission deferral. I repeated it inside the enforced environment. The first hosted Product Browser attempt reached its original timeout late in the final batch. A failed-job-only retry on the same source completed that batch in about 209 seconds inside the same 300-second limit. The original logs and partial artifacts are preserved. No assertion or limit was removed. A connection interruption during a later local supplemental wait left the Docker execution intact. I rejoined the recorded container ID and verified its actual console, exit and cleanup.
# Publication and production

**Released and live.** The [immutable GitHub release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.148) and Render point to [the squash commit](https://github.com/Richarddavis47/dtos/commit/e0c0ea05f0a61bf0daea206ba6f9ca84f811266a). Its application tree matches the tested PR exactly. The merged version also passed isolated startup, HTTP checks, liveness, readiness and welcome.

| Record | Verified result |
|---|---|
| PR and feature branch | [453](https://github.com/Richarddavis47/dtos/pull/453) · feat/custom-coverage-2363 · merged, feature branch removed |
| Squash commit | `e0c0ea05f0a61bf0daea206ba6f9ca84f811266a` |
| Application tree | `1cb84ae4196cd27cf8864b08e2f110bf20b039b8` |
| Publisher only | `6d033904163947e30126a065b169e7e3a79ebd5a` |
| [Guarded preparation](https://github.com/Richarddavis47/dtos/actions/runs/52441086625) | 52441086625 · passed and certificate downloaded |
| [Guarded publication](https://github.com/Richarddavis47/dtos/actions/runs/52441983117) | 52441983117 · passed using that preparation |
| Draft and published assets | 23 of 23 downloaded at each stage, 458,799,409 bytes each time. Verified counts and SHA-256. |
| Tag and release | `v1.22.148` · immutable 501813019 · published 2026-12-29 03:40:31 UTC |
| Render | `dep-dcpika95efls738bmdq0` · live at 03:35:22 UTC |
| Recovery | Prior immutable v1.22.147 with all 23 assets still available. No rollback exercised. |

I rechecked the original 13 successful jobs, PR head, clean mergeability and rollback target after draft readback. The standard owner workflow prepared and published the release. Only the application PR merged. The working application checkout is synchronized to main. The publisher and research branches remain separate.

## What customers could have seen

Available logs showed one health request and no other matched application completions in a ten-minute predeployment sample. This suggests a quiet window, without proving there were no users. The merge triggered Render automatically. Readiness still showed 2362 at 03:34:31 UTC. Polls at 03:34:46, 03:35:02 and 03:35:17 returned HTTP 502. The next poll at 03:35:32 showed 2363 ready. The observed failures span about 30 seconds inside a 61-second interval between successful samples. The exact interruption duration is unknown. Render was serving the new commit before GitHub finished immutable publication.

The post-live Render queries through 03:41:42 UTC returned no error or fatal app entries, tracebacks or request-log 5xx entries. None of the 90 returned application completions showed a 5xx. This interval excludes the observed transition errors. It cannot establish signed-in route acceptance. Readiness and liveness passed. The deployed personal rankings, Trade workspace, team sections, strategy session and navigation stylesheet matched the candidate bytes.

Anonymous team pages and the roster planner returned 303 to sign-in. Both private APIs returned 401. The public welcome, all three demos, Back, sign-in, registration and recovery links were exercised through GET requests at five widths, with no form submission or Trade API requests. Mobile touch and desktop keyboard checks passed. The public smoke container initially lacked the workspace trust roots. I supplied the existing trust roots to that disposable container and retained TLS verification. The next run passed the browser assertions but a nonportable shell expression failed to print the kernel counters. The full rerun using explicit paths passed with a 384,532,480-byte peak and zero OOM events.

I had no authorized signed-in production browser session. Day Traders, the submitted lineup, the real private ranking list, owned coverage, deadline and saved-review behavior on that account require independent read-only verification. I did not change the account or run production discovery.

## Changed files

- Version and notes are in `app_metadata.py`, `CHANGELOG.md` and `RELEASE_NOTES.md`.
- Order, valuation and storage are in `services/personal_order.py`, `services/personal_rankings.py`, `src/core/accounts/personal_store.py` and `src/core/accounts/store.py`.
- Consumers and controls are in `routes/personal_rankings.py`, `routes/front_offices.py`, `static/js/personal_rankings.js` and `static/js/trade_workspace.js`.
- The ten new tests are in `tests/test_market_following_rankings.py`.

## Using the evidence

For a reproducible audit, start with the [evidence directory](https://github.com/Richarddavis47/dtos/tree/evidence/2363-final/.task-evidence/phase-7c1-2363/production/final). Use the separately supplied commit-pinned link for a permanent reference. Verify SHA256SUMS and then see the evidence ZIP README. The included offline recount regenerated 21 exports byte for byte in a temporary directory. It verifies the archived comparison without provider requests. The 76 standing images and original validation files are also available from the immutable release. The individual CSVs separate direct cases, exact identities, experimental variants, matched searches and preferences.
# Requirement assessment

PASS means verified within the stated scope. PARTIAL identifies a limit on what could be observed. The results do not represent owner-account changes or independent Scout acceptance.

| Section | Status | Basis |
|---|---|---|
| 1 · Baseline and readiness | PASS | Verified previous main, immutable release, original study and runtime. Used standard local and hosted executions. |
| 2 · Partial personalization | PASS | New customers can start from all eligible prices. Old lists can adopt the behavior without a reset. |
| 3 · Signed-in finding | PARTIAL | Reproduced the counts and causal mechanism in isolation. No private document inspection or live owner session. |
| 4 · Lifecycle audit | PASS | Traced order, price support, publication, storage, CAS, Trade and historical use. The actual account's movement history is unknowable from an old order alone. |
| 5 · Preferences | PASS | Single moves save. Upward and downward steps, picks and extensive editing tested. |
| 6 · Universe changes | PASS | Exact membership, additions, returns, removals, rollover and repeat reads. No name-based mapping. |
| 7 · Mathematics | PASS | Observed curve only. Tested gaps, ties, cliffs and verified zero. No fitted missing prices. |
| 8 · Compatibility | PASS | Fixed lists require customer confirmation. The old sequence survives and intent is revision-bound. |
| 9 · Consumers | PASS | Common resolver, isolated accounts, direct assessment and discovery. The audit identifies where proof is source-level. |
| 10 · Experience | PASS | Targeted copy, automatic saving, spacing and recovery. Five Chromium widths. |
| 11 · A–Y matrix | PASS | See ranking-compatibility.csv, measured coverage and per-slot arithmetic. Controlled histories across complementary fixtures, not every permutation in every league. |
| 12 · Historical stopping | PASS | Separate cohorts and all six variants reconciled. |
| 13 · Experiment | PASS | Rejected for production on quality and cost evidence. |
| 14 · Football controls | PASS | Matched review plus regression tests. Some historical offers lack current compatible evidence. |
| 15 · Matched study | PASS | 102, 54 designated, 38 separate, extra perspectives and independent proposals. No changed release recommendations on common inputs. |
| 16 · Scope | PASS | Neutral Market, acceptance windows, external pricing and visual redesign untouched. |
| 17 · Resources | PASS | Both canonical boundaries, isolated studies and prepared provider checks verified. |
| 18 · Guarded release | PASS | Both canonical runs, supplemental controls, draft readback, squash merge and publication completed in order. |
| 19 · Production | PARTIAL | Public and service checks completed. No signed-in owner verification or physical iPhone Safari. |
| 20 · Delivery | PASS | Report, calculations, evidence, receipts, checksums and independent prompt accompany the source-bound publication. |
| 21 · Customer standard | PASS | Three moves work without a full manual ranking. The old-list choice and account-specific uncertainty are explicit. |

# Remaining limitations and Phase 7D priorities

1. **Validate premium prices separately.** Before changing Market, test elite consolidation and draft timing against an independently sampled set of comparable exchanges. Keep exact draft origin, league format, time of observation and retained assets. Include London plus a 2027 second versus JSN as a study, without assuming a correct result.
2. **Keep the three price questions separate.** Compare the public quote, the customer's revealed ranking and the football cost of the exchange. Hold out tier breaks, veteran/rookie transitions and true zeroes. Report disagreement and uncertainty before selecting any rule.
3. **Protect the decision controls.** Replay the expensive and cheaper Young constructions and the quarterback-insurance cases with prices frozen, then change one price assumption at a time offline. Require credible improvement for both franchises. Do not treat an increase in surfaced trades as evidence.
4. **Track remaining product risks.** Old removals cannot be distinguished reliably from never-included assets. A provider ID change needs corroboration. A free slot created by a missing quote can still change another supported personal value. The stopping problem remains open, particularly the lost earlier first for Swift. The next quality review should distinguish draft variants from genuinely different partners and measure displaced negotiations.

No Phase 7D pricing change, later-phase feature, owner ranking edit or live discovery is part of this work.
