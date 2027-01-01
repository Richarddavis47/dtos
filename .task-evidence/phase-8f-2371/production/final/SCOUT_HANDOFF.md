# Scout acceptance assignment for the released build

Independently test the live release and the following evidence. Report what you verify first-hand, any disagreements and every check that needs access. The implementation team could not verify signed-in production or physical iPhone Safari. Do not infer either result from the screenshots.

Live service https://dtos.onrender.com

PR https://github.com/Richarddavis47/dtos/pull/461

Immutable release https://github.com/Richarddavis47/dtos/releases/tag/v1.22.156

Merge 8f21b984d64ba33745628c5dcd249de6c7cf94b4. Render deployment dep-dcrj5tc0916s73bn83kg. Compare these against the deployed revision, the peeled tag and the public readiness result. If production has advanced, record the difference and test the historical release separately.

Candidate files and 38-page owner gallery https://github.com/Richarddavis47/dtos/tree/749c43813178aab2a9259443b96810c084abc3a5/.task-evidence/phase-8f-2371/candidate/

The two canonical run IDs are 53080290115 and 53080312242. The successful evidence assembly is 53090924957. Inspect prepare 53091147812 and publish 53091715752. Verify both certificates and all 26 remote files. Inspect the earlier rejected sources and the cancelled Product Browser job. Its partial archive cannot count as a pass. Review startup 502s separately from post-recovery errors and recheck health. Within this evidence revision see release-identity.json, render.json, prepare, publish, validation and publisher.

# DTOS Phase 8F · independent Scout acceptance

Independently assess Richarddavis47/dtos PR #461, v1.22.156 build 2371. The candidate is 750fb899c4849fcd24310b69d2af77166cedb0a1 and the expected application tree is 076ddd7f7a6b22f4412f8297ec195bc676b3f8d0. Rollback is v1.22.155 build 2370 at 4803e3cfed6b6759f62597c91b7328eac5d874c5, tree a5404e00090987500ba43b22701e889c77f4e912. Start by checking the actual production identity and publish state. If rollout is incomplete, report that fact and keep candidate and production results separate. Use the release attachments and the docs/phase-8f-2371 branch under .task-evidence/phase-8f-2371. Compare independently against the 8A plates 11–13 at aab061906cc2c05b064e667fc9eebacd63674eee and approved 8B League reference at 37c51efbccd316b85e4dea399e283ea4c3fa65e4.

## Safety

Use only legitimate signed-in read access on production. If there is no session, record signed-in checks as untested. Never post credentials or customer data. Do not change active league preferences, rankings, Home tracking, rosters, lineups, trades or Sleeper state. Do not trigger production Trade searches, evaluations, syncs or grade refreshes. Use isolated disposable accounts for stateful tests. Do not merge, dispatch a release or change settings.

## Real customer checks

1. On a signed-in league, verify the selected league, season, week and franchise, then League → All matchups → selected game → player → Back. Check browser Back and Forward, week selection, scroll, account and league isolation. Check the My Team, Home, Trade and Market paths. Exercise switching with disposable memberships. Compare Day Traders, Granite Gridiron, Arkham Asylum and Dynasty Best Ball where legitimately available. Record evidence source for each.
2. Compare an actual standings sample against independent Sleeper records and exact PF/PA. Reconstruct weekly W/L/T, streaks and period boundaries. Include a tie, incomplete week, median games, divisions and an uncertain tiebreak. Require source order and DTOS assessment to remain distinguishable. Verify the cutoff label cannot imply a clinch. Inspect historical mapping for a changed owner and a renamed franchise. Verify the trophy from the prior winners bracket, including a missing or contradictory bracket. Reject any implied personal title for a replacement owner.
3. Inspect a completed game, pregame projection, live partial and league without a confirmed opponent. Verify the featured matchup is the closest comparable pregame game with a reproducible margin. Test when only one or zero qualify. Keep actual, projected, submitted and Best Ball scoring separate. On the assigned starter rows independently sum both sides by slot, count each player once, then reconcile the signed differences. Include FLEX, Superflex, negative, zero, missing, adjusted, uneven and duplicate rows. Check that the chart is withheld on incompatible inputs.
4. Check playoffs, byes, the lineup checklist and championship. In the disposable two-leg fixture recompute 145.50 + 99.50 and 165.25 + 62.75. Look for a 245.00 to 228.00 round with a 17.00 difference, separate weekly scores and no premature advancement. Verify the earliest affected kickoff and fallback in Eastern Time. Confirm the regular season and postseason remain distinct.
5. For Season Performance independently rebuild the matched-week mean, including the viewer, and the sample size from completed weeks. Verify incomplete weeks stay qualified and source scoring corrections survive. Inspect Weekly Coaching and historical records with and without pre-lock evidence. Reject any claim of verified improvement based only on hindsight. Check Competitive Window, picks, QB coverage, player replacements and the original strategic warnings. Compare one Front Office and Weekly Report detail to the source.
6. Inspect Manager Grades, cohort eligibility, ties, denominators, freshness, saved grades, missing evidence and the manager profile. Verify a missing grade does not become a penalty, a team assessment cannot become a grade and transactions stay with the appropriate manager and period. Inspect the unavailable, retry and limited-history states. Check history progress across the January rollover for an unrenewed league.
7. Match original fields, triggers and permissions using preservation.csv, interactions.csv and inherited-queue.csv. Challenge the four matched depth examples independently. Keep the 56 inherited open items and any other untouched variant explicit. Check PPG, missing versus zero, locked starters, exact picks, ranking persistence and the saved 1,166 trade on disposable data. Verify the +15.10 and −20.05 effects and seller obstacle with no implicit Trade requests. Check daylight changes, AM/PM, year and ambiguous dates.
8. Inspect 320×432, 375, 390, 430, tablet, desktop, landscape and enlarged text. Test tap, keyboard, VoiceOver where available, dark contrast, number wrapping, long names, broken images, safe areas, chart alternatives, focus and the bottom bar. Compare actual hierarchy and scrolling against the shipped 2370 and approved gallery. Record physical iPhone Safari separately with device, OS and orientation. Responsive Chromium alone cannot establish physical approval.

## Release and recovery checks

Verify PR #461, main, peeled immutable tag, merge tree, Render revision, readiness, liveness, served CSS and scripts, post-deployment errors and rollback. Independently download and hash the release assets against both certificates. Verify draft readback predates squash merge. Review both publisher checkouts for the 2370 rollback and PR #460 alias. Check actors, refs and source seals.

Inspect tools/validation/release_pair.py, release_stages.py, canonical.lock, docs/RELEASE_PROCESS.md and actual execution receipts. Verify the two failed capacity probes predate testing on the replacement lane and bind the correct source. Check healthy-local selection and rejection of application failures, assertions, OOMs, slow runs, duplicate/expired evidence and unauthorized revisions. Confirm reattachment avoids new dispatches. Compare the two original canonical archives for exact ordered tests, start and stop multiplicities, ten gates, sealed inputs, dependency lists, Python, Playwright, browser and base OS. Require separate workflow, runner and boot identities, 2 GiB, zero swap, two CPUs, full descendant accounting, zero OOM and cleanup. Check all supplemental originals, failed-attempt preservation, publisher regressions and cost bounds. PR #449 remains outside scope.

Return a concise release verdict, customer impact, device and source matrix, independent arithmetic, screenshot references, discrepancies by severity with reproduction steps, unresolved evidence, acceptance blockers and separate 8G/8H follow-ups. State which conclusions you could not verify. Never infer visual approval from successful automation.
