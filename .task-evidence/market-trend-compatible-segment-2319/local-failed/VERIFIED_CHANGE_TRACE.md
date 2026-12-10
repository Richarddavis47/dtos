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
