# Validation attempts for PR 427

Published original files from superseded and failed attempts are in the separate prior-attempts archive. Check each manifest SHA-256. Never aggregate these counts with the release gates.

| Attempt | Disposition | Evidence |
| --- | --- | --- |
| Initial source checks | PASS | initial.log, 39 cases. |
| Report fixtures | FAILED | report-first.log, 10 cases, one absent inventory file and one incorrect expectation. The kicker and defense configuration scored 29 instead of the Superflex fixture's 27. Independently accounted for the additional two points and retained both assertions. |
| Corrected fixtures and initial layout | PASS | report-second.log, layout.log and preflight.log, 10, 11 and 54 cases respectively. The initial narrow rank badge could split. Verified the corrected rendering separately. |
| Superseded source 1e8e2e04 | INTERRUPTED | first-1e8e2e04 folder, local exit 143. The complete assignment arrived during validation. Neither this source nor its passed checks are used for release. |
| Superseded hosted runs | CANCELLED / PASS | Canonical 49618898904 and Product 49618898980 cancelled following the new push. Tooling 49618898935 and lifecycle 49618898995 passed on the old source. Original receipts in hosted-metadata. |
| Integration checks | PASS | outcomes-early.log and second-first.log, 16 and 37 tests. |
| Cross-league period test | FAILED | extended-initial.log, one error in 17. The test kept the old calendar after changing leagues. The application withheld incompatible results as required. |
| Corrected calendar fixture | PASS | period-revision.log, one test. preflight-new.log, 96 checks under 2 GiB. |
| Shared host focused check | FAILED | last-focused.log, seven setup errors in 50. Admission declined Trade evaluation with HTTP 503 at 5,809,074,176 bytes observed against the effective 2,147,483,648-byte limit. Fixture lookups then lacked an evaluation. |
| Isolated focused check | PASS | last-focused-container.log, identical 50 cases in a 2 GiB container. No resource or eligibility changes. |
| Hosted Product attempt 1 | FAILED | [Timeline install](https://github.com/Richarddavis47/dtos/actions/runs/49625518613/job/152832099836) stopped before the tests when the runner's Microsoft Ubuntu repository returned HTTP 403. Original log failed-hosted-job-152832099836-original.log, SHA-256 e6a7c2f9a4caee55fbd27d64bf81754401962c9d8733a2290a0632bb2bdac111. |
| Hosted Product attempt 2 | PASS | [Timeline retry](https://github.com/Richarddavis47/dtos/actions/runs/49625518613/job/152857938589). GitHub reran only the failed job. All seven Product job outcomes are successful. The six reused job timestamps were checked. |
| Final local monitoring | RECOVERED | The client disconnected during waits. Reattached to the verified still-running canonical container. See canonical-invocation.json and local-container-cleanup.json. |

Independent gate results and test identity comparisons are in OUTCOMES.md. The final checksums include fresh visual captures. The prior archive separately inventories images from nonfinal runs.
