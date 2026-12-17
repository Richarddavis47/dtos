# Phase 1 acceptance checklist

Baseline v1.22.128 build 2343, commit 3c1e34cf77d9f90ce473b1087cdd73be22d880ff. Candidate v1.22.129 build 2344, commit 26eb4626149b74f0884983a792dbe213024d6665, tree b1949a7ff98d2d6f9471100e4ec3e256bdafa816. PR #433 merged and deployed as 5e0f7c190794ac43e402c3be7773653fd83a5b50.

| Requirement | Result | Evidence and remaining check |
| --- | --- | --- |
| Verified baseline and next available identity | PASS | Baseline readiness, main, annotated tag and immutable release agreed. The new tag was unused before guarded preparation and was sealed at the deployed merge. |
| 1. Draft selections and roster capacity | PASS | Matched old selection with later trade suppresses false warning. A timed new selection still warns. IR, taxi, release, conflicting transaction and opposing roster controls passed. |
| 2. Shared week clock and explicit updating | PASS | Matched limited source clock, current same-season state, stored evidence dates, refresh states and stale search suppression. A delayed earlier observation cannot roll the NFL clock back. Old refresh form rejected before work. |
| 2. Cold/warm restoration and cross-league navigation | PASS | Disposable signed-in contexts and late responses covered. All exact hosted lifecycle jobs passed. Live owner access is tracked separately. |
| 3. Regular-season movement and Pick Watch | PASS | Recorded playoffs do not move standings cutoff past last regular-season week. Same exact ledger and canonical prices across fixture. Confirmed slots and missing results covered. Public source arithmetic independently reconciled all 14 watched picks, unchanged from Weeks 12 to 13. |
| 4. Coaching by verified format | PASS | Same evidence displays Best Ball coverage, conventional lineup action or an unconfirmed format as appropriate. Official results and analytical comparisons retained. |
| 5. Current and historical franchise names | PASS | Cold matching membership keeps the verified name. A compatible current roster that explicitly lacks a verified name does not use an older alias. Current headings use prepared identity, historical records keep original aliases. Changed owner and cross-account fixtures withhold mismatched names. |
| 6. Source and arithmetic contracts | PASS | Sleeper and canonical Market sources retained. No new history database or Sleeper writes. |
| 7. Responsive presentation | PASS | Thirty matched Chromium screenshot pairs and primary action at 320, 375, 390, 430 and desktop. The standing review compared 76 original screenshots. Sixty-four match immutable build 2343 pixels and 12 changed screenshots were inspected. The 320px roster starts at 523px. |
| 8. Hosted canonical, Product Browser, tooling and lifecycle gates | PASS | All 13 jobs passed for the exact candidate. Canonical completed 4,984 executions and Product Browser counted 1,106 tests. All 15 original native archives matched their recorded SHA256 values. The previous failure is preserved separately. |
| 8. Exact full local canonical | PASS | All ten gates and 4,984 executions passed. Executed test identities and counts match the hosted original. The enforced cgroup was 2 GiB and there were no OOM events. |
| 8. Supplemental local, memory and publisher gates | PASS | All native supplemental checks and 184 publisher controls passed. Exact-source guarded prepare and publication succeeded. |
| 8. Trade integrity controls | PASS | Exact canonical and native browser runs confirm the rejected Burrow package remains evaluable, valid star-for-star and rebuilding controls remain supported, preferences and drafts remain isolated and the closed-deadline Calculator remains usable. |
| 9. Guarded publication and deployed identity | PASS | Deployed commit `5e0f7c190794ac43e402c3be7773653fd83a5b50` has the exact validated tree. All 23 immutable attachment hashes, public smoke and static bytes were independently verified. |
| 9. Owner read-only production | BLOCKED | Configured inspection returned HTTP 401. Disposable fixture and public Sleeper evidence are separate. |
| 10. Accessible evidence and independent Scout handoff | PASS | [Scout task and evidence](https://github.com/Richarddavis47/dtos/tree/8bf3d1879c8e335108a29c4351f466a69085e5b5/.task-evidence/league-accuracy-2344/candidate). Original logs, screenshots and SHA256SUMS are attached to the immutable release. |
| 10. Physical iPhone Safari | BLOCKED | Chromium coverage is available. Physical Safari remains separate. |
| 11. Phase 1 only | PASS | Changes address data accuracy, league clock, playoff references, coaching or identity. |
