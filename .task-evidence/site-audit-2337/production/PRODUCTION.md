# Build 2337 production verification

Use this report with [the requirement checklist](task-evidence/OUTCOMES.md), [the signed-out browser observations](live-public-demo-smoke.json), [the immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.122), [the independent Scout task](SCOUT_HANDOFF.md) and [SHA-256 checksums](SHA256SUMS).

| Requirement | Result | Evidence |
| --- | --- | --- |
| 16. Guarded publisher controls | PASS | 184 local tests. Both action artifacts independently retrieved and digest-checked. [Preparation](https://github.com/Richarddavis47/dtos/actions/runs/49560551510) and [publication](https://github.com/Richarddavis47/dtos/actions/runs/49561754343). |
| 16. Release | PASS | [PR 426](https://github.com/Richarddavis47/dtos/pull/426). Candidate `99eebc683d9c0df3ca1902123a276c3255dd1213`, production `5ee9edd052963a7ba887579b9816697db7c5516c`. Both have tree `6ea3124878fcc1c178c41a9dddd6305bcc68e1ec`. Tag, merge and deployed identity verified. See production-final-original.json for all 23 release attachment URLs and digests. |
| 16. Public production | PASS | Render ready, six static resources identical to source, nine private routes protected. All three Welcome examples and account forms checked at 320, 390, 430, 1280 px in Chromium using read-only requests. |
| 16. Signed-in production | BLOCKED | Authorized owner session absent. Access observations {'/api/inspect/live/health': 401, '/api/my-dtos': 401}. This cannot establish any upstream gap or owner history recovery. |
| 16. Evidence publication | PASS | Original evidence, reviewer instructions, checksums and release receipts available. Independent acceptance is open. |
| Physical Safari | BLOCKED | No physical iPhone session attached. |
 
The ledger covers requirements 1–16 and the customer-facing examples before merge. This report supplies the result for its pre-merge publication row. All screen captures and examples used for writes are disposable. No private owner account data is included.
