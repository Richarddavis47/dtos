# Validation attempts

| Candidate or stage | Result | Original evidence |
| --- | --- | --- |
| Early focused run | FAIL | focused-first.log. An existing comparison consumer needed the shared labels import. The host also deferred a worker under the memory admission checks. The final targeted runs use the isolated 2 GiB validation image. |
| Six early engineering regressions | PASS | focused-second.log. Separate from hosted and canonical evidence. |
| Initial candidate 8c3eaa4c | PASS, targeted only | First 75 focused cases passed in the capped image. The exact-source gate results below supersede this candidate. |
| Initial candidate 8c3eaa4c, hosted tooling | FAIL | Original job 152983109827. Two historical response metadata assertions and one superseded grade status assertion failed. Fixed compatibility and status handling. The test assertions were kept. |
| Initial candidate 8c3eaa4c, local and other hosted runs | INTERRUPTED or CANCELLED | Local stop receipt and original logs, per-run hosted metadata. Execution ended when the source defects were confirmed. No interrupted result counts as a pass. |
| Final candidate | See final report | Focused, hosted and local evidence tied to the exact tree in source.json. |

Prior logs from the first candidate are in Prior-attempts.zip. Check the manifest digests and original workflow receipts. The archive also records validation staging and restoration checks.

The final local canonical monitor disconnected while Docker was still active. The same container and original events were reattached and verified. A separate post-run evidence parser initially extracted the word def from an async test declaration. Corrected identifier extraction and checked all six exact case names against both original event lists. The baseline browser fixture initially lacked the empty writable mount directory. The mount setup was corrected and the original Docker error is preserved. These tooling events did not replace a passed test or alter a threshold.

The initial paired browser capture expected the lineup action at the top of the fixture report. The assessed Results category is the lowest comparable area, so its supported scoring review correctly leads. The follow-up browser control checks the results action in the main card and the unchanged +15.00 hindsight action in the expanded Lineup management section. The failing capture script and console are preserved.
