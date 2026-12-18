# DTOS Phase 4B · v1.22.134 · build 2349

**Released and verified.** The new negotiation section names what each franchise gains, what could block the deal and when to stop adding assets. It uses the existing evaluation. Saved offers keep their original assessment. No owner settings, lineups or trades were changed.

## Release record

- [PR #438](https://github.com/Richarddavis47/dtos/pull/438) from build 2348, commit 0556abe011fccc40e43ad3e3ff68b99a31113d57 and tree c83817fef206dffe00ec023d4c61d9e0a2f8e624
- [Validated candidate](https://github.com/Richarddavis47/dtos/commit/02385526d4b8f2e5d61b4d7512bba028793e3c8a) 02385526d4b8f2e5d61b4d7512bba028793e3c8a
- [Production squash merge](https://github.com/Richarddavis47/dtos/commit/c32adbd1c1a447ded5b721ccd59777f06bce139d) c32adbd1c1a447ded5b721ccd59777f06bce139d
- Identical application tree 272b009f4473360b9e8f642356d41b0d4ff613c8 verified against the clean main checkout. The evidence and publisher branches are separate.
- [Guarded preparation](https://github.com/Richarddavis47/dtos/actions/runs/50406675642) and [publication](https://github.com/Richarddavis47/dtos/actions/runs/50407830458)
- [Immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.134) with 23 independently verified downloads. See [SHA256SUMS](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/SHA256SUMS), [customer evidence](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/Customer-Experience.zip) and [Scout instructions](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/SCOUT_HANDOFF.md).
- [Readiness](https://dtos.onrender.com/health/ready) and public smoke results are recorded alongside this report. Check production-static-verified.json for released browser assets.

## How to interpret the changes

The existing Calculator, discovery, package fairness, eligibility, reserve, pick and capacity calculations still determine the outcome. A current restriction takes precedence over opening-offer advice. Next come execution and roster requirements, owner loss, unsupported goals or missing evidence, then cost to the partner. A credible offer with two same-week positive changes can show both lineups improving. Projections requiring confirmation stay labeled. Neutral difference is received minus sent. Personal values never establish the partner's incentive. Neither history nor grades can rescue an offer.

For the same recorded Week 12 example the earlier review showed Difficult sell and both point changes. Now it also says “Their lineup is the obstacle” and advises replacing lost production only while preserving the owner's benefit. The tankers’ 2028 third (2028-R3-1) plus Bo Nix and Bryce Young totals 211 + 480 + 475 = 1,166. Joe Burrow and Cam Skattebo total 776 + 390 = 1,166. Owner 58.10 − 43 = +15.10, partner 44.05 − 64.10 = −20.05. These are conditional fixture projections. The owner verdict remains worth pursuing, the full offer fails, and no credible repair is shown. The added draft value does not replace this week's points. Each manual restoration trace shows one Evaluate and no Find. The additional 390px controls retain the original after failed Balance and incomplete reevaluation.

The 995 versus 75 Rebuild offer loses 920 for +0.01 and is rejected. A 400 versus 400 exchange with +4 and +8 qualifies. So does a controlled 500 versus 400 exchange with +8 and +4. Changed partner and price evidence in a separate control yields two possible revisions. These are separate test populations, with no implied acceptance rate.

Better Offer filters strictly worse comparable revisions after full qualification. Matching terms require compatible pricing, exact pick capital, roster constraints, goal and evaluation periods. The preferred alternative must improve a measured effect without a measured starter or reserve setback. Balance may show a price-only suggestion. The explicit concession preview holds the return fixed. The 211 addition is a different pick (2028-R3-2), and the separate 800 test uses Fixture QB A. Both change the partner's projection by zero in this test. The expensive option costs three more owner starter points and ten reserve points. A passing cheaper test and failed more expensive owner objective can bracket the tested choices only. No interpolation or universal maximum applies.

## Checks and limits

1. **PASS — Shared architecture.** Calculator, Trade For, Shop, Recommended, Balance, Better Offer, comparisons and saved workflows use the same recorded decision and package evidence. See phase-4b/TRADE_NEGOTIATION.md and the candidate diff. No negotiation score or manager-grade pricing formula.
2. **PASS — Both teams.** Terms and disclosures preserve prices, both optimal lineups, reserve changes, draft value, capacity, the selected goal and independently supported partner context. Named replacements require a matching, current scoring week and recorded eligible names. The other manager's strategy remains unknown when unverified.
3. **PASS — Negotiation position.** The decision, price difference, package assessment, projected team changes and evidence qualification remain separate. The examples file includes a 995-for-75 rejection, a credible 400-for-400 return and an even 1,166 offer with a major partner loss.
4. **PASS — Obstacle.** Closed-window, capacity, execution, severe cost, goal, missing-evidence and partner limitations are checked before positive wording. Recheck a trade after its window changes.
5. **PASS — Revisions.** Full bilateral checks, exact target and locks precede comparison. An equally priced revision can displace another only when compatible effects improve without a measured setback. The controlled original has zero credible alternatives. A separate changed-source control produces two. No automatic adoption.
6. **PASS — Concessions.** One extra pick priced at 211 leaves the tested lineups unchanged. A separate 800 addition loses three starter and ten backup points on the owner side. Neither figure is a universal price ceiling. Tied or single tests cannot bracket a cutoff.
7. **PASS — Manager and league context.** Prior directed trades, history links and matched patterns remain descriptive. Repeated matches require three complete examples and at least 60% of the last six dated observations within 365 days. A missing or conflicting history cannot qualify a trade.
8. **PASS — Customer experience.** Compact disclosure with a stopping condition, applicable roster risks and reasons. Dated records, original comparison and previews remain separate. Source for tested layouts is in data-focus and customer-acceptance.
9. **PASS — Regression controls.** See exact-trade-arithmetic.json, the original sessions, matched examples and focused Trade console. The five visible prices survive Back on four widths. Failed Balance and a later incomplete attempt preserve earlier evidence. Severe cost cannot be rescued by 0.01 points.
10. **PARTIAL — Phase 4A.** Disposable checkpoint, account isolation, conflict, acknowledgement, league and transaction-source tests are covered. Production signed-in persistence was inaccessible during preparation. Do not mark an owner's changes reviewed.
11. **PASS — Resource limits.** No new server search or provider work on expand. Bounded alternatives reuse admitted evidence. Compare the two full cgroup runs in resource-comparison-verified.json. Paired local evaluation and render measurements in phase-4b are scoped separately.
12. **PARTIAL — Acceptance.** Required canonical, hosted, resource and responsive controls are recorded separately. Fixtures stand in for private league views. Physical iPhone Safari and signed-in production interactions require independent verification.
13. **PASS — Release and evidence.** Guarded preparation, merge, immutable publication, deployment, live smoke, attachment verification, local startup and branch cleanup passed.

### Measurements

- Local and hosted mandatory validation each completed 5,009 tests and ten gates under actual 2,147,483,648-byte cgroups. Local 8,368.971 s, peak 1,786,290,176 bytes. Hosted 5,695.308 s, peak 1,689,964,544 bytes. These are whole-suite peaks.
- All 13 required jobs passed. [Canonical](https://github.com/Richarddavis47/dtos/actions/runs/50375293198), [Product](https://github.com/Richarddavis47/dtos/actions/runs/50375293203), [lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/50375293212), [tooling](https://github.com/Richarddavis47/dtos/actions/runs/50375293252). See hosted-final-records.json for individual jobs and attempts. Product batches 833 + 38 + 239 = 1,110. Supplemental checks overlap with canonical. They include 115 data and browser tests, 108 Trade-focused tests, 126 feature tests, 10 isolation tests, four harness tests and 184 publisher controls.
- Chromium fixture captures at 320, 375, 390 and 1280 pixels include Back, terms and negotiation. 64 focused captures reviewed in groups with selected crops of long pages. Of 76 baseline comparisons, 63 matched pixels, eight Trade views gained negotiation text, four Commissioner timestamps changed and one Matchups header region differed. The narrowest view requires scrolling. The expanded partner risk is also summarized outside the disclosure.
- Paired local fixture runs on 2348 then 2349, reversed for the second pair. First manual evaluations 179.56/171.55 ms versus 158.41/191.78 ms. Warm medians 46.25/48.34 versus 34.50/48.19 ms. Better Offer medians 593.79/647.70 versus 628.83/629.54 ms. Process peaks 60,828/60,812 versus 60,772/61,040 KiB. Isolated first-decision render median at 390px rose from 0.481 to 0.921 ms with zero requests. Small samples do not establish production latency. See negotiation/*.jsonl.
- Customer sessions in these tests are disposable. The public verification cannot establish signed-in persistence, live Day Traders, Granite Gridiron, Arkham or Dynasty Best Ball results. No physical iPhone Safari claim. Repeat the private checks only with suitable authorized sessions. No Roster Space Planner work was included.

## Recovery history

# Attempts retained for diagnosis

The initial host browser check used a parent cgroup already over the application admission threshold. Trade returned 503 as designed. The first disposable Docker browser run lacked temporary disk space. The next used a separate temporary mount and the unchanged 2 GiB cap. Its four-width replay succeeded. The first disclosure screenshot also surfaced a week qualification problem. Partner periods refer to the parent assessment season, so the corrected display accepts that common season and still checks for conflicting explicit seasons and mismatched weeks.

On 2bce7b7e the owner verdict was repeated in a closed disclosure. The first match for the reevaluated verdict was hidden. Product Browser and both canonical runs recorded the same seven viewport errors. The duplicate was removed. The visible owner decision, partner warning and the six-second visibility test remain. The standalone projection freshness browser suite passed after correction.

The PR status temporarily reported the prior head immediately after the push. The watcher correctly refused to treat it as current. On 02385526, Product attempt 1 lost connectivity during the resident refresh checkout. Its Product job passed 833 and 38 tests in 1628.846 s and 34.845 s versus 1360.102 s and 22.039 s on the previous release. The five-minute retained history step reached the last module before its unchanged timeout. No assertion failure was recorded in that step. Only these two jobs were retried. No deadline, memory, runner or test edits were made to accommodate either failure.


## Live checks and independent reproduction

Three consecutive readiness polls returned HTTP 502 during deployment. Readiness recovered at 23:10:46 UTC on 18 December 2026 and the publisher and independent smoke checks passed. Six static assets matched the deployed source, including both changed scripts. Twelve additional checks are in independent-secondary-route-smoke.json. Public Chromium checked three demos, account-form navigation and Back at 320, 390, 430 and 1280 pixels with GET requests only. The 375px Trade evidence comes from disposable fixtures. Configured read-only inspection returned 401 at both inspection endpoints. No signed-in session was established. This leaves private production behavior unverified. The merged startup check used a separate address-space limit. The canonical peaks above come from real cgroups.

### Files changed

- services/trade_intelligence.py handles revision comparisons and partner effects in concession previews.
- static/js/trade_comparison.js and static/js/trade_workspace.js interpret recorded results and present negotiation guidance.
- tests/test_trade_package_adjustment.py, tests/test_trade_partner_history_browser.py and tests/test_trade_walk_away.py cover the decision, restoration and limits.
- docs/TRADE_NEGOTIATION.md records the method. CHANGELOG.md, RELEASE_NOTES.md, ROADMAP.md and app_metadata.py record the release.

### Independently downloaded SHA-256 values

- [Customer-Experience.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/Customer-Experience.zip) `36cf14c05154862981cfed50493e88328a989fffbf423c495df3e3ecac652a71`
- [Prior-attempts.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/Prior-attempts.zip) `3688cd3c6ffb19cca0ec9e895c21103c2a617885e043db2a1ce734b7d7319991`
- [SCOUT_HANDOFF.md](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/SCOUT_HANDOFF.md) `923ba65b87df5293cc52d014087c09b7abfd867c350c64b10159e5d814e2a952`
- [SHA256SUMS](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/SHA256SUMS) `107e0b5a03ce8d983afc00965a2cdd2a5d621e4fd8b8737d43ea243e993d7e76`
- [VALIDATION.json](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/VALIDATION.json) `fc121d2ff447bb07b78573c19c75b1182df6e3a1851f9d5e63175f3d9a3ab281`
- [actuals-restoration-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/actuals-restoration-original.zip) `3ac30866abb5f76bcce37539b27b22b0b92910582bf7e2935c2020f062c311d9`
- [canonical-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/canonical-original.zip) `6b3a4b6c421c85adcc0431f919be90a247aabc289fc63a298639dc604e9a7896`
- [current-history-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/current-history-original.zip) `4dbfa16552eb5582a39427634dfaf29401d18d80bf5349e2d8ab62f5e074af3b`
- [current-production-coverage-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/current-production-coverage-original.zip) `f30bf15a26b9c649aa9d660d9e1664efad66539764afe7b3eb6e1b3b24ef1d88`
- [evidence-manifest.json](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/evidence-manifest.json) `f0afec8eb4383b588d5a760e0494ad5c0a697af82d5591e68cabec55a60c8a93`
- [history-followthrough-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/history-followthrough-original.zip) `5dbd9597cc539204c2e652b9f0fc549f127167bd6a160b5c278f838c113ea940`
- [league-entry-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/league-entry-original.zip) `ef278deac529c17f6c830a2db17cda918a0efcbe915720de8ea8b2207724fbd4`
- [lifecycle-archive-warmed.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/lifecycle-archive-warmed.zip) `dd2fa77ccbde1e9a5b7f8765fcd28fa739d818309646c11de1738787a384666c`
- [lifecycle-combined-read.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/lifecycle-combined-read.zip) `59445c3d32c7cfdc95c143e905ec6537d3e3ac5e365efa029d11f3c22418754a`
- [lifecycle-ordinary.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/lifecycle-ordinary.zip) `30ba6b9e8c510caf86116cc072922cfe23b11bf3a0e6d933813b7d52e1c16827`
- [market-history-coverage-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/market-history-coverage-original.zip) `e552cbdc0ca2b3acbc2f6cf100518c3557c8e39c088bbf3639018e014683b6b1`
- [preflight-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/preflight-original.zip) `5c7f6de8b0b3af328bb8184a098d6b5c1113dc16dd85023294d20081dcc07ff9`
- [prior-attempts.json](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/prior-attempts.json) `64baa9166c910526ed001c62fd1e881e6c8d9ac5f76e179e1f475db343a4130e`
- [product-and-prior-job-logs.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/product-and-prior-job-logs.zip) `617b100054dc9e728550d7c56f68be463665df73d2055898413ceae6d41c22b3`
- [public-welcome-security.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/public-welcome-security.zip) `11414234cdfa98ddfff22b9cb6834ee3953b9b7fc77ba6e73ef3ad5d5f38cbfe`
- [resident-refresh-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/resident-refresh-original.zip) `8816ce3f24a3d808554b1c9471e6dc8f0fcc24c3d01a5d3d3e0d2137e01386fc`
- [restoration-unused-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/restoration-unused-original.zip) `a7e0a2d16e49f73f1d5540b2ae5ce9a4c21e4d316e59a0046401aeeaa3a4a01b`
- [trade-resource-original.zip](https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/trade-resource-original.zip) `e1c96ab9dc73eedf771fd554678e8fa8eedd274360964febab2bed21c63d630a`

# Independent Scout acceptance prompt

Independently audit Phase 4B at https://dtos.onrender.com. Check https://dtos.onrender.com/health/ready and https://github.com/Richarddavis47/dtos/pull/438. Download https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/SHA256SUMS and https://github.com/Richarddavis47/dtos/releases/download/v1.22.134/Customer-Experience.zip. Verify SHA-256, release immutability, candidate and deployed trees, the 13 required jobs and both original canonical executions including cgroup limits and memory events. Inspect the phase-4b, data-focus and customer-acceptance evidence. Distinguish dates and real evidence from simulations. Never treat a fixture price as today's live price.

Use disposable authenticated sessions for any write. Keep owner sessions read-only. Never submit a trade or lineup. Record URL, viewport, build, format, pricing mode, goal, week and evidence date. Sanitize screenshots and logs. Never capture credentials.

1. Open Calculator and inspect one real package in each authorized format. Verify no automatic Find or Evaluate on opening, expanding, refreshing or returning. Check the decision, Neutral price gap, separate Custom preference, package checks, both starters and reserves, draft capital, capacity and goal. Distinguish the owner's verdict from the other team's incentive and any veto.
2. Recreate the disposable TradePackageAdjustmentTests replay with test_trade_partner_history_browser. Independently sum 480 + 475 + 211 and 776 + 390. Confirm The tankers’ original 2028 third. Both totals are 1,166. Check 58.10 minus 43 and 44.05 minus 64.10. Expect +15.10 and −20.05. Expand negotiation. Find the lost production, the value and limitation of future picks, both teams’ backup changes, Best Ball and second quarterback context, uncertain direction and a stopping condition. Confirm no mutual endorsement or harmful equal-price repair.
3. Expand Individual asset prices. Visit the partner's history, return via contextual Back, browser Back and Forward and reload. Verify all five visible prices, verdict, warnings, date, goals, exact pick and disclosure. Check failed Balance and incomplete reevaluation without silently replacing the prior decision. Compare request counts.
4. Test 995 sent versus 75 for +0.01 in Rebuild and reject endorsement. Check the credible 400-for-400 Retool exchange with +4 and +8. Test a defensible overpay, consolidation, 1-QB versus Superflex, Best Ball depth, independently supported future capital, unknown direction, missing projections, zero versus missing prices, cuts, protections, changed ownership, stale evidence and closed deadlines. Manual planning remains open.
5. Compare Recommended, Shop, Trade For, manual, saved and comparison views with identical terms. Use explicit revisions only. Check exact target, locks and restrictions. Verify that revised lineups, draft effects, price and space can outweigh a smaller price gap. Try equally priced candidates, no credible revision, and an unsupported change. Compare with original and confirm the draft stays intact until explicit adoption.
6. Run test_trade_walk_away. Keep the test pick separate from the original. Verify the extra original Crayon Eaters third at 211, the 800 player, projected changes for both sides and lost reserves. Confirm no universal ceiling, no inferred bracket on a tie or one test, no change to canonical prices. Check sparse history and manager changes. Inspect sample dates, counts, deduplication and limitations. No willingness, probability or rescue by history.
7. At 320, 375, 390, 430 and desktop, use keyboard and touch, scroll past the fixed navigation, open every disclosure and verify readable signs, long names, focus and Back. Test Day Traders, Granite Gridiron, Arkham and Dynasty Best Ball where authorized. Label equivalents, signed-in production and physical iPhone Safari separately.
8. With disposable sessions only, start Home tracking, navigate and refresh without acknowledgement, switch leagues, accounts and franchises, then acknowledge in one tab/device and submit an older form in another. Check stale-response protection, durable isolation and the separate Bo Nix historical versus loaded transaction scopes. Never enable tracking or mark reviewed on an owner account.
9. Report PASS, PARTIAL, FAIL or BLOCKED per step with original evidence, independent arithmetic, mobile screenshots, resource measurements, request counts, discrepancies and access limits. Do not start Phase 4C.
