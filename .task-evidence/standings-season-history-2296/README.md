# League standings and Season History evidence

The public Sleeper replay compares build 2295 and the candidate on the same scores. Its fixture clock reproduces a one-week lag at the Week 12 to Week 13 transition. This is independent of the signed-in production access check.

The archive draws current standings from prepared Sleeper roster results. The weekly results, transaction coverage, draft coverage and postseason achievements keep their own evidence. The source identity and patch are included alongside the replay and focused results.

The guarded release requires completed exact-source local and hosted evidence. Refer to PR #385 for its current state.

The exact candidate passed 4,726 tests and all ten local canonical gates under the 2 GiB limit, with no OOM events. The unedited gate console, source and memory receipt, and checksums of the original local archive are under `local-validation/`. The public fixtures also include a 69-test focused run and captures from both league contexts.
