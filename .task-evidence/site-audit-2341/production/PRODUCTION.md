# DTOS Decision History release report

v1.22.126 / build 2341 is deployed at commit 279ac203997289e30cd2d71e4e7710c4c75baaf9. The validated application tree is 78a4287d57bedaf07407e4a86d4270fb4ad0bdc2 and the pull request candidate was 93a28faffe71eedff71d91b9311a1b07e16b940e. [PR #430](https://github.com/Richarddavis47/dtos/pull/430) · [Immutable GitHub release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.126)

Decision History connects completed trades, draft choices, waivers, drops and recorded lineups to the decisions they came from. Trade outcomes keep dated values, later moves, starting production, current holdings and a qualified lineup replay separate. The original transaction, existing recommendations, saved account settings and official records remain authoritative.

## Examples

- Day Traders official Sleeper records independently reproduce Chase Bank's 2,151.44 regular-season points and 79–38 all-play record. The 2,714.10 Max PF yields a 562.66 gap. Trade additions contributed 341.50 points across 27 actual starts. A waiver contributed 24.80 in two starts and a free agent 71.94 in five starts.
- The exact 2026 second originally from roster 7 was exercised at pick 12 for Denzel Boston. The later trade moved Boston to Chase Bank and returned De'Zhaun Stribling and Chase Bank's original 2029 second. Official Sleeper still showed those same holders on December 16 after checking completed transaction buckets 5 through 15. Boston scored 9.70 and 2.60 in his two recorded Chase Bank starts. Boston and the exercised pick count along one path.
- In the controlled case, the same scoring weeks give sent players 5 and received players −1. Missing or conflicting weeks appear on neither path.
- In the verified Superflex replay, the official result is 13–13. The keep-the-players scenario makes the two optimized totals 22 and 4, a potential +18 head-to-head margin. A commissioner override withholds the replay and leaves independently observed player scoring available.
- In the waiver sample, two of three measured stays yielded starts. Together they produced 7.0 starting points over three starts. The fourth stay had incomplete role evidence and stays outside the measured sample.

## Validation and publication

Local and hosted canonical each ran 4,955 executions and passed ten gates under 2 GiB. The local kernel peak was 1,530.4 MiB. Hosted peak evidence is 1,520.5 MiB. All thirteen required hosted jobs and fifteen native archives were verified. The focused run passed 375 tests. The prepared HTTP benchmark recorded 0 provider requests. The original Trade route measured 6.11 ms median on the baseline and 6.34 ms on the candidate. Decision History measured 11.82 ms median and 27.22 ms at p95 in the same disposable environment. Its response was 8,336 bytes. The expanded completed-trade outcome measured 7.9 ms median. The entire prepared benchmark peaked at 65.1 MiB. No durable history store, user writes or background worker was added. Matched Calculator evidence retained 400 versus 400 Market points, +4 owner and +8 counterparty projected weekly points, and the same Worth Pursuing recommendation.

Production readiness, exact deployed tree, public endpoints and 6 static files verified. 23 release attachments passed an independent byte and SHA-256 check. The customer evidence archive contains 2015 files. [Release checksums](https://github.com/Richarddavis47/dtos/releases/download/v1.22.126/SHA256SUMS) · [Customer evidence](https://github.com/Richarddavis47/dtos/releases/download/v1.22.126/Customer-Experience.zip) · [Prior attempts](https://github.com/Richarddavis47/dtos/releases/download/v1.22.126/Prior-attempts.zip)

The interrupted revisions were preserved separately. The first architecture rejection was corrected through the public lineup interface. Later revisions corrected shared Back, historical season selection and the Superflex label. The first supplemental baseline capture needed its scratch mount point. Capture labels were then pinned to the selected build, and a report serialization error was corrected before the matched fixture was rerun. The native restoration run also hit scratch disk capacity. Completed evidence was relocated with checksums, the valid preflight was reused, and restoration was rerun under the same cap. The original failures and interrupted runs are attached separately. The official Sleeper reads were independent of DTOS authentication. Private route access states were {'/api/inspect/live': 401, '/api/inspect/live/health': 401, '/api/my-dtos': 401}. Signed-in owner acceptance remains open. Physical iPhone Safari acceptance remains open.

## Requirement checklist

| Requirement | Scope | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Baseline and objective | PASS | Baseline, exact source and release number verified. |
| 2 | Existing systems and source reuse | PASS | Sleeper ledger, acquisition intervals, exact conversions, Market and legal lineup solver reused. |
| 3 | Decision History | PASS | Front Office and related experiences link to league-bound franchise, asset, season and decision filters. |
| 4 | Completed trade outcomes | PASS | Original consideration and trade-time prices remain distinct from later recorded outcomes. |
| 5 | Downstream asset tracing | PASS | Exclusive returns can be carried forward. Shared package assets receive no individual allocation. |
| 6 | What if you kept them | PASS | Comparable value and scoring are independent of the legal lineup replay. Replays have a verified single-week scope. |
| 7 | Player and pick tracking | PASS | Exact context preserved through player, pick, release and trade navigation. |
| 8 | Rookie draft hindsight | PASS | Compare later verified rookie choices and matched scoring. Restricted formats remain qualified. |
| 9 | Waivers, free agency and drops | PASS | Completed decisions, recorded costs and measured stays remain separate from failed claims and missing bids. |
| 10 | Lineup decisions | PASS | Completed week picker follows the chosen season. Original weekly results and alternate eligibility stay distinct. |
| 11 | Decision at the time and outcomes | PASS | Later results do not change retained FOIS assessments or original Market evidence. |
| 12 | Management lessons | PASS | At least three fully scored stays support coaching. The sample includes zero-start outcomes. |
| 13 | Historical review summary | PASS | Supported counts and measured acquisitions explain the period and its gaps. |
| 14 | Source and resource limits | PASS | No new permanent history. Exact-source measurements and protections under 2 GiB retained. |
| 15 | Preservation controls | PASS | Local and hosted exact-source testing verifies existing Market, Trade, roster and saved-state contracts. |
| 16 | Visual and navigation | PARTIAL | 320, 390, 430 and desktop Chromium and matched pixels inspected. Physical iPhone Safari unverified. |
| 17 | Regression matrix | PASS | Focused arithmetic, completed trades, periods, legal and withheld comparisons plus the canonical suite. |
| 18 | Day Traders reference | PARTIAL | Official Sleeper arithmetic and exact records verified. Private DTOS production remains separate. |
| 19 | Guarded publication | PASS | Matching original gate, publisher and production receipts are available. |
| 20 | Evidence and Scout | PASS | Immutable original attachments with checksums and copy-ready independent verification. |

## Independent acceptance

[Download the Scout task](https://github.com/Richarddavis47/dtos/releases/download/v1.22.126/SCOUT_HANDOFF.md)
