# PR #392 validation recovery

Candidate 613bca304a32759c818d7933404240b7a9737fb9, tree a9025ed3186b5a4d90ea351d83a5e52213ed652f. Baseline production v1.22.87 / build 2302 at cd869bc1f78779a3e54502aea72c02b26dc1f5f0. Proposed build 2303 / v1.22.88.

The focused history/trade batch passed 43 tests after repairing a test fixture that lacked the separate import-progress store. The 320/390/1280 History-index-to-active-archive journey passed for the two retained league formats. The final Home batch passed 17 tests at the exact final source, including phone Back navigation. Original repeat logs are in targeted/, targeted-final/, standings-phone/ and home-final/. The earlier test-fixture error remains separate.

The full local bounded container 037836d77da3053dcb01562d73863ecb6549a26a1df315530383ca370692bbd3 started at 01:11 UTC. Original running evidence is mounted at /dev/shm/dtos-2303-canonical/full. Use the existing healthy container and do not duplicate it. The source-bound invocation, scratch samples and full-suite gate receipt are required. If the watching process is interrupted while the container remains alive, reattach to the exact container and preserve the originals before passing any gate.

The required four PR workflow families had not appeared at the final SHA when the evidence checkpoint was published. GitHub Actions is reporting delays (https://stspg.io/ty2lj8g7ps5q). The guarded publisher requires all 13 PR-event jobs and the exact final local result. Keep the PR draft and the release unpublished until the original receipts pass. Signed-in production binding returned HTTP 401. Physical Safari was not checked.

At 01:18 UTC GitHub reported all 13 required jobs on the final commit. The four PR workflow IDs are 47242270115 (canonical), 47242269833 (Product Browser), 47242269835 (tooling), and 47242269854 (lifecycle). Reuse those exact-source results. The local suite had passed its first 87 tests without a recorded failure.

Delayed GitHub PR events produced multiple workflow sets on the same head. Canonical runs 47242270115 and 47242632394 were canceled by the workflow's existing per-PR concurrency setting. The current canonical run is 47242733757. Use the latest successful exact-head complete run per workflow family. The canceled run receipts are retained separately.

All 13 required hosted jobs passed at 613bca304a32759c818d7933404240b7a9737fb9. Authoritative selected runs are 47242733757, 47242733236, 47242733227, and 47242733213. Public whitelisted original records and the exact run list appear in the checkpoint. At 02:42 UTC the local suite had completed 3,926 tests without a recorded failure. Full local results and guarded prepare/publish remain pending.
