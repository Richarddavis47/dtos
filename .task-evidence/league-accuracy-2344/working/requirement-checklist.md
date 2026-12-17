# Phase 1 acceptance checklist

Baseline v1.22.128 build 2343, commit 3c1e34cf77d9f90ce473b1087cdd73be22d880ff. Candidate v1.22.129 build 2344, commit 26eb4626149b74f0884983a792dbe213024d6665, tree b1949a7ff98d2d6f9471100e4ec3e256bdafa816. Draft PR #433.

| Requirement | Result | Evidence and remaining check |
| --- | --- | --- |
| Verified baseline and next available identity | PASS | Readiness, main, annotated tag and immutable release agree. Proposed tag is unoccupied. |
| 1. Draft selections and roster capacity | PASS | Matched old selection with later trade suppresses false warning. A timed new selection still warns. IR, taxi, release, conflicting transaction and opposing roster controls passed. |
| 2. Shared week clock and explicit updating | PASS | Matched limited source clock, current same-season state, stored evidence dates, refresh states and stale search suppression. A delayed earlier observation cannot roll the NFL clock back. Old refresh form rejected before work. |
| 2. Cold/warm restoration and cross-league navigation | PARTIAL | Signed-in fixture contexts and late responses covered. Exact hosted lifecycle and production observations remain. |
| 3. Regular-season movement and Pick Watch | PASS | Recorded playoffs do not move standings cutoff past last regular-season week. Same exact ledger and canonical prices across fixture. Confirmed slots and missing results covered. Public source arithmetic independently reconciled all 14 watched picks, unchanged from Weeks 12 to 13. |
| 4. Coaching by verified format | PASS | Same evidence displays Best Ball coverage, conventional lineup action or an unconfirmed format as appropriate. Official results and analytical comparisons retained. |
| 5. Current and historical franchise names | PASS | Cold matching membership keeps the verified name. A compatible current roster that explicitly lacks a verified name does not use an older alias. Current headings use prepared identity, historical records keep original aliases. Changed owner and cross-account fixtures withhold mismatched names. |
| 6. Source and arithmetic contracts | PASS | Sleeper and canonical Market sources retained. No new history database or Sleeper writes. |
| 7. Responsive presentation | PASS | Matched staged Chromium screenshots and primary action at 320, 375, 390, 430 and desktop. Restored shared shortcut styles and removed duplicate stale status after actual pixel review. |
| 8. Exact full and hosted gates | BLOCKED | New exact candidate runs are required. Prior hosted canonical completed 4,984 executions with one failure, preserved separately. Existing guards, assertions and limits remain enforced. |
| 8. Trade integrity controls | PARTIAL | Existing protected journeys are present in exact final validation. Full native checks and publisher gates remain in progress. |
| 9. Guarded publication and deployed identity | BLOCKED | PR #433 remains held pending mandatory checks. |
| 9. Owner read-only production | BLOCKED | Configured inspection returned HTTP 401. Disposable fixture and public Sleeper evidence are separate. |
| 10. Accessible evidence and independent Scout handoff | PARTIAL | Provisional evidence and explicit verification steps retained. Immutable files require publication. |
| 10. Physical iPhone Safari | BLOCKED | Chromium coverage is available. Physical Safari remains separate. |
| 11. Phase 1 only | PASS | Changes address data accuracy, league clock, playoff references, coaching or identity. |
