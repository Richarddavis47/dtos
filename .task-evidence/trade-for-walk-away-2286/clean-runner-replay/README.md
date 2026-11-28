# Clean-runner replay for PR #375

**Release held.** The exact PR head is `3f3a19689b70beb01b1b5e9eb8e885917a83a094`, tree `9f5d965fe9b0e513e1d200de0e7e0bb1fcb2cceb`. Source, browser assertions, Trade reserves, and the 2 GiB limit were unchanged. The full run used a fresh checkout, the existing validation image, an idle Docker daemon, isolated scratch, and the byte-identical canonical workflow runner and observer.

## Results

- The first narrow replay of the existing Rebuild discovery journey passed at four viewport sizes. All 16 Generate requests returned HTTP 200. The preview remained unopened and no assist request was issued. Minimum Trade headroom was 1,270,050,816 bytes. The same journey passed within the full suite with at least 426,819,584 bytes of headroom.
- The full required run completed all 4,699 unit and regression tests and exited 1. Six preceding validator gates passed. The failed regression gate prevented the remaining canonical gates from running locally. Peak cgroup usage was 2,030,755,840 bytes. The container reported zero OOM and OOM-kill events.
- The existing *Rebuild roster-space* browser test timed out after a genuine HTTP 503 on its 12th Generate request. The earlier 11 returned 200. The exact request had 398,286,848 bytes of Trade headroom against the 402,653,184-byte reserve. No assist request occurred in that test.
- The FAAB-only history replay independently failed its whole-summary equality assertion. The two summaries differed in the measured `historical_resolution_elapsed_ms` counter, 1 ms versus 0 ms. The service populates this field from elapsed wall time. The observed assertion gives no evidence of a difference in the resolved transaction. The test and timing behavior were left intact.

## Matched memory and admission records

The roster-space test passed on its own afterward under the same 2 GiB guard, with all 16 Generate requests returning 200 and no preview request. The lowest headroom was 1,288,374,272 bytes. The isolated result and the full-suite failure are both preserved.

The same 12th roster-space request passed in the exact-source hosted run, with 479,934,464 bytes of adjusted headroom. On the failing local request, charged usage was 40,869,888 bytes higher and the existing clean-file credit was 40,777,728 bytes lower. Together those account for the 81,647,616-byte headroom difference. The test process started with comparable RSS locally and on hosted. Immediately preceding samples showed higher anonymous memory locally, with the largest sampled PSS difference on the child process recorded as `MainThread`. The independent focused process sample identifies `MainThread` as the Playwright Node driver for that run. The historical samples have different offsets from admission and cannot attribute a specific allocation or establish a leak.

The failed whole-suite result stands. All 13 hosted checks still apply to this exact tree. The publisher was never dispatched. The production readiness endpoint still reports v1.22.70 / build 2285 at `db4e7ea43bc3106502132b26841ddf520fe29dae`. No signed-in production or physical iPhone Safari check occurred. The browser evidence uses disposable Chromium fixtures.

[Original consoles and resource samples](original-consoles.zip) · [Exact candidate and result](final-status.json) · [Matched local and hosted roster-space evidence](rebuild-space-clean-local-v-hosted.json) · [PR and hosted receipts](current-pr-and-hosted.json) · [Production readiness](production-readiness.json) · [Four earlier local attempts](../RELEASE_HOLD.md)
