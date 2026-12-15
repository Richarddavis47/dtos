# Build 2336 production verification

Use this report with [the requirement checklist](task-evidence/OUTCOMES.md), [the signed-out browser observations](live-public-demo-smoke.json), [the immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.121), [the independent Scout task](SCOUT_HANDOFF.md) and [SHA-256 checksums](SHA256SUMS).

| Requirement | Result | Evidence |
| --- | --- | --- |
| 11. Guarded publisher controls | PASS | 184 local tests. Both action artifacts independently retrieved and digest-checked. [Preparation](https://github.com/Richarddavis47/dtos/actions/runs/49457962070) and [publication](https://github.com/Richarddavis47/dtos/actions/runs/49458679271). |
| 12. Release | PASS | [PR 425](https://github.com/Richarddavis47/dtos/pull/425). Candidate `607f71aaadb0c0d765ceb17c0ad68a3562f27f6c`, production `fde9113b40bceed69f2d3469cf0d9100bae50e92`. Both have tree `25033e45776c3fb6ece39b3c48f6b37c14735ffa`. Tag, merge and deployed identity verified. See production-final-original.json for all 23 release attachment URLs and digests. |
| 12. Public production | PASS | Render ready, six static resources identical to source, nine private routes protected. All three Welcome examples and account forms checked at 320, 390, 430, 1280 px in Chromium using read-only requests. |
| 12. Signed-in production | BLOCKED | Authorized owner session absent. Access observations {'/api/inspect/live/health': 401, '/api/my-dtos': 401}. This cannot establish any upstream gap or owner history recovery. |
| 13. Evidence publication | PASS | Original evidence, reviewer instructions, checksums and release receipts available. Independent acceptance is open. |
| Physical Safari | BLOCKED | No physical iPhone session attached. |
 
The ledger covers requirements 1–11 and the customer-facing examples before merge. This report supplies the result for its pre-merge publication row. All screen captures and examples used for writes are disposable. No private owner account data is included.
