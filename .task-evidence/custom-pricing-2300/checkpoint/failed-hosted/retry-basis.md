# Hosted Product Browser timeout

The first Product Browser job passed the authenticated browser batch in 26 minutes, compared with 21 minutes 39 seconds on build 2299. The retained-history step then timed out at its existing five-minute limit while the final tests were still running. Build 2299 passed that unchanged step in 3 minutes 43 seconds. The original job and its artifact IDs are retained. Required later recovery validations were skipped in the failed job and cannot count as passing.

The candidate and baseline have identical retained-history tests and workflow bytes. The first attempt identified a wall-clock timeout and no failing assertion in that step. The comparative durations are consistent with runner performance variation. They do not independently identify the source of the slowdown.

Reopen the same draft at the exact same commit and tree to request fresh pull-request runs. This preserves the original workflow and artifact namespace. The existing local full validation continues on the same source. The retry uses the same timeouts, browser assertions and safeguards.
