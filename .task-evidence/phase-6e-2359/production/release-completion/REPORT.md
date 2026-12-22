# Build 2359 supplemental validation and guarded release

## Source

- Production baseline v1.22.143 build 2358. Commit `fde8fa781eacae33c7952dec3a6e17a6eaf7de34`. Tree `d933c57582d6fb749902e3a0f74cef73d581b257`.
- Candidate v1.22.144 build 2359. PR #448. Commit `63264b390c6e7b5c311df91e001fb0c9945bf6f0`. Tree `77d11456501fc72f23019b1fad54afdd034a807f`.
- Exact application source verified in clean GitHub-hosted checkouts. Application code and settings were untouched by this release completion work.

## Evidence

| Control | Result |
| --- | --- |
| Original hosted canonical | 5,087 matching starts and completions, ten gates. Isolated 2,147,483,648-byte kernel cap, peak 1,772,052,480 bytes, zero OOMs and reaped validator. The original Docker invocation records two CPUs and zero swap configuration. No independent CPU/swap kernel readback is present for that original run. |
| Mandatory hosted jobs | 13 successful checks read back for the candidate. Product logged 1,110 test executions. |
| Standing visual acceptance | 76 screenshots across 18 families. Original verified fixture data. Physical Safari and live owner acceptance are separate. |
| Metadata restoration preflight | Passed. 1,783,934,976-byte peak. |
| Unused-memory recovery | Passed. 1,831,354,368-byte peak. |
| Native-actuals recovery | Passed. 1,831,428,096-byte peak. |
| Resident refresh ownership | Passed. 1,320,701,952-byte peak. |
| Acquisition and comparison | 126 exact selected tests passed, including original responsive cases. |
| Draft capital | Two tests passed, with eight captured comparison cases. |
| Franchise progress | 34 tests passed with eight browser captures and five independently reconstructed results. |
| Partner history and Trade Back | Nine tests passed with the two round-trip receipts and original retained-price results. |
| Team Needs and protected assets | Ten and four tests passed. |
| Fixture isolation | Ten required browser controls passed. |
| Harness contract and My Team | Four and six tests passed. |
| Source preservation | 21 tests passed, including all 19 source-health and history-recovery controls. |
| Supplemental execution proof | 226 test executions plus four runtime procedures. All 14 execution groups verify no swap, two CPUs, loopback-only networking, actual 2 GiB memory ceiling, process membership, zero OOM and clean exit. |
| Publisher regressions | 200 tests passed. The inherited 190 and ten additional tests exercise source, archive integrity, omission, failed jobs, mislabeled location, memory enforcement, cleanup and future-build rejection. |

[Original canonical](https://github.com/Richarddavis47/dtos/actions/runs/50805460982) · [Canonical and hosted readback](https://github.com/Richarddavis47/dtos/actions/runs/50946189643) · [Runtime supplements](https://github.com/Richarddavis47/dtos/actions/runs/50945321012) · [Browser and focused supplements](https://github.com/Richarddavis47/dtos/actions/runs/50945975184) · [Source preservation](https://github.com/Richarddavis47/dtos/actions/runs/50947068759) · [Publisher regressions](https://github.com/Richarddavis47/dtos/actions/runs/50946469305)

## One-time execution exception

The publisher pins the recognized owner exception to this repository, actor, PR, build, version, candidate and application tree. The existing original hosted canonical receipt and all 13 checks still apply. The extension allows genuine GitHub-hosted results for the ordinary remaining supplemental runs. The publisher verifies their Actions run, job, attempt and artifact, downloaded package bytes, pinned test populations, source, kernel and container records. Original supplemental proof files are compared to the matching evidence files in the assembled ZIP. Historical build 2358 receipts served only as an inventory reference. The normal local-plus-hosted requirement for later builds retains its existing implementation. The changes are confined to isolated 2359 tooling. PR #449 stays open and unmerged.

## Recovery archive

The complete ZIP is 60,285,904 bytes. The ordered four parts are each 15,071,476 bytes, below the existing 64 MiB per-part ceiling. The publisher reassembled and CRC-checked the archive and ran all applicable receipt verifiers. SHA-256 `8da58c4853961bf84661d37d073ba8add6b8e64036913e53bce5577b17303e01`. See recovery-receipt.json for every part name and digest. [Assembly and verification](https://github.com/Richarddavis47/dtos/actions/runs/50947396878)

The first focused runner used a regex requiring a quiet line ending. Existing HTTP test logs interrupt those lines. The revised parser used the immutable release's full test IDs and ran all 126. My first source preflight rejected every validation tooling difference. Examining the diff showed an additive failure-diagnostic change, with the canonical workflow and resource definitions byte-identical. The exact source-health suite passed on retry. The first assembly put separate Trade Back screenshots in the strict Partner History namespace. Moving those original bytes to their own directory resolved it. These attempts remain in the dedicated workflow records.

## Production baseline and rollback

Render service `srv-d9ctp8navr4c73agtnrg` shows build 2358 deploy `dep-dckdeie7bikc7381ak10` live. Main commits trigger deployments and the service has a persistent disk. The public readiness readback reports build 2358 and its correct commit. A baseline query for HTTP 500, 502, 503 and 504 responses from 00:45 UTC December 22 returned zero entries. The established immutable 2358 release and matching commit remain the rollback target.

## Release admission and current status

The shipping collector performed its complete read-only audit and computed 24 proposed attachments. The staging workflow created an empty release draft, ID `492121679`, and finalized the plan. It then reverified all four compressed recovery part blobs as staged Git bytes and pushed publisher commit `a590831626b5edb80d4f6221f76f0b074b1d08e0`. The first staging attempt's whitespace check treated compressed data as text. The second classified those parts as binary and verified their bytes individually. The application checkout was outside that publisher commit. [Collector audit](https://github.com/Richarddavis47/dtos/actions/runs/50947582878) · [Staged bytes and publisher regressions](https://github.com/Richarddavis47/dtos/actions/runs/50947834808)

Production remains 2358. PR #448 is open and draft. Finalized source and bundle are ready for the trusted `prepare` dispatch. The GitHub connector is authenticated as Richarddavis47 and lacks workflow dispatch. The available Cloud executor is offline and the browser connector has no connected session. The owner-only workflow action must be started through the GitHub interface. A read-only runner independently reconstructed the staged archives but its integration token could not read the draft. The owner-linked connector confirmed the empty draft, candidate target and version. [Finalized release plan](https://github.com/Richarddavis47/dtos/blob/a590831626b5edb80d4f6221f76f0b074b1d08e0/.github/release-plans/2359.json)

On iPhone, open Canonical release recovery in GitHub Actions, tap **Run workflow**, pick branch **release/2359-actions-publisher**, choose **prepare** as the release operation, leave the preparation run ID blank and tap **Run workflow**. The trusted workflow uploads and verifies attachments. Read its preparation certificate before marking the PR ready or merging. The guarded publish operation requires that preparation run ID on the same publisher revision plus the protected merge at current main. [Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/workflows/canonical-release-recovery.yml)

Preparation upload, protected merge, immutable publication, deployment, post-release Render checks and production browser acceptance are pending. An empty draft provides no evidence of those steps.
