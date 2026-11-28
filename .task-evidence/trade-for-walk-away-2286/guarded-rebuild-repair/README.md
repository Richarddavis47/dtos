# Guarded Rebuild and FAAB repair

Candidate `498445a155edf0f83f7d2f74893596e920e4f84b`, tree `23fb2551c1d9e5da26b803eb6022519ffd45f69a`. Only tests changed relative to the earlier build 2286 candidate. All production code and the physical admission reserve are byte-identical.

The matched diagnostic runs used the same two Rebuild browser tests, in the same order, under 2 GiB. A bounded anonymous fixture reproduced the charged memory observed at the roster-space boundary of the failed clean full run. The defect reproduced on both builds using the existing Playwright response transport. Build 2285 received 503 on search 12 and the original 2286 candidate received 503 on search 3. Each issued zero preview requests. The controlled charge is a diagnostic, separate from canonical validation.

Direct loopback delivery in the corrected roster-space fixture sends the same authenticated responses directly to Chromium. The full browser assertions and four widths remain. The corrected test completed all 16 searches at matched starting pressure. Its peak observed driver PSS was 152,315,904 bytes versus 320,268,288 bytes on the original 2286 replay. Test response transport changed. The app, reserve, fixture and search limits did not change.

The original FAAB replay equality compared a rounded elapsed-time counter supplied by the service's monotonic clock. The corrected test controls only that clock, retains full equality and the existing store assertions, and checks a nonzero 3 ms result. All 34 focused historical and FAAB tests passed.

Full local and hosted validation was pending when this diagnostic record was sealed. [Exact source](source-final.json) · [Matched readings](matched-summary.json) · [Original diagnostic logs and checksums](matched-originals.zip) · [FAAB console](faab-focused-original.log)
