# Compact screen specifications

Owner corrections and source contracts take precedence over the illustrations. All route anchors require verification.

## 01 / Home • 8C
Decide what needs attention. Audit from `/`.

**First screen** — Lead with the next action that can expire. Show the matchup, projected margin and lineup change only when supported.

**After a tap** — Review lineup opens the affected slot. Since last visit goes to the exact change, then its dated history.

**Protect** — Keep tracking opt-in. Never mark a review by viewing it. An early backup lock outranks an optional upgrade.

![Home](mockups/01-home.png)

## 02 / My Team • 8C
See what puts the roster at risk. Audit from `/teams/{roster_id}`.

**First screen** — Show the franchise, record, direction, one material risk and fast section jumps. Show the IR badge once.

**After a tap** — Why QB depth? names the actual replacement and projected loss. Open depth for weekly coverage and calculation details.

**Protect** — Keep active, taxi and IR separate. Incomplete league depth stays unknown. A missing projection on an active player is its own alert.

![My Team](mockups/02-my-team.png)

## 03 / Lineup • 8C
Find the change worth making. Audit from `/teams/{roster_id}`.

**First screen** — Label Submitted and Suggested totals separately. Put small aligned PPG and PROJ headers above their respective stats. Show a signed difference.

**After a tap** — Review changes lists players in and out, linked slot moves, eligibility, kickoff, source and week. Preserve bench, taxi, IR and byes.

**Protect** — The artwork omits headers. Add them. PPG is the stated historical average. PROJ is the selected week forecast. A preview cannot submit a lineup.

![Lineup](mockups/03-lineup.png)

## 04 / Player profile • 8D
Read production and price together. Audit from `/players/{player_id}`.

**First screen** — Use a headshot or ghost in place of the helmet. Lead with league scoring rank, PPG, Neutral Market, status and a dated trend.

**After a tap** — Tap the trend for the game log, scoring components and coverage. Tap the peer for the full comparison and original observations.

**Protect** — Describe movement over the actual games played. Expose byes and gaps. Never infer causes or turn a missing week into a zero.

![Player profile](mockups/04-player.png)

## 05 / Market • 8D
Scan prices without losing context. Audit from `/market`.

**First screen** — Show active filters and time range. Align rank, photo, name, current value and signed change. Keep Watchlist and Compare reachable.

**After a tap** — Open player or exact pick to see dates, original owner, movement, completed trades and evidence for the number.

**Protect** — Separate trade history from weekly adds and drops. Explain missing trading ease and disable unsupported sorts. Preserve filters on Back.

![Market](mockups/05-market.png)

## 06 / Compare players • 8D
See which advantage matters. Audit from `/market`.

**First screen** — Keep two players, shared time range, scoring format, PPG, rank and Market on the same scale. Label differences with words and signs.

**After a tap** — Open exact game values, dates and peers. Keep the chosen pair when returning from a game log or Calculator.

**Protect** — Do not connect missing observations as if measured. Offer an accessible table. A scatter plot is optional. Do not invent a new comparison engine.

![Compare players](mockups/06-compare.png)

## 07 / Custom rankings • 8D
Separate my preferences from Market. Audit from `/account/my-dtos`.

**First screen** — Show Neutral or Custom, scope, ordered assets, movement versus Market and unsaved edits. Keep Save and Undo distinct.

**After a tap** — Offer drag, move controls and keyboard alternatives. Find exact picks by original club, year and round. Explain downstream impact before Save.

**Protect** — Preserve full player and pick coverage, existing persistence, stale-write handling and account boundaries. Never overwrite Neutral or imply a save on drag.

![Custom rankings](mockups/07-rankings.png)

## 08 / Recommended trades • 8E
Recognize a worthwhile negotiation. Audit from `/trades/recommended`.

**First screen** — Show strategy, partner, verdict, exact packages, costs, two-sided effect, decisive reason and principal risk. One clear Review offer action.

**After a tap** — Open the original evaluation, retained assets, partner obstacle, alternatives, negotiation limits and evidence. Show why an empty search ended.

**Protect** — Keep optional offers distinct. Do not treat a benefit as a warning. No automatic search or evaluation on navigation. Preserve Phase 7B decisions.

![Recommended trades](mockups/08-recommended.png)

## 09 / Trade builder • 8E
See what each asset costs. Audit from `/trades/calculator`.

**First screen** — Show both sides and totals, the selected pricing mode and an explicitly labeled balance bar. Keep adding and removing reversible.

**After a tap** — Open position groups or picks. Check owner and exact origin, protections, roster impact and preview scope. Evaluate only on explicit action.

**Protect** — Within owned position groups sort by Neutral descending, stable ties, missing last. Keep selected order. No invented gauge thresholds or percentage labels.

![Trade builder](mockups/09-builder.png)

## 10 / Trade result • 8E
Separate price from football impact. Audit from `/trades/calculator`.

**First screen** — Keep every asset price and both totals. Red left favors them, blue center is neutral, green right favors you. Add labels and a pointer.

**After a tap** — Show each lineup effect with its window and the key warning. Expand both lineups, replacement cost, alternative picks, reasons and sources.

**Protect** — At 1,166 each the marker sits in blue. +15.10 and −20.05 are separate effects. Back, failed Balance and incomplete reevaluation preserve the original review.

![Trade result](mockups/10-result.png)

## 11 / League • 8F
Find your place in the race. Audit from `/league`.

**First screen** — Highlight your franchise in standings. Show a supported matchup and record. A trophy or streak is optional where the evidence exists.

**After a tap** — Open matchup, franchise, playoff paths or dated league history. Keep the selected week, sorting and scroll position on return.

**Protect** — Keep official results distinct from projections. Only name an actual verified champion. Preserve ties, long team names and custom formats.

![League](mockups/11-league.png)

## 12 / Matchup • 8F
Locate the biggest swing. Audit from `/matchups/{matchup_id}`.

**First screen** — Name both teams and the week. Show projected totals, signed margin and the most consequential position or player matchup.

**After a tap** — Compare actual starters, projections, alternatives and absences. Reveal scoring rules, timing, missing slots and the method behind each comparison.

**Protect** — Keep submitted, optimal and best ball states distinct. Reconcile position groups to totals or explain flex allocation and rounding. Never calculate odds from the bar.

![Matchup](mockups/12-matchup.png)

## 13 / Franchise grades • 8F
Know what the grade means. Audit from `/front-offices`.

**First screen** — Lead with the supported takeaway, relative scoring and the biggest constraint. Use short position rows and a clear comparison group.

**After a tap** — Why this grade? shows player replacements, point loss, relevant picks, competitive window, dated assessment, peer set and source coverage.

**Protect** — Separate manager decisions from franchise strength. Show a shared stale warning once, with local exceptions. Unassessed is never a failing grade.

![Franchise grades](mockups/13-grades.png)
