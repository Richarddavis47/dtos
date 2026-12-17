# DTOS Phase 2 correction and Phase 3 current completion checklist

**Overall: HELD.** The verified production baseline is v1.22.130 build 2345, commit `04cc36defb45348e0d9d27258f70fb1176463e5b`, tree `00b33cf9d9559ac7b8cae386ccf19888533ed4a6`. The proposed v1.22.131 build 2346 is in draft PR #435 at commit `bd8f000ed6c7a3e12b2d9bc578fc8e71582cf288`, tree `e113f470e4b579b0c45f1843dab74e05f5c7e089`. GitHub main still showed the baseline after the correction was pushed. Exact local canonical validation requires a working Cloud execution environment, and the guarded release requires that completed evidence.

- [Draft PR and current source](https://github.com/Richarddavis47/dtos/pull/435)
- [Last verified immutable production release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.130)
- [Full independent Scout prompt](https://github.com/Richarddavis47/dtos/blob/edacb680c990626acb92685a7ebfa2f34a51e2b8/.task-evidence/customer-experience-2346/cloud-recovery/SCOUT_HANDOFF.md)
- [Original before and after Trade replay, logs and screenshots](https://github.com/Richarddavis47/dtos/tree/e2fbf6165ceb3b0da6ca547202c40396ee6bbbad/.task-evidence/customer-experience-2346/working)
- [Broad matched sitewalk archives, screen index and SHA-256 checksums](https://github.com/Richarddavis47/dtos/tree/a1559feea068d59e88fadf9af480c7777627ccea/.task-evidence/customer-experience-2346/route-audit)
- [Earlier candidate route register, change list, original logs, captured failures and controls](https://github.com/Richarddavis47/dtos/tree/0cfd02cd6e63ae88729e0cdc01c9e54b62891962/.task-evidence/customer-experience-2346/weekly-report-candidate)

| Section | Status | Confirmed and outstanding |
| --- | --- | --- |
| 1. Phase 2 restoration | PARTIAL | Build 2345 reproduced five missing asset labels and a lost disclosure at 390px and 1280px. Corrected disposable replays show the five recorded prices, original pick franchise, totals, decision and effects with one Evaluate. Exact-final validation and complete legacy, account, market-change and handoff acceptance remain open. |
| 2. Product standard | PARTIAL | The main touched Trade, weekly and franchise views lead with decision, reason and action. The wider audit sampled each mapped page family, with remaining expanded and historical wording to review. |
| 3. Customer surfaces | PARTIAL | The registered route inventory contains 292 route-and-method sets, including 43 customer page method sets. The browser sitewalk covers 66 named families and states. Every dynamic state and viewport combination has not been exhaustively replayed. |
| 4. Plain English | PARTIAL | Translated observed raw terms and labels in the touched surfaces, including Difficult sell, Superflex, lineup and price evidence. Some legacy detail copy still needs review. |
| 5. Trade Center | PARTIAL | Raw Market gauge, package context and two-sided effects remain distinct in controlled review. The latest commit restores visible draft reassurance while a search or revision is pending. Both isolated Trade UX browser tests passed with that correction. Exact-final validation across all Trade workflows remains open. |
| 6. Home and lineups | PASS | Matched fixture verified two incoming starters and a 2.36-point improvement from 169.87 to 172.23, with the five linked slot moves and lock details preserved. Best Ball retains its separate guidance. This is fixture acceptance. |
| 7. Market and Franchise Value | PARTIAL | Detail views now expose compatible historical endpoints and dates. The controlled Allen cases reconcile −84 and −83 against different starting dates. The original live observations could not be recovered. |
| 8. Grades and Analysis | PASS | Controlled routes show dated assessments, eligibility for grades, the meaning of coverage and the difference between provider readiness and enough observations. Ungraded categories retain their missing-grade treatment. This is fixture acceptance. |
| 9. Missing data and errors | PARTIAL | Touched views distinguish missing projections, price gaps, saved source data, missing grades, empty reports and verified zeroes. Not every provider and error variant was independently reproduced. |
| 10. Phone-first quality | PARTIAL | Chromium captured 330 matched route-and-width states at 320, 375, 390, 430 and 1280px. The measured matched screens had no document-level horizontal overflow. Narrow Market dates and Trade target controls were corrected. The final source’s standing visual gate and physical Safari remain open. |
| 11. Navigation and first use | PARTIAL | Disposable connected account, linked leagues, exact pick, keyboard/touch and Trade Back were exercised. Full signed-in production and exhaustive state restoration across all routes remain open. |
| 12. Intelligence preservation | PARTIAL | Matched Trade and lineup results preserve arithmetic, directives, original identities and their warnings. The full exact-source canonical proof is incomplete. |
| 13. Permanent tests | PASS | Added matched browser and unit checks and recorded the standing presentation standard. Restored draft messaging and updated the visible-state checks while keeping draft, timing and scope assertions. |
| 14. Validation and resources | BLOCKED | A prior exact local run recorded eight subtest failures on missing pending-state reassurance. The corrected isolated browser replay passed two tests across the affected flows and widths. The Cloud executor disconnected before the corrected full local run. Final GitHub checks have begun. |
| 15. Guarded release and evidence | BLOCKED | The PR is draft. Build 2346 has no guarded publication or deployment receipts. The baseline was publicly verified. Signed-in owner inspection returned HTTP 401, and no physical iPhone Safari was available. |
| 16. Scope | PASS | The candidate is limited to Phase 2 restoration and Phase 3 customer presentation and display defects. |

## Current hosted runs

- [Linux Asset Market lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/50117582962)
- [Validation tooling](https://github.com/Richarddavis47/dtos/actions/runs/50117584329)
- [Product browser journeys](https://github.com/Richarddavis47/dtos/actions/runs/50117583023)
- [Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/runs/50117582988)

## Original failure excerpt

From `local-canonical/unittest-console.log` on predecessor `89464880d233bb20861abc5d6be3cd432515c8c8`. Batch 1 recorded eight subtest failures for Trade For, Shop, Recommended and revision at 390px and 1280px. The quoted lines are from the observed console, with a new formatting wrapper. Retrieve the original full console from the recovered workspace if it remains available.

```text
File "/app/tests/test_batch6_trade_ux.py", line 70, in test_generated_and_adjusted_offers_share_explanation_and_keep_proposal
    self.assertIn('proposal stays intact', page.locator('#trade-result').inner_text())
AssertionError: 'proposal stays intact' not found in 'Looking for trade offers…'
AssertionError: 'proposal stays intact' not found in 'Checking revised offers…'

Ran 500 tests in 655.826s

FAILED (failures=8)
```

The isolated browser replay on the staged draft-message correction reached the tests’ full review and adoption assertions. Its original console ended `Ran 2 tests in 17.722s` and `OK` in Chromium 151. The narrower test proves the changed interaction and is distinct from the final mandatory checks. The active Cloud terminal then stopped responding. Its recovery attempt timed out and the selected execution environment was reported unavailable.

## Resume without discarding evidence

1. Restore the selected Cloud execution environment and inspect its actual availability before launching anything. Compare PR head with `bd8f000ed6c7a3e12b2d9bc578fc8e71582cf288` and inspect `docker ps -a` and `/workspace/release2346/release/canonical-invocation.json`. The earlier local controller was associated with predecessor `89464880d233bb20861abc5d6be3cd432515c8c8`, container `d76dd0770a00cfb5132fd7ca9d395f4c0c936eaa978288aff79b96ede20503e4`. Preserve it as a separately failed or interrupted attempt according to the actual exit. Never change the checkout beneath an active validator.
2. Recover existing logs and artifacts, including the predecessor’s `local-canonical/unittest-console.log` and `tests.jsonl`, `/tmp/dtos-2346-trade-loading-first-directed-original.log`, the hosted jobs above and each archive’s source receipt. Archive the raw publisher preflight that ran before the sealed plan existed if it remains available. Its SHA-256 is `93a34068b88f7ad621e2bdf4c7fb88282a54456053452c80740cb8c39dfec5a0`. That preflight is distinct from final publisher testing.
3. Fast-forward the feature branch and reconcile it to the tree in this document. Enter the repository’s standard validation flow. Run the focused restoration and Trade UX cases and the unchanged local canonical harness under the real 2 GiB cap. The expected canonical population is 4,990 executions. Keep prior-source results and the separately reviewed responsive screenshots labeled with their original sources.
4. Recover the exact-source hosted runs from GitHub before launching any duplicate. Reconcile all 13 required jobs and 15 original archives, full local and hosted executions, resource/admission safeguards, and the current standing pixel evidence. The existing release workspace and staging scripts are described in the [earlier recovery instructions](https://github.com/Richarddavis47/dtos/tree/0cfd02cd6e63ae88729e0cdc01c9e54b62891962/.task-evidence/customer-experience-2346/weekly-report-candidate/RESUME.md). Refresh their source identity and compatibility receipts before reuse.
5. Finish the publisher controls and the guarded GitHub Actions release after all mandatory gates pass. Verify main, immutable attachments, ready production, actual response and static bytes against the exact application tree. Update the Scout status based on the available authorized live evidence.
