# Scout handoff · Release 7

DTOS v1.22.94 / build 2309  
Validated candidate `714505ed2c06065b56a6a41d38aa4e9e21ae96b4`  
Validated source tree `026a7354e7f30f0e253118b23d64dd0d3b1f1eb8`  
Production baseline v1.22.93 / build 2308, commit `6b8d1ac71b238ab2066332d3c1e94d00136507c5`

## What to compare

| Where | Build 2308 | Build 2309 candidate |
|---|---|---|
| Home with an update queued | General capacity notice without a direct explanation of which actions can still work. | Clear queued message, last successful update and a link to Sync Status below the main shortcuts. |
| Trade with the same cached league | The refresh warning and action-specific capacity check appeared separately. | Shared league status explains that Trade checks the saved evidence and available capacity when a search starts. The fixture's explicitly started search got HTTP 200 and the league update remained queued. |
| Market with prepared or preparing prices | Old league errors could be shown as a Market warning. | League update and compatible Market price preparation have independent status. Preserved quotes keep their own source dates. |
| Settings | General app and data-source information with no explicit refresh phase. | Active league and last successful update, followed by what saved evidence can support and which action requires its own check. |

The last successful update stays put during an active attempt, even when the working timestamp changes. A queued update and an earlier failed update can appear together in the detailed view. Cold Sync Status reads neither acquire a runtime nor request a provider update. Regular reads retain their existing application admission behavior.

## Independent acceptance

1. In an already prepared league, open Home and note the league name, phase and last successful update. Select **Review Sync Status**. Confirm that league update, Market preparation and Trade search are explained separately. Use **Back to Home** and confirm the same league is selected.
2. Open Trade and Market and compare the league update date and phase. Do not start a search for this smoke journey. The controlled replay deliberately started one search separately to prove that a queued refresh can coexist with normal admission.
3. Verify a second already prepared league shows its own timestamp. In the 320px viewport open Trade Builder and check that the offer controls come before the status message.

## Evidence

- 66 focused checks passed with the 2 GiB limit. The original 320×432 Trade journey put the first asset at 857.48px versus the unchanged 900px limit. On the cold league recovery page the retry button ends at 349.19px in the unchanged 432px viewport. Both earlier hosted failures, at 945.47px and 498.19px respectively, are preserved separately.
- 4,751 local tests and all ten canonical gates passed at exactly 2 GiB. Kernel peak 1,556,516,864 bytes. Original console SHA-256 `893398c752df29e1de16ba7f0c95fcd2e28153ef0874b63ca47304d680f4782e`.
- All 13 required hosted jobs passed, including the canonical suite and 1,100 Product Browser tests. GitHub-hosted workflow originals and exact-source local originals are part of the guarded archive.
- [Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/runs/47814456135)
- [Product browser journeys](https://github.com/Richarddavis47/dtos/actions/runs/47814456244)
- [Validation tooling](https://github.com/Richarddavis47/dtos/actions/runs/47814456069)
- [Linux Asset Market lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/47814456137)
- Paired 320px and 390px captures and the original focused logs are available in the exact-source [evidence checkpoint](https://github.com/Richarddavis47/dtos/tree/b43434d93d070ccf1572d77ef718e4975861ae3e/.task-evidence/league-sync-status-2309/checkpoint). The immutable release carries the original local and hosted validation, prior attempts, and checksums.

## Acceptance limits

Responsive browser validation uses Chromium fixtures modeled on Day Traders Superflex and a separate 1-QB league. The production baseline was seen on Render. The available read-only inspection credential returned HTTP 401 and an existing signed-in browser could not be accessed. Physical iPhone/Safari and authenticated Day Traders acceptance remain open. The Josh Allen history question remains open.
