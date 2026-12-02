# Scout acceptance for League standings and Season History

Build 2296, v1.22.81, PR #385. Candidate `1c047c4440dc27ed7046a49b29f158603004d91a`, tree `c612509533a2df20bbb114fb254bdbe0fa7a6dc6`. Baseline v1.22.80 / build 2295 was `bb8476584f778e234b7dae33358a5f6f247f410d`.

| Surface | Before in the Day Traders replay | Expected after |
|---|---|---|
| League at the Week 12/13 source clock boundary | No head-to-head streak or rank comparison | Chase Bank shows L2 and rank 4 unchanged from Week 11. Ten teams have a movement comparison. The reporting week stays Week 12. |
| Season Archive | 60 completed matchups through Week 12 and no standings rows | The same 60 matchups plus ten standings rows through Week 12. The season is in progress. |
| Transactions and draft | Retained sources had separate coverage | The archive keeps available counts, recorded selections, and the source coverage disclosure. Missing retained data does not prove an empty period. |
| Final archive | Legacy recorded ordering could break an exact record/PF tie by roster ID | With a verified final league and full franchise inventory, ties remain tied. Verified postseason achievements are shown independently. |

The public native Day Traders sample was already on Week 13. The replay sets the league clock to its last scored Week 12 while retaining the Week 13 NFL clock and all original scores. This recreates the code path that suppresses streak and movement. The archive fixture compares both exact trees with the same public inputs. Its zero draft and transaction counts reflect which families were seeded independently for the replay.

## Run independently

1. Open League in an already prepared Day Traders account. Check the reporting week. Change the selected matchup week and check that the standings reporting week stays fixed. Compare Chase Bank’s last completed matchups and rank with the prepared Sleeper rows.
2. Open History and the active season. Verify standings order, wins, losses, ties and Points For match League. Check that the results, transactions and draft show retained coverage and that a missing week never looks like a score of zero.
3. In a disposable fixture, remove one matchup from a completed week. A supported streak on a different pair remains visible when its boundary is established. League-wide rank movement names the missing week. Try the second league and the league median fixture. A median game affects reconstructed standings, while streaks use head-to-head games.
4. In the archived final fixture, confirm the tied teams share their displayed interval and the independently verified champion remains visible. Check that the next season’s teams do not fill a prior missing archive.
5. Replay an original-franchise movement over a tier boundary with the pick already transferred. The tier and compatible price still follow the original franchise. An exact confirmed Sleeper slot supersedes the estimate.
6. Carry into Step 2 that build 2295 and this candidate show later unresolved classes with a generic year/round price and **no Early, Mid or Late estimate** until the class becomes the next one with applicable standings. The fixture includes a later-class provider tier quote and proves that it does not override the generic price early.

Compare the 320 px, 390 px and 1280 px Chromium captures. Both league contexts use prepared disposable data. The signed-in production access and real iPhone Safari check are separate from the native public replay and Chromium fixtures.
