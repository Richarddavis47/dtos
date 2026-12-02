# Scout handoff for Home, Manager Grades and diagnostics

Candidate `8dd9bb5aa2e068c82c22fac204c597b2856f1516` and source tree `0a7d8419ab4d91f9fc2776d5b2f114bdebd53ec4`. Starting production was v1.22.78 / build 2293 at `a2ef091d98e725ee96d1b4c964790737ac4ec542`. PR #383 proposes v1.22.79 / build 2294.

| Screen and case | Prepared evidence | Before | Corrected result | Remaining gap |
|---|---|---|---|---|
| Home → Do this first, publication changes mid-read | The authenticated route checks source identity during the prepared read and returns HTTP 409 if that publication changes. A browser transport fixture emits that exact status. | The released client used the generic brief failure state. | Home clears the expired action cards and reports “Team data changed,” with the existing way to check again. Opening Home issues no Trade search. | Compare this separately with a successful empty read, insufficient evidence and a 503. |
| Home priority and Front Office details | A controlled earlier conditional backup and a confirmed, still actionable urgent lineup issue plus prepared offer evidence. | Confirmed priority and Back worked in the existing flow. | The confirmed action stays first, an expired action drops out and qualified surviving actions stay visible. The supporting disclosure and contextual links remain accessible. | No missing projection or source record is inferred. |
| Manager Profile | A readable saved assessment and malformed older archive deltas in a real repository. Four different malformed paths are exercised. | Earlier history prevented the whole profile from opening. | The saved assessment opens with RETAINED / NOT REVALIDATED and a warning about unverifiable earlier grades. | The corrupt timeline and complete-history APIs are still withheld. The database is untouched. |
| Settings → Source health | Prepared Sleeper coverage matches league, season and week. Prepared Market sources separately record refresh outcome and count. | The unscoped registry could omit the selected league’s checked period and show private provider diagnostics. | The same selected week can show a checked empty period, incomplete preparation, a missing source list, conflicting evidence, or an unsuccessful refresh with retained evidence. A supported zero remains visible. | An unprepared or conflicting period provides no proof of zero activity. Account/league data is never borrowed. |
| Historical decisions and eventual outcomes | Retained FOIS facts, pre-decision source evidence and separately labeled outcomes. | Existing evidence and revalidation rules remained useful. | Preservation checks exercise those rules and authenticated read boundaries. | Current values and later outcomes cannot fill missing contemporaneous evidence. |

## Independent acceptance route

1. In an already prepared Day Traders context, open Home. Follow “Do this first” where a supported action exists. From supporting Front Office details, open a prepared Trade preview and return to the originating view. Confirm there is no automatic offer search.
2. Use the disposable browser fixtures to compare a checked empty brief, insufficient evidence, hard failure and a source-generation change. Confirm the last one shows “Team data changed” and clears obsolete cards. Repeat at 320px and 390px, including keyboard activation. With the earlier conditional backup present, confirm an actionable urgent confirmed issue comes first.
3. Inspect Manager Grades and open a Manager Profile. In the malformed-archive fixture, confirm the retained current assessment opens while the earlier grades are withheld. In the intact fixture, check that historical decisions and later results are still separately labeled.
4. Open Settings → Source health. Use the checked-empty Week 9 fixture and its failed-refresh, inconsistent rows and missing period controls. Compare with a second differently scoped preparation. Check the explicit zero Market count and that raw provider diagnostics remain outside the view. Test account boundaries with the independent authenticated fixture.
5. Compare the responsive Chromium captures at 320, 375, 390 and desktop. Treat the disposable account fixtures and public production readiness as separate evidence. The baseline semantic inspection returned HTTP 401. A signed-in prepared owner journey and physical iPhone Safari require independent access.

Read-only Sleeper receipts preserve the public source observations separately. The Week 9 endpoints returned eight rows for Day Traders and 28 for Arkham, which has different starter positions. Day Traders’ historical predecessor returned an empty Week 0 list. None of these public requests establishes what a signed-in DTOS league had prepared.

At 320px the existing Manager Profile rank tile can clip part of “insufficient” in its large heading. The executive summary and evidence explanation remain readable, and the new earlier-grade warning fits. The tile’s markup and styling are unchanged in this update.

The evidence set includes original controlled runs, the exact candidate patch and SHA-256 manifests. Check the guarded release attachments for original local and hosted gates and the separate prior attempts archive.

For an independent repository replay, use the release tree or the exact candidate and run these existing authenticated fixture tests with Chromium:

```sh
python -m unittest -v \
  tests.test_front_office_brief_http \
  tests.test_front_office_brief_browser \
  tests.test_fois_delta_integrity \
  tests.test_fois_final_trust_browser \
  tests.test_scoped_source_health
```

The browser transport test controls the 409 response. The separate HTTP test exercises the real publication fence that causes it. The Manager Profile replay uses a discarded SQLite fixture, and its API and database-integrity assertions are independent of the HTML handling.
