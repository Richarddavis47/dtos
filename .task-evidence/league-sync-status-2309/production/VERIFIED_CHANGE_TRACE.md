# Release 7 · League data status

Baseline v1.22.93 / build 2308, Render commit 6b8d1ac71b238ab2066332d3c1e94d00136507c5. Candidate 714505ed2c06065b56a6a41d38aa4e9e21ae96b4, tree 026a7354e7f30f0e253118b23d64dd0d3b1f1eb8.

| Screen or state | Build 2308 | Candidate |
|---|---|---|
| Home, queued update in Day Traders fixture | A general capacity notice and timestamp appeared without a direct route to an explanation of action readiness. | The league update is waiting for capacity. The previous timestamp stays visible and Review Sync Status opens the details. |
| Trade, same queued league | The league warning appeared apart from the Trade readiness check. | The league message explains that checking capacity for a new search is a separate step. In the matched fixture an explicit generated search got HTTP 200 while the refresh remained queued. |
| Market, cached or independently preparing | The shared preparation banner could conflict with a Market warning inferred from the retained league error. | The active league update is shared. Compatible prepared prices have their own status and date. |
| Settings, same league | The broad source/status panel did not distinguish an active attempt from the last successful update. | Sync Status presents saved, queued, active, failed, and no-data states using the active league only. The successful timestamp remains in place during a working update. |
| 320px Trade Builder, known navigation boundary | Existing contract requires the first asset to start above 900px. | The earlier candidate placed it at 945.47px. Moving the status below workflow controls restored 857.48px in the same shortest viewport replay. |
| Cold mobile recovery | Retry and safe recovery controls appeared in the first viewport. | An initial status layout pushed the retry button to 498.19px. Recovery controls now precede the shared status. The Sync Status link uses the same underlined, keyboard-accessible style on deferred and normal views. The original 320×432 keyboard/touch and height checks are retained. |
| Switching to another managed league | Separate published data was already maintained. | The 1-QB fixture shows its own date, phase and Market state. Home → Sync Status → Back restores Home. Visiting the pages issues no writes, provider calls or search in the replay. |

The two leagues in the browser capture are disposable fixtures. The production readiness endpoint was observed independently. The prepared owner journey has not been established by the available authorization. Physical iPhone/Safari remains open. Josh Allen's older-price evidence was outside this change and remains open.
