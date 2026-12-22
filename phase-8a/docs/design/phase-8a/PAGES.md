# Page by page • build 2360

Each entry pairs the registered route with a sampled opening view. Text after each arrow is the proposed reading order. The bold action costs one activation from the relevant decision. Reveal its supporting records with one further named disclosure. Any edit, confirmation, provider request or search stays a separate explicit action. Restore the listed origin, selected row, focus, scroll, open sections, draft, filters and page after scope verification. Use native links and Enter for navigation, Enter or Space on disclosures and buttons, Escape and focus return in dialogs. Preserve form values where safe. Never restore secrets.

The image numbers refer to [screen specifications](SCREENS.md). Outside the drawn journeys they indicate a reusable pattern only. An opening sample with an error describes the observed recovery state. Access and evidence take priority over every layout.

### P01 · Account · `/account`

**Current** (public / account, 2-390-01) · Account Review your Sleeper account and open your active team. Secure Sleeper-backed front office access alpha Sleep…

**Plan** · Signed out or active identity → next connection step. **Open DTOS** → display name, Sleeper username, unverified ownership, active league, recorded franchise, rankings link, league switch, logout.

Return to Welcome or invoking menu. Keep these branches distinct — anonymous, unlinked redirect, no membership redirect, connected, logout. Reference 01. Source `routes/accounts.py:199 account_home`.

### P02 · Sign in · `/account/sign-in`

**Current** (public, 2-390-02) · DTOS — YOUR ACCOUNT Sign in Use the username and password you chose for DTOS. Secure Sleeper-backed front office acc…

**Plan** · Credentials → error above submit → recovery beside it. **Sign in** → username, password, registration link, recovery link, session redirect.

Return to Account. Keep these branches distinct — blank, invalid credentials, success redirect. Reference 01. Source `routes/accounts.py:211 sign_in_page`.

### P03 · Registration · `/account/create`

**Current** (public, 2-390-03) · DTOS — YOUR ACCOUNT Create account Create your DTOS account, then connect Sleeper. Secure Sleeper-backed front offic…

**Plan** · Account identity → password constraints → one-time code receipt. **Create account** → username, display name, password, registration errors, recovery code privacy, connection handoff.

Return to Sign in or connect. Keep these branches distinct — open, invalid, duplicate, code issued. Reference 01. Source `routes/accounts.py:234 create_page`.

### P04 · Recovery · `/account/recover`

**Current** (public, 2-390-04) · DTOS — YOUR ACCOUNT Recover account Use a one-time recovery code to restore secure account access. Secure Sleeper-ba…

**Plan** · Recovery requirements → form → replacement code warning. **Recover account** → username, recovery code, new password, invalid code, replacement code, session consequences.

Return to Sign in. Keep these branches distinct — blank, invalid, success. Reference 01. Source `routes/accounts.py:258 recover_page`.

### P05 · Connection · `/account/sleeper`

**Current** (signed-in setup, 2-390-05) · Connect Sleeper Find your Sleeper leagues, then choose your team. Secure Sleeper-backed front office access Connect …

**Plan** · Sleeper association limit → username → next league choice. **Connect Sleeper** → sleeper_username, public profile lookup, unavailable source, account conflict, ownership caveat.

Return to Account or leagues. Keep these branches distinct — no session, lookup error, unavailable, linked. Reference 01. Source `routes/accounts.py:298 sleeper_page`.

### P06 · Your leagues · `/account/leagues`

**Current** (signed-in setup, 2-390-06) · Your leagues Choose a connected league or add another league you belong to. Secure Sleeper-backed front office acces…

**Plan** · Active membership first → season rows → import or activate. **Open league** → league ID, season, team count, active indicator, saved connection, discovery failure, retry, import by ID, unmatched manager, preparation state, switch.

Return to New scoped Home or account. Keep these branches distinct — no identity, empty, discovered, saved fallback, import failed, activation. Reference 11. Source `routes/accounts.py:324 leagues_page`.

### P07 · Draft picks · `/picks`

**Current** (active league, 2-390-07) · Draft Picks How it works Open Trade Center Home Current traded picks are separate from past transfers. Your full own…

**Plan** · Current transfers → exact pick rows → past transfers. **View pick** → season, round, projected range, confidence, source roster, prior owner, current holder, transfer history, trade link.

Return to League. Keep these branches distinct — no transfers, current, past. Reference 02. Source `routes/draft.py:28 picks_page`.

### P08 · Front Office · `/front-offices`

**Current** (member / peer read, 2-390-08) · Front Office Intelligence How it works View teams Home Trade shortlist Decision History Season PerformanceWeekly Coa…

**Plan** · Selected franchise readout → main constraint → grouped report links. **Why this assessment?** → roster profile, transaction sample, partner tendencies, strengths, needs, planning views, shortlist, decision history, roster strategy, watchlist, manager grades.

Return to Team or League with selection. Keep these branches distinct — directory, selected, peer, missing, retained. Reference 13. Source `routes/front_offices.py:67 front_offices_page`.

### P09 · Decision History · `/front-offices/decisions`

**Current** (member / peer read, 2-390-09) · Decision History How it works View teams Home Front Office Franchise 100 · League 100 Franchise Franchise 100 Partne…

**Plan** · Selected seat and years → recorded move → outcome now. **Review decision** → franchise, up to three seasons, event type, exact asset, week, page, acquisition price, holding interval, trade outcome, rookie alternatives, waiver starts, drop follow-up, lineup decisions, missing sample.

Return to Filtered ledger. Keep these branches distinct — filtered, empty, trade, draft, waiver, drop, lineup, paged. Reference 13. Source `routes/front_offices.py:83 decisions`.

### P10 · Planning · `/front-offices/planning`

**Current** (own membership, 2-390-10) · Offseason Plan How it works Franchise 100 · League 100 Offseason overview Offseason planning Keep your options open …

**Plan** · Selected horizon and goal → priority → consequences before saving. **Review plan** → season performance, weekly coaching, competitive window, offseason priorities, draft war room, franchise value, dynasty view, protections, personal order, saved choice, eligible handoffs.

Return to Selected view and asset. Keep these branches distinct — season, coaching, window, plan, draft, value, dynasty, preference saved, stale binding. Reference 13. Source `routes/front_offices.py:126 planning`.

### P11 · Manager grades · `/fois`

**Current** (member / peer read, 2-390-11) · Manager grades How it works See manager rankings League History DTOS could not verify a current manager grade. Your …

**Plan** · Manager cohort and period → ranked assessments → coverage beside gaps. **Open manager profile** → area, period, rankings, tenure, grade, sample, completeness, retained status, method, evidence links.

Return to League reports. Keep these branches distinct — unavailable, current, retained, filtered. Reference 13. Source `routes/fois.py:449 fois_page`.

### P12 · Manager profile · `/fois/gms/{gm_id}`

**Current** (member / peer read, S-390-96) · Executive 1 — Executive Profile How it works GM Leaderboard League History ← GM Leaderboard MANAGER PROFILE Executiv…

**Plan** · Tenure and qualified finding → category reason → event links. **Why this grade?** → GM identity, results, trading, roster construction, drafting, evidence completeness, earlier grades, behavior dimensions, negotiation context, outcomes, activity, roster and bound partner links.

Return to Grades with area and period. Keep these branches distinct — no score, current, earlier, missing links, partner eligible. Reference 13. Source `routes/fois.py:480 gm_profile_page`.

### P13 · Commissioner Desk · `/commissioner`

**Current** (member specialist, 2-390-13) · Commissioner Desk How it works View teams Home See what changed, what matters, and what to do next in League 100. AC…

**Plan** · League and since date → consequential change → relevant tool. **Review changes** → active league, selected office, since, last sync, last error, action links, league activity.

Return to League tools. Keep these branches distinct — default, selected, since, partial, error. Reference 11. Source `routes/hq.py:29 commissioner_home`.

### P14 · Archive index · `/history`

**Current** (active league, 2-390-14) · League History How it works View teams Home League History Explore past seasons, completed moves and the story of ea…

**Plan** · Available seasons → coverage per year → search and export. **Open season** → season status, recorded counts, archive status, gaps, search, historical JSON download.

Return to League. Keep these branches distinct — no archive, partial, available, download. Reference 11. Source `routes/history.py:103 league_history_page`.

### P15 · Season archive · `/history/{season:int}`

**Current** (active league, H-390-86) · 2023 Season Archive How it works View teams Home Review draft decisions ← History Index 2023 Season Archive Status: …

**Plan** · Confirmed finish or provisional table → weeks → draft and leaders. **Review week** → champion evidence, podium, record, tiebreak basis, weekly matchups, official totals, season leaders, draft counts, transaction counts, historical franchise IDs.

Return to Season card. Keep these branches distinct — missing, provisional, bracket confirmed, expanded week. Reference 11. Source `routes/history.py:228 history_season_page`.

### P16 · Historical player · `/history/player/{player_id}`

**Current** (active league, 2-390-16) · Player 1-QB-0 — Historical Performance How it works View teams Home Player 1-QB-0 · Historical Performance Observed …

**Plan** · Dated production by season → missing weeks → observations. **See season evidence** → player ID, historical league, weekly fantasy scores, starts, usage, availability, coverage, connected dossier, originating trade.

Return to Trade or dossier. Keep these branches distinct — sparse, available, trade return. Reference 04. Source `routes/history.py:315 player_history_page`.

### P17 · Historical franchise · `/history/team/{franchise_id:path}`

**Current** (active league, H-390-87) · Chase Bank — Franchise History How it works View teams Home Franchise History Decision HistoryExplore this franchise…

**Plan** · Seat and aliases → dated results → roster and events. **See roster observations** → franchise ID, season, ownership association, recorded roster, weekly record, events page, transaction links, uncertainty.

Return to Season and row. Keep these branches distinct — unknown, observed, paginated. Reference 11. Source `routes/history.py:336 team_history_page`.

### P18 · Home · `/`

**Current** (active league, 2-390-18) · Franchise 100You Record 6-4-0 League rank #1 Points / week — Dashes show figures we can’t confirm. Do this first Rev…

**Plan** · Earliest expiring action and downside → supported matchup → change ledger. **Review lineup or named priority** → record, rank, points per week, goal, backup lock, submitted and suggested move, capital gaps, sync status, matchup, byes, report, completed trades, news ordering, pick movement, opportunities, review baseline, tracking consent, conflict, historical links.

Return to Exact Home item. Keep these branches distinct — first visit, urgent, missing data, weekly, offseason, playoffs, tracking off, changed, reviewed, stale write, delayed. Reference 01. Source `routes/home.py:87 home`.

### P19 · League · `/league`

**Current** (active league, 2-390-19) · League Standings Team details 2026 season · Reporting week unavailable · Sleeper records and points · DTOS-organized…

**Plan** · Highlight own record and cutoff → supported matchup → pathways. **View playoff race** → official record, points for, ties, ordering basis, streak, prior rank, cutoff, projected paths, dynasty standings, outlooks, week, matchups, partner tendencies, specialist links.

Return to Selected week and standings row. Keep these branches distinct — regular, playoffs, ties, unavailable, expanded standings, projected. Reference 11. Source `routes/home.py:413 league`.

### P20 · Pick dossier · `/picks/{pick_id}`

**Current** (active league, H-390-89) · 2026 Round 2 Pick — Pick Details How it works Open Trade Center Home ← Back to original trade timeline 2026 Round 2 …

**Plan** · Year round and origin → holder and price → path through draft. **Trace this pick** → exact ID, original team, current owner, confirmed slot, estimated range, pricing evidence, valuation date, ownership changes, conversion, trade context.

Return to Decision ledger or Market or Trade or team. Keep these branches distinct — missing, estimated, confirmed, exercised, transferred. Reference 05. Source `routes/historical_assets.py:131 pick_page`.

### P21 · Trade timeline · `/trades/history/{transaction_id}`

**Current** (active league, H-390-92) · Historical Trade Timeline How it works Review Teams Home ← Back to transaction history Original completed trade Day …

**Plan** · Original whole exchange → then and now → legal replay only if supported. **Review outcome** → transaction ID, original packages, historical Market basis, current holdings, pick conversion, partial subtotal, later package links, production window, official margin, keep replay, present restrictions.

Return to Decision filters or feed. Keep these branches distinct — missing, recorded, outcome, keep, withheld, linked package. Reference 10. Source `routes/historical_assets.py:288 historical_trade_page`.

### P22 · Trade production fragment · `/trades/history/{transaction_id}/production`

**Current** (active league, H-390-93) · to transaction history Original completed trade Day Traders · 2026 · Mar 1, 2026 · 02:07 UTC Assets sent and receive…

**Plan** · Within trade → holding window and points → scored weeks. **Show production** → transaction ID, generation, teams, direct starts, common weeks, missing records, reload requirement.

Return to Timeline disclosure. Keep these branches distinct — loading, changed generation, failed, loaded. Reference 10. Source `routes/historical_assets.py:330 historical_trade_production`.

### P23 · Search · `/search`

**Current** (active league, 2-390-23) · Search How it works View teams Home DTOS Search Players, picks, franchises, trades, or transaction IDsSearch Enter a…

**Plan** · Query → groups by entity → exact result identity. **Search** → query, players, draft picks, franchises, trades, transaction IDs, result links.

Return to Query and selected hit. Keep these branches distinct — untouched, empty, matched. Reference 05. Source `routes/historical_assets.py:434 search_page`.

### P24 · Week schedule · `/matchups`

**Current** (active league, 2-390-24) · Week 1 Matchups How it works Review Teams Home Week Week 1 Go to week Season schedule · browse a week Week 1 · Curre…

**Plan** · Week picker → current pairings → schedule disclosure. **Open matchup** → season, week, schedule, opponents, completed scores, submitted projections, byes, pending source.

Return to League week. Keep these branches distinct — unprepared, current, prior, future, schedule open. Reference 12. Source `routes/matchups.py:215 matchups_page`.

### P25 · Matchup · `/matchups/{matchup_id}`

**Current** (active league, S-390-98) · Week 2 Matchup How it works Review Teams Home Previous week Next week Week Week 1 Week 2 Week 3 Week 4 Week 5 Go to …

**Plan** · Named sides and score basis → signed swing → compare lineups. **Compare lineups** → week, matchup ID, submitted starters, optimal alternatives, automatic scoring, actuals, projections, flex assignment, absences, substitution timing, missing slots, scoring basis.

Return to Week and pairing. Keep these branches distinct — not ready, manual, automatic, unknown, partial, completed, expanded. Reference 12. Source `routes/matchups.py:220 matchup_detail_page`.

### P26 · Weekly report · `/reports/weekly`

**Current** (active league, 2-390-26) · Weekly League Report How it works View teams Home League 100 · 2026 · Week 1 No report for this week Season Week Ope…

**Plan** · Week outcome → biggest supported change → evidence by story. **Review week evidence** → league year, reporting week, retained source, matchup facts, scoring, narrative basis, unavailable weeks.

Return to Week selector. Keep these branches distinct — current, retained, absent, partial. Reference 11. Source `routes/weekly_report.py:16 report_page`.

### P27 · Custom rankings · `/account/my-dtos`

**Current** (own membership, S-390-94) · My DTOS Account Neutral DTOS Custom DTOS Custom pricing: Absolute Slot · compare methods Create Custom Rankings Sear…

**Plan** · Saved mode and method → order versus Market → explicit save status pending decision. **Save rankings (proposed only)** → Neutral, Custom, Absolute Slot, Relative Priced-Order, method preview, initialize, search, position, pagination, exact picks, drag, move, immediate reorder write, tier boundary, Target, Avoid, Protect, removal, restart, missing prices, publication review, saved revision, recovery, compatibility.

Return to Market state or account. Keep these branches distinct — loading, uninitialized, pending, editing, preview, reorder save, conflict, retry, restored. Reference 07. Source `routes/personal_rankings.py:84 editor`.

### P28 · Welcome · `/welcome`

**Current** (public, 2-390-28) · Skip to main content D TOS Sign In DYNASTY FOOTBALL · SLEEPER A clearer view of your dynasty. Understand your team, …

**Plan** · Value statement → explore three examples → create account. **Explore the Demo** → skip link, sign in, registration, team starters, replacements, exact capital, trade example, personal ranking move, untouched Neutral, sample scoring and limits, setup instructions.

Return to Demo anchor or account. Keep these branches distinct — anonymous, team, trade, values, nested evidence, slash redirect. Reference 01. Source `routes/public_entry.py:22 welcome`.

### P29 · Settings · `/settings`

**Current** (active league, 2-390-29) · League Settings How it works Review Sync Status Home Sync Status Your league rules Lineup and roster spots QB 2 RB s…

**Plan** · Current rules or update status → next permitted action → rule groups. **Review Sync Status** → league identity, scoring settings, repeated starting slots, roster limits, league format, timing, sync error, last successful update, explicit refresh, build information.

Return to Caller in same league. Keep these branches distinct — rules, sync, pending, failed, ready. Reference 11. Source `routes/settings.py:83 settings_page`.

### P30 · Team directory · `/teams`

**Current** (member / peer read, 2-390-30) · Member request opens own HQ through middleware. Directory cards exist in the unbound handler.…

**Plan** · Your team first when directory available → comparable rows → roster. **View team** → manager, franchise, you marker, grade, performance, players, starters, firsts, total future picks, assessment coverage.

Return to League standings. Keep these branches distinct — membership scoped, directory, unassessed. Reference 11. Source `routes/teams.py:447 teams_page`.

### P31 · Playoff checklist · `/teams/{roster_id}/playoff-lineup`

**Current** (own membership, 2-390-31) · Playoff lineup checklist How it works View teams Home DTOS could not verify a current playoff week for this league. …

**Plan** · Verified postseason week → earliest problem → covered slots. **Review playoff lineup** → roster ID, active league check, playoff week, starter needs, projections, reserves, locks, unsupported evidence.

Return to My Team lineup. Keep these branches distinct — other seat denied, unconfirmed, available, partial. Reference 03. Source `routes/teams.py:474 team_playoff_lineup`.

### P32 · Team HQ · `/teams/{roster_id}`

**Current** (member / peer read, 2-390-32) · F1 MANAGER: OWNER 1 Franchise 100You 6-4-0 · #1 of 3 Roster Lineup Byes Picks Players Outlook Depth Targets Full Ros…

**Plan** · Direction and largest actual risk → section jumps → roster groups. **Why QB depth?** → manager, record, rank, strategy, roster, outlook, depth, targets, full roster, prices, position grades, active count, taxi, IR, projection holes, replacements, submitted starters, suggested lineup, linked moves, byes, picks and watchlist, trade actions.

Return to Origin row and hash. Keep these branches distinct — owner, peer, roster, outlook, depth, targets, lineup, submitted, byes, bye week, picks, missing roster. Reference 02. Source `routes/teams.py:489 team_detail_page`.

### P33 · Trade hub · `/trades`

**Current** (active league, 2-390-33) · Trade Intelligence How it works Review Teams Home League data is available. Trade search checks availability when yo…

**Plan** · Choose office if needed → deadline → Find or Evaluate with saved access. **Choose trade workflow** → manager selection, current window, active franchise, pricing scope, workflow shortcuts, partner links, comparison tray.

Return to Home or team. Keep these branches distinct — no context, selected, closed, stale. Reference 08. Source `routes/trades.py:315 trades_page`.

### P34 · Build a Trade · `/trades/create`

**Current** (active league, 2-390-34) · Trade Center How it works Build a Trade Find a trade Evaluate an offer Franchise 100 → Choose partner · Active leagu…

**Plan** · Editable sides → value difference → run explicit preview. **Evaluate trade** → active team, partner, temporary strategy, personal method, position filters, selected order, locks, exact pick origin, remove, review, saved draft, reset.

Return to Draft and invoking asset. Keep these branches distinct — empty, editing, invalid, waiting, evaluated, returned. Reference 09. Source `routes/trades.py:384 create_trade_page`.

### P35 · Calculator · `/trades/calculator`

**Current** (active league, 2-390-35) · Trade Center How it works Trade Calculator Find a trade Evaluate an offer Franchise 100 → Choose partner · Active le…

**Plan** · Paired totals and asset prices → price gauge → separate verdict and two football impacts. **See who moves** → per asset Market, Custom, exact totals, signed difference, missing price, even range, eligibility, verdict, partner reason, negotiation limits, independent lineups, depth, roster space, draft capital, Balance, variants, saved comparison, history, failed retry.

Return to Same package and open review. Keep these branches distinct — untouched, one side, both sides, missing, preview, evaluated, balanced, failed Balance, stale reevaluation, comparison, saved, restored. Reference 10. Source `routes/trades.py:388 calculator_page`.

### P36 · Trade For · `/trades/trade-for`

**Current** (active league, 2-390-36) · Trade Center How it works Trade For Find a trade Evaluate an offer Franchise 100 → Choose partner · Active league · …

**Plan** · Target and verified seller → cheapest send versus fit → partner cost. **Find offers for target** → target, owner, need fingerprint, expired handoff, strategy, offseason, locks, exact gross send, extras received, best fit, variants, Make It Cheaper, comparison.

Return to Market query or target. Keep these branches distinct — setup, expired, invalid ownership, searching, capacity, none, offers, repair, failed, returned. Reference 08. Source `routes/trades.py:392 trade_for_page`.

### P37 · Shop · `/trades/shop`

**Current** (active league, 2-390-37) · Trade Center How it works Shop Asset Find a trade Evaluate an offer Active league · League 100 · Shop: All eligible …

**Plan** · Outgoing identity → return preference → plausible counterparties. **Find returns** → asset, team scope, all eligible partners, preference, locks, exclusions, goal, positional fit, reserve evidence, coverage, variants, saved offer.

Return to Player or roster row. Keep these branches distinct — setup, owner changed, searching, none, blocked, offers, review. Reference 08. Source `routes/trades.py:396 shop_asset_page`.

### P38 · Recommended · `/trades/recommended`

**Current** (active league, 2-390-38) · Trade Center How it works Recommended trades Find a trade Evaluate an offer Franchise 100 · Active league · League 1…

**Plan** · Strategy and constraints → one full offer → grouped variants. **Review offer** → incoming position, goal, partner binding, need fingerprint, protection list, deadline, optional class, original verdict, cost, two team effects, warnings, alternative routes, empty reason, shortlist, compare.

Return to Filters and exact offer. Keep these branches distinct — initial, closed, stale, capacity, searching, failed, zero, optional, endorsed, alternatives, expired link, return. Reference 08. Source `routes/trades.py:400 recommended_trades_page`.

### P39 · Shortlist · `/front-offices/shortlist`

**Current** (own membership, 2-390-39) · Trade shortlist How it works Review Teams Home Original evaluations and dates. Open an offer to check current eviden…

**Plan** · Recorded date and verdict → current restrictions → original review. **Open saved offer** → offer ID, date, named assets, exact prices, strategy, original method, baseline week, signed impact, principal risk, partner reason, remove, scenario import.

Return to Shortlist item. Keep these branches distinct — empty, saved, retained, unavailable, removed, restored. Reference 08. Source `routes/trade_shortlist.py:95 shortlist_page`.

### P40 · Transactions · `/transactions`

**Current** (active league, 2-390-40) · Transactions Center How it works Current-week activity Search and filters Date ↓ Type Teams involved Assets exchange…

**Plan** · Period and scope → completed event by ID → asset legs. **Search and filters** → team, owner, type, player, pick, date range, text, season, week, status, sort direction, page size, archive gaps, activity counts, FAAB, refresh, timeline.

Return to League or filtered page. Keep these branches distinct — current, all history, filtered, paged, empty, invalid, refresh error. Reference 11. Source `routes/transactions.py:276 transactions_page`.

### P41 · Projection fragment · `/players/{player_id}/projections`

**Current** (active league, 2-390-41) · Weekly Sleeper projections Week 1 · No Sleeper projection for this week There are no saved Sleeper projections for t…

**Plan** · Week and projection availability → source → recovery. **Show projection** → player, requested week, scoring, source, freshness, missing cause, active week unchanged, return section.

Return to Player week control. Keep these branches distinct — loading, absent, available, request failed. Reference 04. Source `routes/transactions.py:446 player_week_projection`.

### P42 · Player · `/players/{player_id}`

**Current** (member / peer read, 2-390-42) · Player 1-QB-0 — Player Intelligence How it works P1 Player 1-QB-0 QBBUF My Team Shop Asset View owning franchise Mar…

**Plan** · Identity status and ownership → measured production beside price → contextual action. **View game log** → player ID, team, position, owner, injury, rank basis, price, projection week, scoring, usage, recent workload, live sources, assessment, career observations, transactions, Shop or Trade For, watch.

Return to Caller with section and selected player. Keep these branches distinct — own, other, free agent, ambiguous, injured, sparse, expanded, returned. Reference 04. Source `routes/transactions.py:461 player_page`.

### P43 · Analysis tools · `/brain`

**Current** (member specialist, 2-390-43) · Analysis tools How it works View teams Home Evidence for this league DTOS has not prepared a valuation evidence snap…

**Plan** · League evidence readiness → limitations → technical detail. **Review valuation evidence** → brain health, prepared valuation evidence, data coverage, source explanation, unavailable status.

Return to Specialist caller. Keep these branches distinct — unprepared, ready, expanded. Reference 05. Source `routes/valuation.py:239 brain_dashboard`.

### P44 · Calibration · `/valuation/calibration`

**Current** (member specialist, 2-390-44) · Market Calibration Dashboard How it works View teams Home Automated Market Calibration See how closely DTOS prices m…

**Plan** · Comparable sample first → qualified score → divergence groups. **Inspect provider evidence** → audited count, comparable count, score, freshness, provider agreement, category breakdown, recommendations, historical evidence, existing exports.

Return to Analysis tools or caller. Keep these branches distinct — absent, partial, available, expanded. Reference 05. Source `routes/valuation.py:255 valuation_calibration_dashboard`.

### P45 · Market · `/market`

**Current** (active league, 2-390-45) · Market How it works League data is available. Trade search checks availability when you start. Last successful leagu…

**Plan** · Search and active scope → aligned ranked prices and dated changes → row evidence. **Review asset evidence** → query, position, availability, sort, direction, page, limit, selected ID, movement, personal link, ownership, trend milestones, start and end, checkpoint exceptions, trading ease, confidence, movers, roster prices, guidance, watchlist, bye pickups, compare drop, full table.

Return to Exact query scroll and row. Keep these branches distinct — preparing, paused, deferred, failed, search, empty, sorted, paged, selected, trend expanded, bye shortlist, pickup versus drop, return. Reference 05. Source `routes/market.py:581 market_page`.

### P46 · Opportunities · `/market/opportunities`

**Current** (own membership, 2-390-46) · Market opportunities How it works View teams Home Franchise 100 · No saved goal All opportunities My roster Watchlis…

**Plan** · Goal and evidence age → action by ownership → watched changes. **Review player** → query, watch scope, selected player, ownership, signals, personal overlay, watch intent, limit of 80, add, update, remove, stale league, source dates.

Return to Watchlist or Market row. Keep these branches distinct — all, watch, empty, personal, changed, limit, conflict. Reference 05. Source `routes/player_opportunities.py:110 opportunities`.

### P47 · Roster Space · `/front-offices/roster-space`

**Current** (own membership, 2-390-47) · Roster Space Planner How it works View teams Home Franchise 100 · 2026 Sleeper’s active limit or player assignments …

**Plan** · Capacity per bucket → all in and out → projected obligations. **Preview roster moves** → basis, mode, strategy, player additions, exact picks, outgoing players, active count, IR eligibility, taxi, rookie class, future picks, invalid move, trade handoff.

Return to Move list and source. Keep these branches distinct — initial, partial, full, edited, custom unavailable, stale, preview. Reference 02. Source `routes/roster_space.py:29 roster_space`.

### P48 · Scenarios · `/front-offices/scenarios`

**Current** (own membership, 2-390-48) · Scenario Planner How it works Preview only · Franchise 100 · League 100 · 2026 Start with your current team Try trad…

**Plan** · Current team versus saved scenario → ordered steps → change preview. **Preview step** → name, goal, season, revision, binding, saved list, create, edit, rename, duplicate, reset, delete confirmation, undo, add step, remove step, shortlist import, evaluation, refresh, stale basis, step errors.

Return to Selected scenario and step. Keep these branches distinct — new, saved, editing, offer, shortlist, import, preview, evaluate, refresh, undo, conflict, delete. Reference 02. Source `routes/scenarios.py:401 open_planner`.
