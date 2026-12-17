# Phase 1 data and route audit

## Draft and roster space

Sleeper draft selections establish what a franchise selected. The current roster establishes what it holds, including IR and taxi. The affected code previously counted every absent draftee as pending if a draft was still open or had completed. The existing Sleeper roster read now records when it completes. The draft list and matching draft details can establish the time of the final selection. The picks response has no individual pick timestamps. The plan now admits a pending selection only in the narrow gap where that exact last selection follows the roster observation and still has no current owner or qualifying later movement. Unrelated historical absences never count.

Offseason Plan uses this finding for capacity. Draft War Room retains draft progress and confirmed selections. My Team and Scenario Planner still derive roster space from their actual or modeled holdings. Decision History preserves the completed transaction. The public source separately confirms the Week 5 Day Traders package and current holding facts.

## League time

A single lightweight maintenance read observes Sleeper’s NFL state and retains only season, phase and week. It runs on the application’s owned lifecycle, with a five-minute interval and cancellation on shutdown. A restored cache is ready for reading with the retained source time. A later trusted NFL observation can identify a lagging same-season NFL publication. Completed and preseason states keep their own records. A rollover between seasons cannot advance an older league by matching the current week number alone.

| Surface | Behavior with a saved earlier week |
| --- | --- |
| Home and Do this first | Leads with the saved and active weeks. Offers a league-scoped update. Suppresses the old brief and bye action. |
| My Team and Bye Planner | Keeps the published roster and dated scores. Suppresses stale pickup and start/sit prompts. |
| Matchups and Weekly Coaching | Displays official completed and explicitly selected results. Earlier active views read as saved. Comparison and coaching rules respect the league format. |
| Playoff Readiness | Does not promote a stale matchup or starter action. Keeps valid completed results under their appropriate week. |
| Front Office and Competitive Window | Labels the saved league publication. Keeps historical results and structural context. Stale weekly recommendations cannot become the first action. |
| Offseason Plan and Scenario Planner | Keeps recorded draft, roster and plan evidence. Withholds current priorities and targets on a saved week. Scenario planning remains hypothetical and retains existing compatibility and timing rules. |
| League | Shows regular standings cutoff separately from the latest scored matchup. Records retain their source week. |
| Trade Center | New searches require the updated league source. The Calculator and manual evaluation stay reachable. Exact evaluations and saved evidence keep their existing policies. |
| Market opportunities | Quotes, dated production and underlying comparisons remain readable. Personal roster fit is labeled from the saved week and points to updating the league. |
| Alerts and recommendations | Stored values and dates cannot be reinterpreted as the current action just because a page reopened. The update remains explicit and does not launch Trade search. |

The stale action binds its request to the selected league. The original standard Sync League form remains compatible with keyboard and existing navigation. A refresh response still publishes through its owning runtime. Queued, ongoing and failed states reuse the standard update status reader.

## Playoffs and pick identities

The latest completed regular-season week is shared by standings presentation, pick publication and Pick Watch. The latest scored leg remains authoritative for individual matchup and playoff reporting. The narrower cutoff is skipped for a confirmed league without playoffs. A missing or incompatible calendar cannot manufacture a pick movement. Existing confirmed draft slots still override estimates. Market quotes and Custom values retain their original paths.

Independent Day Traders arithmetic matched all franchise records and Points For through Week 13. Week 14 was scored and Week 15 was current. All 14 watched picks have supported Week 12 to Week 13 estimates. No tier changed in that comparison. The fixture control also proves a tier can move without changing a generic round price.

## Format and identity

The native Sleeper setting determines Best Ball, conventional or unknown lineup format. Automatic scoring retains depth, availability, projections and the recorded lineup. Verified manual leagues retain lock-aware legal moves and link chains. Unknown rules withhold manual instructions. Actual recorded scores and hypothetical comparisons remain distinct.

Current displayed names come from the compatible current franchise record when available. When that record explicitly lacks a verified name, Account keeps the missing-name state. When a league is cold, Account can use a previously verified name from the existing membership. That compact name belongs to the matching league, season, roster and owner or co-owner. Older reads cannot overwrite newer identity observations. Past seasons and transaction names remain independently recorded. Public evidence established a matching explicit Day Traders and Granite name, a matching Arkham roster without an explicit current franchise name, and no independently matched public Dynasty Best Ball league ID under the scoped lookup. Authorized signed-in production requires the account’s own access.

## Changed files

The application diff contains 42 paths. The separate publisher branch carries release evidence and guard configuration. It does not change the application tree.

| Purpose | Application files |
| --- | --- |
| Release identity and source guidance | `app_metadata.py`, `CHANGELOG.md`, `RELEASE_NOTES.md`, `ROADMAP.md`, `docs/SLEEPER_HISTORY.md` |
| Shared clock, scoped refresh, Home, Trade and Market | `dtos_app.py`, `src/core/intelligence/league_clock.py`, `routes/api.py`, `routes/home.py`, `routes/market.py`, `routes/trades.py`, `components/trade_workspace.py`, `static/js/home-opportunities.js` |
| Verified draft arrivals and roster capacity | `services/sleeper.py`, `services/franchise_planning.py`, `services/offseason_plan.py`, `components/offseason_plan.py` |
| Regular-season cutoff and exact pick context | `src/core/intelligence/season_calendar.py`, `src/core/intelligence/pick_context.py`, `services/pick_watchlist.py`, `src/ui/standings.py` |
| Format-aware coaching and postseason | `src/core/intelligence/lineup_review.py`, `services/matchup_season.py`, `services/season_review.py`, `services/playoff_readiness.py`, `src/ui/lineup_review.py`, `src/ui/matchup_season.py`, `src/ui/playoff_readiness.py`, `src/ui/upcoming_byes.py` |
| Saved-week franchise priorities | `services/front_office_brief.py`, `services/front_office_intelligence.py`, `services/team_trade_need.py`, `services/player_opportunities.py`, `components/front_office_planning.py`, `components/player_opportunities.py` |
| Current and historical franchise names | `src/core/accounts/store.py`, `src/core/team_identity.py`, `routes/history.py` |
| My Team guidance and Pick Watch summaries | `routes/teams.py` |
| Matched regression and existing-fixture contracts | `tests/test_league_data_accuracy.py`, `tests/test_offseason_plan.py`, `tests/test_team_headquarters.py` |
