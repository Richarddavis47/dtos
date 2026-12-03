# Roadmap Step 7 release checkpoint

PR 391 uses feat/market-history-evidence-2302. Candidate d3eef399ac45997e3e0494fbd85d0db59c74ea83, tree 0a7054a293f1e9d2f3afa7bfc5f83343f9c28529. Production baseline build 2301 at 8291943c10d2e86532de36fb2ba8ed2e5ba29a5f. Proposed build 2302 / v1.22.87.

The retained provider-attribution omission and false same-instant zero were reproduced before the correction. Exact-source focused validation passed 127 tests in bounded Docker. The full local runner started at 18:22 UTC under 2 GiB, with scratch evidence in full-preflight-free-original.log and full-scratch-original.jsonl. Do not duplicate a healthy run or treat the unsealed output as a pass.

Hosted runs for this head: Product Browser 47172295382, canonical 47172295410, tooling 47172295428, lifecycle 47172295493. The local shell controller, hosted collection cell and publisher watch remain separate. Release waits for exact-source local and hosted originals, final manual responsive visual reconciliation, and guarded prepare and publish. Prior failed reproductions remain in release/prior-attempts. The read-only baseline owner probe returned 401.

Original in-progress local logs are in /dev/shm/dtos-2302-canonical/full. Sealed originals are copied and verified by after-canonical.sh before the duplicate scratch is reclaimed. Browser fixture notes, source receipts, cutoffs and sanitized handoff will be attached to the evidence branch. Supplemental history replay, screenshot review and release work do not require owner credentials or provider network access.
