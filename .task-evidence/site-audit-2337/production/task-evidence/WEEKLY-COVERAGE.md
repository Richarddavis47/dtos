# Private-league source audit · sanitized results

Three seasons linked through Sleeper previous-league IDs were replayed with the same review services as the application. Each season had ten rosters. Only season-scoped IDs entered the calculation. Source responses and individual portfolios remain private. These are read-only source results, independent of a signed-in DTOS session. The public source descriptions are at [Sleeper](https://docs.sleeper.com/). See the [retention inventory](SLEEPER_HISTORY.md), [observed fields](historical-field-checks.json) and [weekly checks](source-coverage.json).

| Season | Matchup rows | Zero entries | Negative entries | Empty slots | Explicit weekly IR or taxi fields | Player IDs shared with taxi in identical membership sets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026 | 150 | 1797 | 25 | 33 | 0 | 159 |
| 2025 | 150 | 1589 | 26 | 29 | 0 | 178 |
| 2024 | 150 | 1523 | 30 | 2 | 0 | 139 |

Counts cover weeks 1–15, including postseason weeks that might still be pending. Entries count observations and can include unplayed games. No row contained an explicit commissioner override. Overrides are covered by fixtures. No matching roster with a positive IR overlap was found. That does not prove players on IR are always excluded. Historical player positions and pre-lock roles were absent on these matchup rows. No NFL position-change history was inferred.

The audit used one request each per season for league, users, rosters, drafts, draft selections, pick transfers and both brackets, plus 15 matchup and 15 transaction periods. That is 114 successful source reads over three seasons, excluding account discovery and documentation. Only the first fetch needed network. Files were reused for the independent checks. The candidate introduces zero page-load provider requests and no new durable data store.

## Current regular season

L1 verifies submitted lineup and official team result. L2 means players listed outside the lineup by set difference, including possible reserves. L3 requires full legal optimization. L4 is a proven partial improvement without a full maximum. L5 is a hindsight comparison of scores only. L6 records which facts are insufficient. Each starter and other listed player has a score in this sample.

| Week | L1 starters | L2 other listed | L3 exact | L4 partial swap | L5 scores | L6 missing proof |
| --- | ---: | ---: | --- | --- | --- | --- |
| 1 | 11 | 21 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 2 | 11 | 21 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 3 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 4 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 5 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 6 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 7 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 8 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 9 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 10 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 11 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 12 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |
| 13 | 11 | 20 | No | None proved | Yes | Designations, positions and eligibility before lock |

Confirmed membership rows from the direct records cover all 13 weeks. No additional complete legal maximum or provable individual substitution was recovered in this source-only replay. No historical pregame forecast was backfilled. The original application already had team totals. A separate raw-response calculation summed starter scores, checked the official team score each week, compared every other team each week and verified the season totals, Max PF difference and percentage. It also matched recorded starting production for trades, waivers and free agents by exact player and transaction period.

Across these source weeks, some added players were absent from the acquiring team's weekly list and some dropped players were still listed. Transaction legs cannot substitute for ownership at kickoff. An end-of-season roster is only one observation. Historic designation and eligibility evidence may still exist in private app archives that the public replay could not test. A missing public field does not establish that a retained app record is missing. No claim of signed-in coverage is made.

A compatible saved eligibility pool or a verified historical observation can support a legal lineup without a pregame projection. Partial alternatives require simultaneous eligibility and compatible locks for the two affected players. A prior projection is required to assess the information available at the time. A later data refresh cannot recover an unrecorded pregame decision. Future coverage depends on ordinary approved preparation occurring in time.

## Retrieval and reuse

The direct field check used 114 successful season-scoped reads. Each of the three seasons contributed fifteen shared matchup responses, fifteen shared transaction responses, league metadata, roster and user responses, the draft list, one draft selection response, traded picks and both brackets. This count excludes the initial league lookup and documentation requests. League requests were sequential, with a delay between calls and bounded backoff. The private working set kept user counts instead of a user directory. The independent arithmetic and timed repetitions read those same responses with no second network acquisition. DTOS did not gain a new provider cache or a copy of that working set.

The weekly records contained both players missing from the acquiring roster's list and departures still present on the former roster's list. See adds_outside and drops_listed in [the aggregated checks](historical-field-checks.json). A historical position change, verified reserve removal time or pregame projection cannot be established from these fields. A league roster with identical membership can show overlap with taxi assignments, but cannot assign the same designation to an earlier kickoff. The count in the last column above measures occurrences across observed rosters and weeks, not unique players.
