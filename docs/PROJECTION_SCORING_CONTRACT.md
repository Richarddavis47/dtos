# Projection scoring and display contract

## One evidence model, two numeric purposes

`projected_stats` is the source's weekly stat evidence, retaining its supported
precision and source order. Provider update time is not retrieval/knowledge time.
The league's scoring configuration remains unmodified in provenance.

`canonical_projection` (including compatibility aliases `weekly_projected_points`
and `sleeper_projection`) is the **decimal league-scored stat total**. It feeds
Player evidence, Team HQ, legal lineup optimization and Trade Intelligence.
It is not an annual forecast, dynasty scalar, or a scraped UI string.

`sleeper_web_display_projection` is a **presentation string** from that same
evidence. It is never summed, ranked or used to select starters. Matchups and
Market player presentation use it when available; dossier evidence distinguishes
it from the underlying unrounded total. Aggregate team totals remain aggregates
of canonical numbers, not sums of individually rounded display strings.

## Proven Sleeper web rule

The inspected public Sleeper web bundle
(`bundle-a35e7887837453b55e8d4dd0cfdccea5.js`, September 2026) normalizes each
scoring coefficient with `Math.round(coefficient * 10000) / 10000`, scores the
source stats, adds contributions sequentially in source stat order using
JavaScript Numbers, and renders game-log points with `toFixed(2)`.

This is not blanket truncation, half-up rounding of the exact decimal total,
rounding every contribution, or rounding source stats before scoring. Binary
summation can land on opposite sides of a half-cent boundary. DTOS reproduces
that behavior only for display compatibility and uses decimal arithmetic for
canonical scoring. Source-order metadata is required; older records lacking it
cannot establish exact web display equality and return no compatibility string.
The scoring/display method identities and projection policy invalidate earlier
prepared artifacts. Historical source observations are not rewritten.

Supported offensive stat scoring was checked against authenticated QB/RB/WR/TE
examples in two differently scored leagues over two weeks. All 16 current
matchup values match. The sample includes multiple half-cent boundary cases;
the source rule was not tuned per player. Private provenance records retain
observed displays, source timestamps, statistics and scoring contributions.

One previously differing matchup observation converged to the player-log/current
source value after a fresh league load. The original source snapshot behind the
old display was not captured. This supports an observation/cache discrepancy,
not an independently defined matchup forecast. DTOS does not create separate
matchup and player-log projection universes from that incident.

## Availability and scope

Missing evidence remains unavailable; a supported zero remains numeric zero.
The display string cannot revive a missing canonical value. League scoring,
season/week and the published semantic generation must agree at every consumer.
No unproven custom source calculation is implied by the sampled offensive rules.
No unsupported future weeks are extrapolated.

## League scoring evidence in build 2353

The weekly bulk endpoint supplies projections. Completed fantasy scores still
come from Sleeper matchup records. The public API guide does not specify a
forecast model. The public Sleeper web client on 2026-12-20
(bundle-3f7a5d4f3766a85e795ff8961565101f.js, SHA-256
29a3b714f2afcde900b1928890852a81c38e9c814e92e7b2595980e66c6b3def)
defines the scoring groups, units and arithmetic. A rule in the client cannot
establish that every weekly forecast includes the corresponding field.

A usable observation has a finite statistic, the correct scoring role and a
nonzero normalized league coefficient. An explicitly all-zero profile with a
matching observation also proves zero. Keep negative totals, cancellation and
explicit zeroes. An unrelated field or a displayed standard-format total
cannot qualify a record. A missing statistic contributes no assertion of zero.
The subtotal can only reflect reported events. For example, long-touchdown
bonuses and shutout bands are included only with direct event evidence.
Never reconstruct a threshold from a mean. Availability and lineup eligibility
are independent checks. Duplicate conflicting rows in the same period are
withheld. Reject foreign weeks, seasons, sports and non-regular periods.

- Individual punt and kick return yards use pr_yd and kr_yd. Only team defense
  can use def_pr_yd and def_kr_yd. Player st_td and defense def_st_td remain
  separate. Avoid adding component touchdowns to an aggregate.
- Use the primary scoring position for linear reception, quarterback rushing
  and first-down bonuses. An explicit bonus wins, including zero. Additional
  fantasy positions enable lineup slots only.
- Missing aggregate missed kicks use the reported disjoint bands defined by
  Sleeper (0–19, 20–29, 30–39, 40–49 and 50+). Honor an explicit aggregate
  once. Do not fill the difference between attempts and makes. Direct kick
  yards can contribute to league scoring. Withhold web parity for constructed
  totals and kick-yard approximations.
- Passing, rushing and receiving first downs have separate rules. Observed
  estimates sometimes exceed opportunities and closely track yards divided
  by ten. Keep reported values conditional, withhold numerical confidence
  and disclose the risk. Missing applicable estimates with positive play or
  yard evidence leave only a subtotal. No caps or inferred forecasts.

Parser 3.4, policy 8 and scoring/display version 3 retire older projections
through normal refresh. A change in method breaks Home production comparison
continuity. Saved decisions retain their original evidence. Search thresholds,
deadlines, valuation and qualification policy are unchanged.

An older publication with exclusively unchanged linear rules can still serve
as dated evidence if the original period, source fingerprint and clean source
observations are available. Recompute each value before read access. Withhold
every production alias for disagreements and preserve the prior display as
provenance. This read-only check preserves the recorded identity. Leagues
with potentially affected rules must refresh through normal preparation.
