# Guarded Rebuild and FAAB repair

Candidate `498445a155edf0f83f7d2f74893596e920e4f84b`, tree `23fb2551c1d9e5da26b803eb6022519ffd45f69a`. Only tests changed relative to the earlier build 2286 candidate. All production code and the physical admission reserve are byte-identical.

The matched diagnostic runs used the same two Rebuild browser tests, in the same order, under 2 GiB. A bounded anonymous fixture reproduced the charged memory observed at the roster-space boundary of the failed clean full run. The defect reproduced on both builds using the existing Playwright response transport. Build 2285 received 503 on search 12 and the original 2286 candidate received 503 on search 3. Each issued zero preview requests. The controlled charge is a diagnostic, separate from canonical validation.

Direct loopback delivery in the corrected roster-space fixture sends the same authenticated responses directly to Chromium. The full browser assertions and four widths remain. The corrected test completed all 16 searches at matched starting pressure. Its peak observed driver PSS was 152,315,904 bytes versus 320,268,288 bytes on the original 2286 replay. Test response transport changed. The app, reserve, fixture and search limits did not change.

The original FAAB replay equality compared a rounded elapsed-time counter supplied by the service's monotonic clock. The corrected test controls only that clock, retains full equality and the existing store assertions, and checks a nonzero 3 ms result. All 34 focused historical and FAAB tests passed.

Full local and hosted validation was pending when this diagnostic record was sealed. [Exact source](source-final.json) · [Matched readings](matched-summary.json) · [Original diagnostic logs and checksums](matched-originals.zip) · [FAAB console](faab-focused-original.log)

## Final validation and release hold

The revised candidate ran all 4,699 local tests under 2 GiB with no OOM kills. Rebuild roster-space and FAAB replay both passed within the full suite. The local unit and regression gate exited 1 with three errors and four failed subtests caused by genuine Trade resource deferrals in existing browser journeys. The three later local canonical gates did not run.

| Existing browser journey | Observed result | Trade headroom at deferral in bytes |
| --- | --- | --- |
| Source evidence | One Evaluate request returned HTTP 503 before a timeout | 388,407,296 |
| Team Need | One Generate request returned HTTP 503 before a timeout | 376,723,456 |
| Trade response | One Generate request returned HTTP 503 before a timeout | 390,723,584 |
| Trade actionability | Four Evaluate requests returned HTTP 503 at the four test widths | 367,826,944 / 360,689,664 / 371,634,176 / 368,019,456 |

The reserve remains 402,653,184 bytes. The matched windows contain the original requests, admission readings and nearby physical memory samples. The corrected Rebuild transport and FAAB clock fixes are test-only. The local records do not establish a specific cause for all subsequent allocation peaks.

All 13 required hosted checks passed on this exact tree, including all ten canonical gates with 4,699 tests under 2 GiB and zero OOM kills. All fifteen original hosted artifacts checked against their source-bound receipts. The local gate blocks the guarded publisher. PR #375 remains a draft. Production readiness still reports v1.22.70 / build 2285. Signed-in production and physical iPhone Safari remain unverified. Browser evidence uses disposable Chromium fixtures.

[Original local and hosted consoles, telemetry, and checksums](final-validation/original-consoles.zip) · [Matched request windows](final-validation/matched-windows.json) · [Exact-source status and readiness](final-validation/final-status.json) · [Hosted canonical run](https://github.com/Richarddavis47/dtos/actions/runs/46202737707)
