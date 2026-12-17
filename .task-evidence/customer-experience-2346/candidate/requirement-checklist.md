# DTOS Phase 2 correction and Phase 3 checklist

Production baseline v1.22.130 build 2345 at `04cc36defb45348e0d9d27258f70fb1176463e5b`, tree `00b33cf9d9559ac7b8cae386ccf19888533ed4a6`.
The current PR candidate is `e12e99992fa89c27e69ce96d5a8014fc1b37b4b1`, tree `f703322f98f9b70777384a15ed438004f418310b`, intended for v1.22.131 build 2346.

The status reflects the evidence available to date. Mandatory release gates remain separate from fixture and source-inspection acceptance.

- [Draft PR #435](https://github.com/Richarddavis47/dtos/pull/435)
- [Immutable production baseline](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.130)
- [Original defect reproduction and controlled before/after screenshots](https://github.com/Richarddavis47/dtos/tree/e2fbf6165ceb3b0da6ca547202c40396ee6bbbad/.task-evidence/customer-experience-2346/working)
- [Route register, broad before/after screenshots, viewport index and original browser logs](https://github.com/Richarddavis47/dtos/tree/a1559feea068d59e88fadf9af480c7777627ccea/.task-evidence/customer-experience-2346/route-audit)

| Section | Status | Evidence and limitations |
| --- | --- | --- |
| 1 | PASS | The capped baseline replay reproduced all five missing names and the absent price disclosure. Corrected fixture restores both package totals and individual prices through contextual Back, refresh, and browser Back and Forward. It records one Evaluate and no discovery. Recorded values and stale safeguards have matched fixture checks. |
| 2 | PASS | Core Trade and lineup cards lead with the decision or action, impact, and visible risk. Supporting details continue to expand. |
| 3 | PARTIAL | The registered methods and 43 customer page methods are mapped. The 66-family walk samples major rendered states, and focused tests exercise additional dynamic states. Every possible state permutation has not been replayed at every width. |
| 4 | PARTIAL | Confirmed implementation phrases were translated on touched customer surfaces. Other legacy evidence disclosures still use technical language, so the pass does not claim a completely jargon-free site. |
| 5 | PASS | The original raw-value gauge and recorded package details are distinct. The shared review leads with both teams’ costs and main concern. Explicit review, revision and year-round Calculator paths remain. |
| 6 | PASS | The controlled five-slot case shows two actual substitutions and a 2.36-point gain. Linked moves and lock history stay visible on expansion. Urgency and Best Ball behavior remain format-aware. |
| 7 | PARTIAL | Market and Player Details show compatible endpoints and dates. Case arithmetic was verified independently. The audited live Allen observations were not available for signed-in read-only inspection. |
| 8 | PASS | Grades display period, current or saved status, available dimensions and missing grade reasons. Market, Custom and Calibration counts explain what has usable history. |
| 9 | PARTIAL | The audited price, projection, commissioner and source-health gaps distinguish missing observations, stale evidence, completed empty periods and true zeroes. Not every provider-specific state was independently reproduced. |
| 10 | PARTIAL | Chromium captures cover 320, 375, 390, 430 and 1280px. No matched screen had document-level overflow. Separate standing browser checks cover the 600px roster rule. Physical iPhone Safari remains an independent check. |
| 11 | PASS | Fixtures exercise sign-in destinations and connected league navigation, exact-pick links, contextual Back, account isolation and restored trade and draft context. New screenshots cover the linked account and exact pick. |
| 12 | PASS | The matched trade and lineup calculations replay unchanged after presentation changes. Market history exposes recorded endpoints and does not reprice assets; provider and league qualification are unchanged. Exact canonical confirmation remains mandatory. |
| 13 | PASS | Four additional focused regressions and the permanent presentation standard cover asset restoration, dates, internal wording and linked substitutions; existing tests were matched to the revised display and retain their behavioral assertions. |
| 14 | PARTIAL | Capped focused and broad fixtures collected original evidence without changing the 2 GiB or admission controls. Exact local and hosted canonical, resource and publisher controls remain mandatory. |
| 15 | PARTIAL | The draft PR and release baseline are verified. The candidate remains unpublished until every mandatory release requirement is reconciled. Signed-in production offered no authorized access in this session. |
| 16 | PASS | Changes stay within Phase 2 restoration and Phase 3 customer experience. |
