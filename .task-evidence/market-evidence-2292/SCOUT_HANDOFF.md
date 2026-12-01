# Scout handoff for Market evidence in My DTOS

Candidate `b925bc6bbb74fc8135d2367429a0062e42aa8627` and tree `5cbdab1fc59e38b0027d458750ad8475108499f3`. Released baseline `bc035bc0855fa1af70245aa8afd6e3d0d89567f9`, DTOS v1.22.76 / build 2291.

| Screen | Asset or scenario | Evidence available | Previous display | Corrected display | Remaining gap |
|---|---|---|---|---|---|
| My DTOS | Saved 2028 round-one pick, original franchise 1 | Prepared exact quote of 0, saved order, no confirmed current owner | Market Unavailable, apparently off-roster | Market 0 and ownership unconfirmed, saved Custom position remains | Ownership, Custom value and eligible Neutral rank remain unconfirmed |
| My DTOS Neutral | Same saved exact pick | Compatible quote and saved position outside the eligible rank cohort | Numeric label derived from list index | Unranked in the eligible Neutral list, with the quote visible | No eligible cohort rank without ownership |
| My DTOS | Other 2028 round-one pick, original franchise 2 | Own canonical price of 80 | Market 80 | Market 80 and independent exact pick identity | No substitution across original franchises |
| Neutral Market | Compatible equal endpoints versus no comparable prices | Prepared current price, with zero movement or missing movement depending on the checkpoints | Zero or No change data | Same owner-scoped price and honest movement distinction | Sparse or incompatible history still withholds a comparison |
| Player Details and Trade picker | Jayden Daniels in Day Traders and a differently configured fixture league | Task 1’s scoped rostered positional Market rank | Scoped rank | Same rank, separate from the eligible asset universe in My DTOS | A price without a compatible rank universe supplies no rank |

1. Use the disposable fixture in `tests/test_personal_rankings_recovery_browser.py`. Save Custom Rankings, then remove confirmed ownership from one exact pick and leave its matching prepared price intact. Filter to picks at 320px and 390px and on desktop. Compare both exact picks and inspect the rank wording in both modes.
2. Use the Market directory journey to check two pages, supported zero, missing movement, search and filters. Expand, open a player or Trade For and use Back. Verify the selected row and parameters return without automatic search.
3. Use the Task 1 Daniels replay in both league configurations and the isolated second account. Confirm league-specific rank evidence and retained, account-specific saved order. Existing absolute and relative method controls preserve their separate pricing rules.
4. The viewport evidence uses Chromium fixtures. Production readiness is a separate read-only check. No signed-in production owner acceptance or physical iPhone Safari is claimed.

`before/` mounts the released versions of the two changed application modules and metadata over the current test harness. The focused regression fails there because the supported quote is hidden. `focus-1/` preserves the unsuccessful initial launch. The successful candidate console and screenshot checksums are included.
