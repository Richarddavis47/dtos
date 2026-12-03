# Roadmap Step 7 release checkpoint

PR 391 uses feat/market-history-evidence-2302. Candidate d3eef399ac45997e3e0494fbd85d0db59c74ea83, tree 0a7054a293f1e9d2f3afa7bfc5f83343f9c28529. Production baseline build 2301 at 8291943c10d2e86532de36fb2ba8ed2e5ba29a5f. Proposed build 2302 / v1.22.87.

The retained provider-attribution omission and false same-instant zero were reproduced before the correction. Exact-source focused validation passed 127 tests in bounded Docker. The full local runner started at 18:22 UTC under 2 GiB, with scratch evidence in full-preflight-free-original.log and full-scratch-original.jsonl. Do not duplicate a healthy run or treat the unsealed output as a pass.

Hosted runs for this head: Product Browser 47172295382, canonical 47172295410, tooling 47172295428, lifecycle 47172295493. The local shell controller, hosted collection cell and publisher watch remain separate. Release waits for exact-source local and hosted originals, final manual responsive visual reconciliation, and guarded prepare and publish. Prior failed reproductions remain in release/prior-attempts. The read-only baseline owner probe returned 401.

Original in-progress local logs are in /dev/shm/dtos-2302-canonical/full. Sealed originals are copied and verified by after-canonical.sh before the duplicate scratch is reclaimed. Browser fixture notes, source receipts, cutoffs and sanitized handoff will be attached to the evidence branch. Supplemental history replay, screenshot review and release work do not require owner credentials or provider network access.

## Corrected compact-response candidate

PR #391 now points at c1e3bfbc7e4fb14e72f913cc053d3fbee58142a2 and tree 5d846e980b8496d74767700d22390158a334b72f. The existing 16-field compact response is unchanged. See release/compact-response-contract.json for the initial failed case and corrected field receipt.

The resumed focused run passed 140 tests, including the existing two-process serialization assertion. A resumed preflight found 217,088 bytes short in the shared-memory scratch buffer and never started a container. It is recorded separately. Prior immutable duplicate verification restored safe scratch and the final candidate’s local canonical container began at 19:32 UTC. Its originals remain under /dev/shm/dtos-2302-canonical/full while it runs.

Corrected hosted runs: Product Browser 47182513776, canonical 47182514394, tooling 47182514342, lifecycle 47182513992. Earlier hosted canonical run 47172295410 was canceled and is preserved separately. Production remained v1.22.86 / build 2301 at resumption.

## Restoration validation fixture correction

PR #391 now points at 01681e5794c433c541e77c1d26640ab96e02ad16, tree 4960eb57c69d6d9680263ba2b114d9df10a400f1. The production Market correction is unchanged from c1e3bfb. The only source change is in the restoration evidence producer. The original archive had exceeded 30 days by about 18 minutes on hosted run 47182513776. Memory admission had succeeded. The tool now stamps only the cache-envelope last_sync in each disposable copy. The exact league payload and archive checksum are preserved. See release/prior-attempts/hosted-47182513776-restoration/cache-age-diagnosis.json for exact ages and byte verification.

Superseded local c1e3bfb was interrupted and its original beginner-navigation timeout is retained with the partial console. The new focused run includes that unchanged fixture test. All final gates must pass normally. Hosted final product 47189894232, canonical 47189894279, lifecycle 47189896701. Hosted superseded canonical 47182514394 and Product failure 47182513776 remain separate from the final evidence.

## Matchup portrait driver correction

PR #391 head ae99ce78fe95cfe8b68b9224219e4b933685e49a, tree 28bdcbf631a6dcdb56759e9165fd4c6be19f4c81. The previous local run completed 4,737 tests with one Playwright protocol error, Page.getNavigationHistory reporting that the driver was not attached to an active page. The isolated replay reproduced it under low memory pressure. The repaired test waits for the exact dossier URL and load, uses browser history Back, then waits for the exact Matchups URL before the unchanged geometry assertions. The repaired isolated test passed with 430,936,064 bytes peak and zero OOM events. Production source is identical to the previous head. Original failed local evidence is in release/prior-attempts/01681e5-local-portrait-protocol.

Exact-source validation restarted. Hosted Product Browser run 47212913406, canonical 47212913613, tooling 47212913548, lifecycle 47212913572. The publisher remains gated on the exact source.

The exact-source focused batch passed 143 tests in 317.101 seconds. The bounded full local container is 33c75cdeb4e991f54b2ea381d374a3b66a2b4d8aa14d0a47a54b24c4774ba5c5, launched at approximately 22:07 UTC. Startup and resource receipts are in canonical-controller-original.log, full-preflight-free-original.log, and full-scratch-original.jsonl. Let it finish and use the existing seal path. Production readiness confirmed build 2301 at the baseline commit. Proposed tag v1.22.87 returned 404 before publishing.
