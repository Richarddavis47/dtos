# First actionable Trade week

## What changed

The old review always led with the projection publication’s current week. The candidate keeps that publication identity for provenance and chooses each team’s first full-package planning week for the verdict and lineup headline. The resolver uses the prepared Sleeper league settings, scoring-bound matchup rows, recorded NFL kickoffs and the recorded submitted slots where they are needed. A partial team score alone never moves the week.

| Controlled Win Now replay | Build 2309 | Build 2310 candidate |
| --- | --- | --- |
| Day Traders Superflex, Bijan for Burrow | Week 13, −10.00 you / +7.00 partner. Recommendation unavailable. | Week 14, +18.00 you / −19.00 partner, both provisional. Counterparty limited. |
| Same trade plus exact 2029 third `2029-R3-2`, originally Runaway McBride | Week 13, −10.00 / +7.00. Not worth it. | Week 14, +18.00 / −19.00, both provisional. Counterparty limited. |
| 1-QB control, package with the same 2029 third identity | Week 13, −12.00 / +10.00. Not worth it. | Week 14, +16.00 / −14.00, both provisional. Counterparty limited. |

Neutral Market totals remained 821 → 773 without the pick and 821 → 973 with the pick. The old Week 13 projection remains available under “earlier scenario only” and stays outside the verdict. None of these four versions qualified as a bilateral recommendation on the candidate.

## What established the change

Public native Sleeper data showed Week 13 still open, Week 12 the most recent league-scored week, a Week 13 trade deadline, no review delay and Week 14 as the start of playoffs. Bijan Robinson and Joe Burrow had recorded individual Week 13 scores of 15.20 and 10.24 respectively. Both had already played before a new offer could move them. Under Sleeper’s rules, those appearances and points stay with their original teams for Week 13. The trade must be accepted before the Week 13 deadline, which closes after the last NFL game of that week. A later fixture week is a planning window subject to that deadline and processing. DTOS keeps the playoff opponent pending until the bracket is verified. It still displays supported roster effects.

The matchup settings, player scores and exact pick ledger were read from public Sleeper endpoints. The replay used synthetic rosters and projections with this timing shape and the previously recorded Neutral price amounts. The phone images show responsive Chromium. There was no signed-in production owner session or physical iPhone Safari available.

- [Sleeper’s player treatment during a weekend trade](https://support.sleeper.com/en/articles/3351190-how-could-a-weekend-trade-impact-my-team)
- [Sleeper trade deadline](https://support.sleeper.com/en/articles/2435411-when-is-my-trade-deadline)
- [Sleeper processing and review period](https://support.sleeper.com/en/articles/3188802-how-to-trade)
- [Prior exact-pick Market trace](https://github.com/Richarddavis47/dtos/blob/4cc0e05f2afb541d053ca5ac6bdb8fb2cc2c5852/.task-evidence/custom-price-recovery-2305/replay-2304.json)

## Restored review check

The superseded hosted Public Welcome Browser job ran 423 tests and failed four widths of the restored Trade Review journey. The current-week number (6.31) survived, but shared JavaScript had replaced its “Current week” label even when the evaluation had no shifted week. The corrected review retains that label and names the actual week for shifted assessments. The same existing preview, reload and adopt test passed with all eight subcases, and its original assertions are unchanged. The failing hosted log and artifact are preserved separately.

- [Superseded failing Public Welcome Browser job](https://github.com/Richarddavis47/dtos/actions/runs/47898968587/job/146909049784)

## Incomplete manual evaluation label

The 4,758-test local run on `03710eefd9ec9d961342d119959c3f106819865b` had a single failure. The legacy incomplete Trade Center preview lacked timing evidence and displayed “First week assessed” in place of “Selected week.” The corrected headline preserves the original label for records without timing. Explicitly analyzed timing still identifies the week. The original browser assertion, all seven new timing regressions, and the restored review control passed together under 2 GiB before the exact-source rerun.

- [Original failed local run and console](https://github.com/Richarddavis47/dtos/tree/7c3358d80c7b24d42fcfe4131422e7d25eece80b/.task-evidence/trade-actionable-week-2310/local-failed)

## Browser timeout race

The 4,758-test local run on 10245ca833a16a299ef0956f934297c9a7fb15e3 recorded one error. The real timeout browser test failed on its fourth viewport with an empty response barrier. The first three viewports sent and retried their requests. The fourth reached Trade readiness with 877,973,504 bytes in its 2 GiB cgroup, then produced no Generate admission or HTTP POST before timing out. There were no OOM events. The original trace and log are in the [archived local attempt](https://github.com/Richarddavis47/dtos/tree/ebe249757f09a88df25fd04c3ab11b3ef035094f/.task-evidence/trade-actionable-week-2310/timeout-local-failed).

The controlled replay introduced the same 125 ms dispatch delay in both candidates. The old test reproduced the empty barrier. The corrected test processes Playwright events until the server records its successful response, then expires the browser timer while the response is still held. The corrected replay passed at all four original widths, including the late-response and explicit retry checks. The production 120,000 ms deadline and original behavior assertions are unchanged. In the same Superflex and 1-QB timing fixture, all four offer decisions and price totals were identical after the test-only correction.
