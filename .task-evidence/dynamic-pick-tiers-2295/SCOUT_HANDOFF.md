# Scout acceptance for dynamic draft pick tiers

Candidate `789a4b01c95b9fef6717a38b24f8b398c5d72d4e`, source tree `81f439c1b09420109a1f5ea3b722ab843d0cb969`, PR #384. Starting production v1.22.79 / build 2294 was `5bfb3d86eb53641cbce58ea4c51e8b1e76e41321`. Proposed v1.22.80 / build 2295.

| Case | Prior behavior | Current evidence and expected behavior |
|---|---|---|
| Chase Bank original 2027 first `2027-R1-1`, held by Week3 is a bigger joke | Trade Builder showed 419 Neutral Market points and Unknown range. Pick Details did not show a supported current price. | Sleeper roster 1 was fourth of ten with an 8–4–0 record and 2052.46 Points For through Week 12. Market, Pick Details and Trade show a Mid estimate and the compatible FantasyCalc Mid quote. The captured quote is 3,399 raw or 454 normalized Market points. |
| Markgus13 original 2027 first `2027-R1-10`, never substituted with the first above | The same 419 and Unknown range. | Roster 10 was tenth with an 0–12–0 record and 520.90 Points For. The current tier is Early. FantasyCalc's 5,163 raw quote normalizes to 582. |
| Same exact Chase Bank pick crosses the boundary | Ownership was independent of pricing. No tier was derived from ranked placement. | In the fixture, move the original franchise from rank 4 to rank 1 without changing the holder. The pick switches Mid to Late and Trade's Neutral package difference increases. The captured Late first is 2,656 raw or 395 normalized. The original assessment remains intact. |
| 2028 and later unresolved picks | Generic round prices where supported. | All exact picks from the same later year and round still use the same generic benchmark, including when a source supplies a speculative tier quote. After rollover, 2028 can use the league's verified 2027 standings. |
| Tied placements and exact slots | A future interval was usually absent. | Equal records use verified Points For. A genuinely unresolved tie spanning a tier boundary withholds the tier. In the controlled native mapping replay, a tentative order leaves the estimate. A started, uniquely mapped linear Sleeper rookie draft confirms slot 1.02 and selects a compatible exact-slot quote if available. |
| Price evidence | A generic quote could appear without an actionable distinction between tier and quote. | Tier and quote are separate. A missing, stale, incompatible, conflicting or non-normalizable quote does not override a usable matching quote from another compatible source. A remaining generic price is labeled fallback. |

## Source coverage observations

The public FantasyCalc sample supported Early, Mid, Late and generic quotes for every 2027 round from 1 to 4. Its 2028 and 2029 sample had generic quotes for rounds 1 to 4. No FantasyCalc exact slots were present. The captured 2028 first was 2,290 raw and 366 Neutral Market points regardless of roster. FantasyCalc uses the existing DTOS 12-team, 2-QB, PPR Neutral market benchmark. The league's own standings determine the label.

The sampled DynastyProcess file included 2026 exact slots and 2027 tier quotes, with 1-QB and 2-QB columns. Its listed update was older than the existing 48-hour limit at capture. The existing prepared 2-QB normalization may supply a compatible exact or tier quote in a supported two-QB or Superflex league when fresh. The existing one-QB preparation does not establish a comparable DynastyProcess pick transform. No historical provider prices were recovered from current quotes. See the source receipts and full FantasyCalc year/round coverage.

## Run independently

1. Open each exact 2027 first on Pick Details. Check the original franchise, holder, 2026 standings basis, price and provider. Follow the same exact ID into Market and Trade Builder and compare the Neutral price. Check that a different 2027 first can be Late with its corresponding source price.
2. Open two 2028 firsts from different franchises. They should have the same generic round quote in this evidence window. Update the disposable league's season and verified standings to 2027. Confirm only then does the applicable 2028 class receive standings-based tiers.
3. In the controlled Superflex fixture, move Chase Bank into the top three while keeping the same holder. Check the refreshed tier in the prepared publication and the Trade calculator. Add a record/Points For boundary tie and verify that the affected tier is withheld. Confirm a documented Sleeper draft slot takes precedence.
4. Compare Neutral Market with Custom Rankings. Saved IDs, Absolute Slot or Relative Priced-Order, rankings and protected assets should remain unchanged. Reopen previously evaluated offers, including ones from another league; original evidence remains qualified and account and league scope is enforced.
5. Review the matched 320px, 390px and desktop Chromium images and original logs. Open upcoming Matchups for the original franchise’s projected matchups. The price tiers use observed standings. The existing team assessment leaves season win forecasts empty, so upcoming matchup projections are separate context. They do not change the tier or forecast the final draft order.

Day Traders evidence includes public native receipts. Other league sizes and the 1-QB boundary were checked with disposable fixtures. The provisioned production inspection returned HTTP 401. Signed-in production and physical iPhone/Safari are separate acceptance checks.

A previous candidate passed all 4,723 local tests but the real HTTP route found the My Team pick renderer passed display text in place of the prepared quote. The correction keeps the two values separate. The targeted render now exercises a priced tier and a supported zero. The failed exact-tree run and the original browser protocol failure are preserved separately.
