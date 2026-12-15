# DTOS v1.22.123 / build 2338 production verification

Use [the checklist and worked examples](task-evidence/OUTCOMES.md), [the independent Scout task](SCOUT_HANDOFF.md), [the immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.123) and [checksums](SHA256SUMS). This receipt updates the prepublication rows for requirements 1, 18 and 19.

| Check | Result | Evidence |
| --- | --- | --- |
| Guarded release | PASS | 184 publisher tests locally. [Preparation](https://github.com/Richarddavis47/dtos/actions/runs/49658239993) and [publication](https://github.com/Richarddavis47/dtos/actions/runs/49659065509). Action artifacts retrieved and digest-checked. |
| Source identity | PASS | [PR 427](https://github.com/Richarddavis47/dtos/pull/427). Candidate `761e51efcd0af3fe80a7af367ff18c8c5d41d94d`, deployed commit `723e12c9d93c28c5399688862c9830518b55830f`, identical tree `18bc206859020e0ec03a583ae8e66b0b3cf1f337`. See [release receipt](production-final-original.json) including 23 immutable attachments. |
| Public production | PASS | Ready, 6 [assets matched bytes and 13 private routes protected](production-static-verified.json). See [Welcome demos and account pages](live-public-demo-smoke.json). |
| Owner production | BLOCKED | [Read-only access results](owner-browser-observation.json) {'/api/inspect/live/health': 401, '/api/my-dtos': 401}. No private records retrieved or modified. This is not evidence of missing league history. |
| Physical Safari | BLOCKED | Chromium emulation only. |
| Independent handoff | PASS | Screenshots and original logs are supplied. Independent user acceptance is still needed. |

## Final disposition by requirement


| Requirement | Status | Result and boundary |
| --- | --- | --- |
| 1. End-to-end ownership | PASS | Candidate, guards, merge, publication, smoke checks and Scout handoff completed. Private and device acceptance limitations below. |
| 2. Manager intelligence | PASS | Integrates the existing grades and profile. Limits claims to observed decisions and matching franchise records. |
| 3. Reuse and inventory | PASS | [Metric inventory and source review](https://github.com/Richarddavis47/dtos/blob/761e51efcd0af3fe80a7af367ff18c8c5d41d94d/docs/MANAGER_REPORT_CARDS.md). Each registry key checked exactly once. No replacement engine. |
| 4. Report card | PASS | Six sections with dates, source period, current direction where supported, category evidence, comparison sizes and qualified high/low findings. An activity count cannot substitute for a grade. |
| 5. Scoring | PASS | Existing weighted formula, contributing measurements, configuration and historical snapshots preserved. New comparisons require matching input coverage. No new composite. |
| 6. Trading | PASS | Unique sides, date-qualified historical values, process ratings, mature follow-up counts, acquired and actual recipient production, subsequent packages, retention and capital facts. Detailed conversions and later valuations stay in the linked history. No hindsight profit or intent inferred. |
| 7. Draft | PASS | Exact pick and original franchise where mapped, credited selector where established. Matched class, round, weeks and optional draft position group. The median describes peers, without implying equal pick cost. Missing historical slot price blocks a value conclusion. |
| 8. Waivers and free agents | PASS | Completed acquisitions, known FAAB, zeroes, starts, measured periods, later proceeds, release hindsight and separate returns. No unsupported ROI. |
| 9. Lineup | PASS | Regular season starter production, consistency, slot comparisons, latest supported week, partial alternatives, pregame comparison when available, separate playoff additions. No coaching grade from Max PF or best ball. No added historical weeks claimed. |
| 10. Asset management | PASS | Current and prior compatible Neutral snapshots, share, aged roster sample, concentration and draft-capital movement. Existing position and conversion details remain in Franchise Value. No credit for a recovered price or all passive movement. |
| 11. Competitive results | PASS | Records, finishes, final rounds, titles, recent like-size direction and current scoring against the league. Older success does not predict today's window. |
| 12. League comparison | PASS | Compare managers by area and available period. Selected league, own franchise, ties, matched ranks and linked reports. Three-season and annual options depend on the underlying annual records. No uniform career coaching grade. |
| 13. Partner history | PASS | Recorded package, position, timing, first-round, age and relationship observations where present. Franchise patterns and manager counts stay separate. No change to offer scoring. |
| 14. User experience | PASS | Controlled mobile and desktop journeys and pixel inspection. See visual notes below. |
| 15. Weekly Coaching selector | PASS | Independently reproduced browser restoration on 2337. Report controls now honor server-selected dates on traversal, without changing official scores or unsubmitted choices while editing. |
| 16. Sources and performance | PASS | Bounded reads, no additional provider feeds or independent cache. Existing FOIS payload gains annual summaries. Measured records below. |
| 17. Acceptance | PARTIAL | Deterministic and browser controls passed on disposable data. Real signed-in and physical-device confirmation remain separate. |
| 18. Validation and release | PASS | All mandatory release checks passed, immutable artifacts verified and 723e12c9d93c28c5399688862c9830518b55830f deployed. |
| 19. Handoff | PASS | Original logs and manifests in release assets, visual and numerical examples here, full independent acceptance instructions attached. |
| Signed-in production | BLOCKED | Read-only probes returned {'/api/inspect/live/health': 401, '/api/my-dtos': 401}. No owner writes. |
| Physical iPhone Safari | BLOCKED | Mobile Chromium only. No physical device attached. |

