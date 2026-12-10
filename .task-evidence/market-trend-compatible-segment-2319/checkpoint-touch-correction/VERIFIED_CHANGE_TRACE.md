# Market trend compatibility replay

The released service validated every retained observation as a single series. The two DynastyProcess checkpoints lack a verified common scale with the later FantasyCalc prices and blocked the valid pair. The corrected service walks backward from the newest retained group of observations, stops at the first incompatible basis or conflict, and keeps excluded observations available for inspection.

| Prepared evidence | Build 2318 | Candidate build 2319 |
|---|---|---|
| October 20 and December 9 FantasyCalc observations (942 and 881 Market points) | −61.00 | −61.00 |
| Same pair plus two older DynastyProcess records | Change withheld | −61.00, October 20–December 9, using two of four checkpoints |
| Different newer current-quote basis | Current quote cannot anchor the history | Saved-only comparison remains dated and the current quote stays independent |
| Latest retained segment has only one compatible date | Change withheld | Change withheld with a specific explanation |
| Equal compatible prices on distinct dates | Zero | Zero |
| Preferred evidence has conflicting prices at one instant | Change withheld | Change withheld |

The two fantasy-football league formats in the saved Chromium fixtures are Day Traders Superflex and Granite 1-QB. Use their separately recorded 320px and 390px screenshots alongside the exact-source focused log. Those fixtures model the reported pair; the authorized production inspection returned HTTP 401. FantasyCalc’s public response could establish only its own current native number and HTTP retrieval time, so it was not used to reconstruct a DTOS price or an older observation.

The initial candidate used the prior “history-only” wording in one test assertion. Its four cases correctly withheld the current endpoint but failed that copy check. The corrected test verifies the displayed “saved prices only” explanation. Superseded local and hosted attempts are preserved separately. The first focused run on the final source also encountered a full executor filesystem while creating its screenshot directory. Clean, reproducible worktrees from completed DTOS releases were removed after verifying their commits and accessible copies. Original logs and archives were kept. The exact-source focused run was restarted with the same limits.

The shell’s GitHub credential temporarily returned 401 during hosted polling. The GitHub connector still identified the same running workflows. Normal Git and `gh` access recovered, and exact-head polling resumed using the original jobs.

The full local run on `e5acb41e` ran all 4,793 tests. Its one error was the 320px Full Market evidence swipe assertion. There was no cgroup OOM. The existing test accepted any positive scroll offset after synthetic touch. A matched baseline probe saw a positive offset before the touch began, while waiting for the preceding keyboard scroll to finish exposed a zero movement from the old synthetic call. The final test observes the end of each input, checks that the table starts at zero, and sends actual touch events through Chromium. All wheel, keyboard, touch, horizontal overflow, and desktop assertions remain. The app implementation and 2 GiB guard are unchanged from the first fully tested candidate.

[Original failed canonical run and source receipt](https://github.com/Richarddavis47/dtos/tree/d54a45a1c46331c05f00760a515ff24c8bbd9a4e/.task-evidence/market-trend-compatible-segment-2319/local-failed)
After moving the failed run to its own directory, two supplemental wrappers needed their output directories recreated. The original wrapper errors are retained. The exact-source 109-test pass and running canonical validation were reused.
