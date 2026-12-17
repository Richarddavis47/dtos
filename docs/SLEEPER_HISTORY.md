# Sleeper history and manager reporting

Use the [official Sleeper API](https://docs.sleeper.com/) first. Check an existing compatible record before fetching it again. The documented routes describe what a response can contain. They give no guarantee of permanent availability. Availability can differ between weeks of one season. Preserve recoverable archives. Never delete an earlier record on the assumption that a fresh fetch can replace it.

## Source and retention inventory

A identifies first-choice retrievable facts. B is a bounded working set. C is a derived result. D requires small durable records when available. E means the fact cannot be established from the listed sources. A and B can apply to the same resource. D describes what must survive when only current facts are returned by a refresh.

| Fact | Route or approved integration | Policy and limits |
| --- | --- | --- |
| League identity, previous league, season, format and scoring | league/{id} | A/B. Follow unique previous_league_id links only. D for the historical settings fingerprint and ordered starting requirements when they can change. |
| League users, team names, roster owner, co-owners, current starters, IR, taxi and roster | league/{id}/users and rosters | A/B. D for observed names, owner changes and reserve state with time. E for exact intra-season tenure from season owners alone. |
| Weekly player list, ordered starters and official totals | league/{id}/matchups/{week} | A/B. The documented bench operation is set difference. Per-player scores, starter scores and overrides are checked independently when present. C for all-play, slot and membership results. D for corrections and original decision context. |
| Legal substitutions, position changes, game locks and absences | Weekly receipts, retained eligible pools, approved schedules and Sleeper player evidence | D. E if no compatible time-specific proof exists. A positive bench score cannot prove availability. |
| Trades, waiver claims, free agents, drops and FAAB | league/{id}/transactions/{week} | A/B by period including the supported offseason bucket. C per completed transaction, franchise and holding interval. D for exact dates, picks, creator and ownership references in retained decisions. Missing bids differ from zero. E for an unrecorded rejection or private intention. |
| Draft identity and type, selections, original picks and transfers | league/{id}/drafts, draft/{id}/picks, league/{id}/traded_picks | A/B. C for exact conversions and matched class scoring. D for historical slot, tier and price observations. E for individual selection times without a source clock. |
| Standings, Max PF, finish and playoff rounds | rosters, matchups, winners_bracket and losers_bracket | A/B for source rows. C for standings through verified periods. D for authoritative corrections. Require bracket confirmation for advancement. |
| NFL state and player directory | state/nfl and players/nfl | A/B shared across leagues, using existing refresh cadence. D for historical eligibility and lock context. Today's directory cannot date a position change. |
| Fantasy scores and projections | Sleeper results and existing approved Sleeper projections | A/B for results when present. D for projections observed before lock. E for missing forecasts. |
| Trade-time Market comparisons | Existing Neutral Market observations and price-scale checks | D for compatible dated observations, original basis, source and retrieval clocks. E when the earliest compatible quote came later. |
| Account-specific data | Existing authenticated storage | D for Custom boards, pricing methods, drafts, plans, goals and watchlists. Keep this separate from shared league observations. D for historical assessment inputs and grade qualifications. |

## Processing contract

Use existing bounded sync, shared provider calls, retry and cooldown controls, season cache and admission protections. Fetch league-week data once during preparation. A report may reduce prepared rows or read one selected prior season. Never fetch per manager, player or chart on navigation. The season cache already retains source sections. No new archive, poller, provider, prediction store or duplicate catalog is needed. Keep historical grades marked RETAINED / NOT REVALIDATED until revalidated.

Weekly receipts bind league, week, scoring rules, starter order, membership, designations, eligible positions and compatible game clocks. An ordinary sync must observe the roster in time. Later refreshes, missing schedules, changed rules, rescheduled games and midweek moves can leave only part of a week verifiable. Preserve earlier valid observations across failed refreshes via the existing weekly and value archives. Never combine different rosters to fill gaps.

Report official results independently. A commissioner override takes precedence, including zero. Reject conflicting player scores. Full hindsight optimization requires the complete compatible pool and scores. Use the existing legal lineup solver. A proved one-slot change fixes everyone else in place and requires both players to have been eligible together before lock. Show it as a lower bound only. The absence of a swap does not establish an efficient lineup. Forecast comparisons require independent pregame projections. Automated scoring receives no manual coaching grade.

For current and prior seasons use the league, season and franchise seat within the verified chain. A season owner is an association. An exact recorded actor may support a narrower finding. Co-managers and unresolved takeovers prevent individual credit. Never infer identity from a team name or transfer the current owner's record to a prior owner.

Count each completed move once. The quick view limits input to 2,000 transactions and 1,024 selections and shows up to 60 additions. Count only measured membership weeks strictly after entry and before departure or reacquisition. Exclude ambiguous boundaries. A completed rookie draft's last pick can establish an upper bound via an independently dated season start, later transaction leg or matching pregame observation. No exact selection date follows from that bound. Compare rookies only within one draft and round using the same measured weeks. That comparison follows the player, including later teams. Keep it separate from production received by the drafting franchise.

Package totals, current prices, performance received and later asset movement answer different questions. Do not sum overlapping samples. Trade Trees retain whole packages. Never divide a later package return among its component players. Counts, consolidation patterns and sample sizes are context only. Never use them to reverse an offer rejection, infer a manager's intent, or grade skill.

## Decision History

Decision History filters the existing completed franchise ledger before pagination. The league and franchise must be present in the active account context. Filters can select three seasons, a decision type and an exact asset. Follow-up uses the selected seasons' verified matchup, draft and transaction sections. The view makes no Sleeper calls and saves no new history.

Trade outcome keeps the original Market comparison on its existing timeline. It shows current prices from the same neutral pricing path used for franchise value. Current assets require a matching observation and a continuous observed path. Exchange receipts are exclusive only when every asset surrendered by that side came from the reviewed trade. Otherwise the later package stays together. Each explicit review follows at most six packages and 32 original assets. Verified holdings with missing prices qualify the subtotal. An exercised pick receives no unused pick quote.

Fantasy scoring compares the first four regular-season weeks after the source transaction period, using only weeks with known scores for every player on both sides. Direct starting contributions use the existing strict entry and exit bounds. The optional keep-the-players replay uses the verified full roster and eligible pool from the first regular-season week after a two-team player-only trade. The observed window must follow completion and precede kickoff. The recorded transactions must rule out intervening moves involving either participant through kickoff. Replay compares two independently optimized legal lineups, while official scores and margins remain separate. Corrections that cannot be reconciled, missing clocks, automatic lineups and unproved downstream assumptions withhold the replay. A supported change can affect one weekly result. Later results are outside that comparison.

Draft alternatives use consecutive later picks in a completed, recognized rookie-only draft. Keeper settings, duplicate picks and unknown formats can withhold comparisons. The scoring comparison uses the same recorded weeks, measured from the selected player's post-draft holding period. This measures subsequent production. It carries no draft-day grade. Waiver coaching counts starts only where every scored week in the sampled stay has a known lineup role. At least three such stays support the displayed sample. Zero starts, missing roles and missing acquisition cost remain distinct.

## Current league and historical views

The NFL clock applies to the same NFL season. An active league can keep
showing its saved record and completed weeks when Sleeper has advanced.
Label the saved week and last successful update, and direct the manager to
the existing league update. Ordinary reads do not synchronize the league.
The service checks the small Sleeper NFL state in maintenance. The read
does not start per-league work. Late observations cannot turn the clock back.
Refresh controls are tied to the selected league, including after switching.

Keep the latest scored matchup distinct from the latest completed regular
season week. Regular-season standings movement and pick estimates share the
regular-season cutoff. The matchup recap can advance to a playoff week
without changing that cutoff. A confirmed rookie draft slot still has priority
over any estimate. Market quotes and personal values keep their present rules.

A draft selection is a history record. An absent drafted player counts as a
possible pending arrival only with evidence of a later selection than the roster
read, no current ownership, and no intervening known or ambiguous movement
that invalidates the finding. A named pending arrival is possible during a live
draft or just after it finishes. Older, missing or conflicting assignments do
not add roster obligations.

Sleeper's league-specific Best Ball setting determines which coaching actions
are appropriate. Automatic scoring uses eligible roster depth and can still
show analytical lineups. An unknown format cannot support a manual lineup
instruction. Preserve actual Sleeper scores and the original recorded starters
in either case.

A current franchise name belongs to a verified league, season and roster
association. Retain the compact name in the existing account membership at
preparation or restoration, with owner and co-owner checks and observation
ordering. Historical transactions and season aliases keep their recorded names.
