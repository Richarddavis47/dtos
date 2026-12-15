# Manager Report Cards

## Evidence and comparison contract

Manager Grades and Executive Profile read the same current league assessment. Preserve the original manager, franchise, period, version, date and qualifications. Current holdings, current-year additions and the most recent scored regular-season lineup are franchise context only. Join using the actual selected league, verified dynasty root, roster and matching owner. Do not infer who set a lineup from roster ownership. Preserve exact recorded packages and link to the existing trade and franchise history. The profile reads one prepared team sample and at most one weekly optimization. No provider calls, trade discovery, grade regeneration, new historical archive or page cache are needed.

The existing scoring service takes the weighted mean of active and provisional contributing measurements within each category. It converts that mean x to a grade using 70 + 0.75 × (x − 50), bounded to 0–100. Letter thresholds remain in configuration.py. Results carry 30%, trading 25%, roster construction 20%, drafting 15% and waivers 10%. At least two scored categories are required for an overall grade. The denominator is the sum of their supported weights. Lineup management has no independent grade weight. Neither confidence nor later outcomes are added as extra quality points. Existing provisional grades can be displayed without qualifying for a comparative claim.

Ranks count one plus strictly higher overall grades in the comparable group including the subject. Ties share a place. The category reference is the median of the other matching managers only. There must be at least one other matching manager. The median limits the influence of a single exceptional peer. The older API rank remains a legacy list ordinal for compatibility. Use comparison_rank and comparison_size for report standings.

Compare only revalidated current records in the same league, grading configuration and model with the same continuous, fully covered seasons, league sizes, game counts, verified finishes, category weights and contributing measurements. Use the configured three-season minimum for historical comparisons. For trades and drafts require full measured coverage, matching sample sizes and the existing floors of three and two respectively. No waiver-quality comparison floor has been validated, so report individual measurements only when that category contributes. Do not combine these separate comparison groups into a single league-wide order. Compare categories independently even when overall samples differ.

Compare only consecutive same-size finishes for the short-term direction. It is a change in franchise results, separate from manager skill. No historical trend is inferred by subtracting different versions of an assessment. A large trade can still move the established mean in a small sample. A change of 60 points on one decision among three changes that mean by 20 points and its unsaturated category by 15. Report the sample, avoid generalizing from a single decision, and preserve the inputs on revision. The existing methodology does not control for all differences in opportunity or opponent strength.

## Registry and implementation inventory

Each registry entry appears once. Status is based on the calculation and input path, independent of whether a particular league has the required history. Registration and default provisional status alone establish no calculation.

### Operational when supported

ResultsScorer and CompetitiveCycleAnalyzer supply the following from verified completed seasons. The report exposes records, playoff outcomes, final positions and comparable category grades. Conversion statistics require the corresponding opportunities.

- `championships`, `championship_game_appearances`, `final_four_appearances`, `playoff_appearances`, `regular_season_winning_percentage`, `sustained_winning_seasons`, `average_finish`, `best_finish`, `worst_finish`, `championship_conversion_rate`, `playoff_advancement_rate`, `contention_window_length`, `reload_efficiency`, `rebuild_duration`, `long_term_competitive_consistency`.

Decision counts are descriptive. The trading process uses equal contributions from historically rated trades, with a minimum of three. Later quality measurements are distinct from price changes in Market points.

- `trade_activity`, `waiver_activity`, `value_captured_at_transaction_time`, `subsequent_asset_value_change`.

### Conditional or incomplete

These need explicit observations that a bare transaction cannot supply. Only justified premiums of over 0 through 20 percent with a positive championship outlook change can enter the established premium measure. Other entries in this group describe outcomes only.

- `overpay_efficiency`, `productive_trade_activity`, `recovery_from_unsuccessful_trades`.

The engine accepts these inputs but historical picks and claims alone lack decision ratings, expected selection values and measured returns. Current receipt prices cannot backfill them. The report separately exposes draft-round outcomes, rostered production and known bids.

- `value_over_expected_draft_slot`, `pick_value_realization`, `waiver_value_created`, `faab_efficiency`.

The service admits these existing roster inputs only with a matching owner. Historical roster references alone are disconnected from the numeric scoring path. The card exposes any actual supplied measurements.

- `starting_lineup_strength`, `roster_flexibility`, `depth`, `positional_balance`, `injury_resilience`, `asset_liquidity`, `competitive_window_coherence`.

### Existing data supports context without a registry score

Partner samples, package histories, pick transfers, seasonal production, rookie comparisons, roster and competitive-window views supply observations for the following. No validated mapping from these observations to individual skill exists. Keep their descriptive purpose.

- `repeat_trade_partner_access`, `future_capital_management`, `roster_need_alignment`, `competitive_window_alignment`, `elite_player_concentration`, `replacement_level_exposure`, `age_curve_alignment`, `bench_utility`, `quarterback_strength_in_superflex`, `tight_end_advantage`, `future_pick_support`, `contender_readiness`, `rebuild_readiness`, `positional_context`, `drafted_player_retention_value`, `drafted_player_trade_value`, `top_four_rookie_pick_utilization`, `mid_and_late_pick_efficiency`.

### Missing historical baselines or outcome definitions

These require compatible past prices, roles, availability, replacement costs, maturity periods or validated class and outcome definitions beyond the registered name. The engine has no grade for them.

- `market_timing`, `buy_low_effectiveness`, `sell_high_effectiveness`, `asset_liquidity_gained_or_lost`, `optionality_created`, `trade_adaptability`, `dead_roster_percentage`, `window_extension_efficiency`, `rookie_draft_hit_rate`, `early_round_hit_rate`, `late_round_hit_rate`, `player_development_captured`, `breakout_identification`, `bust_avoidance`, `prospect_to_production_conversion`, `draft_class_strength_adjustment`, `proven_player_preference_effectiveness`, `free_agent_decision_quality`.

### Unsupported attribution

Completed deals cannot reveal alternative offers, intent, causal title effects or private forecasts. Do not award scores for these entries from public activity.

- `championship_impact_acquisitions`, `relationship_capital`, `league_market_exploitation`, `missed_opportunity_analysis`, `championship_probability_created`, `multi_year_championship_outlook`, `talent_forecasting_accuracy`.
