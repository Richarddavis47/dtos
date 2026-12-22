# DTOS Phase 8A • Sitewide design and preservation audit

**Planning proposal · 22 December 2026 · PARTIAL evidence · No release decision**

[Owner review](OWNER.html) · [All captures](GALLERY.html) · [Page plans](docs/design/phase-8a/PAGES.md) · [13 design decisions](docs/design/phase-8a/DECISIONS.md) · [Fields](audit/fields.csv) · [Coverage](audit/coverage.csv) · [Scout](SCOUT.md)

The first redesign priority should be the decision and its consequences. On the equal-price fixture, the application recommends caution while the nearby action offers to even out a price that is already equal. Putting the evaluator’s verdict, both signed lineup effects and the partner’s objection before price repair would make that decision understandable. On My Team, the existing fast section links work. Keep them and put the largest supported risk before the roster. On League, preserve the early standings and playoff cutoff. A large promotional matchup would move useful information down.

## Status and limits

| Status | Evidence |
|---|---|
| PASS | Original manifest verified. Opened 13/13 original PNGs at native resolution. Current remote main exactly matches the supplied baseline. 303/303 method/path entries classified. 45/45 seeds matched. No duplicate method/path. Documentation-only diff and separate instruction patch checked. |
| PASS on controlled checks | All five widths reproduced the equal-price response, both signed impacts, open prices after contextual Back and no second evaluation. All five reopened historical production without another fragment GET. Lineup returned to the player at 390px. |
| PARTIAL | 48/48 page or fragment paths have source plans and local observations, including error, conditional or rewritten cases. 461 current frames, 427 recorded as 200, 28 as 404, five as 409 and one as 422. These count frames including expanded and return views, not independent requests. Four rule sets were exercised for 13 common probes each at 390px. One rule set got the broader five-width sweep. |
| PARTIAL | 1,052 coverage rows including 461 observations and 591 checklist entries. 936 preservation rows include 26 deeper traces. 6,215 rendered fragment occurrences, 6,881 Python key sites and 1,137 interaction markers supplement them. These are overlapping evidence sets. A complete count of distinct semantic facts across all conditional data is unknown. No full parity sign-off. |
| BLOCKED | Final 7B delta requires the accepted source. General player comparison, staged ranking edits and some illustrated metrics have no confirmed current contract. No matched 7A raw capture for four full franchises or live device acceptance. |
| NOT TESTED | 0/13 implemented previews. No production, iPhone Safari, embedded browser, screen reader, enlarged-text run, complete authorization matrix, live provider behavior, full release gates or owner approval. No writes tested against real accounts. No actual generated recommendation quality check. |

## Provenance and boundaries

The supplied file was 1-DTOS-8A-Mobile.zip, SHA-256 74d711b642908570341cba47550d8a2ef7ecfa9b8f3def8115e8170321a1370a. Its self-contained contents included both task files and all 13 drawings. The separate PDF and earlier board were unnecessary. The original manifest is retained as [input inventory](audit/INPUT-SHA256SUMS), relative to the original ZIP layout. Verify this handoff with its own SHA256SUMS.

Remote main at start and recheck was 1e1a1862e0d35551df16eccabd0028a27df8325f, tree 1c9016e13f802752065fc57b5eca32eb21276730, v1.22.145 build 2360, “Protecting the franchise” in app_metadata.py. Zero baseline differences. Independent clone /workspace/audit on local docs/phase-8a, staged only. Original /workspace/dtos remained clean on work. No active branch switched or updated. Read-only dependency inspection by object ID. [7B findings and mandatory recheck](DEPENDENCY.md).

The explicit assignment limits the normal autonomous release instructions. AGENTS.md, docs/CUSTOMER_PRESENTATION_STANDARD.md, docs/SLEEPER_HISTORY.md, docs/RELEASE_PROCESS.md, docs/VALIDATION_ARCHITECTURE.md and docs/DEPLOYMENT.md remain in force for their respective purposes. No version, tests, release artifacts, workflows, application files or active instructions changed. The owner’s written corrections take precedence over the artwork, with source evidence and permissions controlling availability.

## Dispatch reconciliation

[Registration](audit/routes.csv) has 289 distinct paths and 303 pairs, 265 GET, 32 POST and six HEAD. [Raw dispatch](audit/dispatch.csv) includes module, line, handler and parameters. [Seed crosswalk](audit/reconciliation.csv) has 45 matches, zero removals, three new leads. They are existing conditional registrations, not newly added product features. routes/front_offices.py mounts them when a store is supplied, as dtos_app.py does. A minimal test app without that store would miss all three.

| Pairs | Disposition |
|---:|---|
| 43 | Main page handlers including setup and public entry. Active membership can change the delivered handler. |
| 3 | Specialist HTML at /commissioner, /brain and /valuation/calibration. Preserve their existing audience. The Desk name alone does not prove an admin permission. |
| 2 | Embedded GETs for player projections and trade production. Keep linked to their parent, including retry and generation checks. |
| 3 | HEAD /welcome plus GET and HEAD /welcome/ canonicalization. |
| 15 | Non-API POSTs for identity, selection, goals, sync, planning, watches, shortlist and transaction refresh. Keep explicit and scoped. |
| 174 | API contracts outside the diagnostic grouping. Includes 17 POSTs. Retain existing data, CSV/JSON and operation boundaries. No automatic navigation. |
| 31 | Inspection namespace and separately guarded health surfaces. Exclude from customer navigation. Different credentials and guards apply. |
| 19 | Exact registered static CSS/JS paths. No general static mount in the production app. |
| 13 | Framework docs, OpenAPI, health, robots and sitemap. Keep outside the design navigation. |

**Additional screens** are /market/opportunities with watch scope, /front-offices/roster-space with ordered moves, and /front-offices/scenarios with private saved steps. [Branch map](audit/branches.csv) covers 46 interaction groups. [Redirect sites](audit/redirects.csv) indexes 32 constructors, including conditional paths. Framework trailing slash handling remains separate. There is no standalone Lineup or result route. The Trade result is a client state. /trades/create and /trades/calculator both render the workflow, with different entry intent. /teams is rewritten internally to the active roster under membership. The directory handler remains relevant where reachable. /front-offices/planning has season, coaching, window, plan, draft, value and dynasty views. No new draft board is called for.

**Access** depends on src/platform/account_context.py, league context and route checks. Anonymous root goes to Welcome. Required private HTML goes to sign-in or league selection, and private APIs use structured denials. Account endpoints have their own checks. Scope enforcement validates league and franchise before injecting the active context. Ordered move, give and get parameters survive for Roster Space. A peer roster is viewable without gaining the owner’s goal controls or playoff checklist. Decision History can select a validated seat in the same league. Protect no-store responses, session checks, CSRF, revisions and late-response rejection. Never expose inspection credentials or link private health endpoints. The operator-only health subset is platform, data and inspect health. Other diagnostic endpoints must retain their actual guards.

**Exports and secondary UI** include History downloads for /api/crawl/history and /api/history/coverage, season draft, transactions and playoffs evidence, Market movement at /api/market/trending and retained valuation JSON/CSV endpoints. Keep API-only contracts separate from existing customer links. The live templates are embedded in Python, with scripting in static/js, static/lineup-review.js and inline snippets. templates/README.md confirms the migration boundary. The 1,143 tracked static/inspection files are historical artifacts. Do not use them as current evidence. Four static files lack matching standalone GETs in this registration — theme.css, teams.css, main.js and local-kickoff.js. src/ui/matchup_season.py:203 references the last one conditionally. Verify delivery on the card-producing branch before relying on localization. Preserve readable server time. A broad test static mount can mask the discrepancy.

## What was visible

At 390×844 the bottom navigation begins at y=781 in the main fixture. Coordinates are CSS pixels. See [measurements](audit/measurements.csv), [visual ledger](audit/visual-review.csv) and [sampling limits](METHOD.md). Manually reviewed representative frames and contact sheets. The full gallery has not received individual visual acceptance.

| Current sample | Observed | Structural change and cost |
|---|---|---|
| 2-390-18 Home | Priority y=227, inventory limitation y=257, review y=348. At 320×432 the button bottom exceeds the navigation start by 21px. | Keep the warning, move illustrative pick examples into the one-tap inventory. Keep earliest deadline first. |
| 2-390-32 Team | Lineup y=156, full roster y=276, four complete player links. At 320 the section link is y=183 but zero complete player links fit. | Keep jumps within 600px. Spend the first row on real risk, then provide direct roster access. Measure the row trade-off again. |
| 2-390-49 Lineup | Deep link scrolls 144px. Five submitted player links fit. No supported projection. | Show the totals and change review before the long list when supported. Separate the average from the forecast. Preserve the missing state. |
| 2-390-42 and 45 | Player has a blue 500 Market value and QB1 among rostered priced peers. Market search y=318, assets y=529. | Do not substitute scoring rank. Bring filters and comparable prices earlier. Keep update exceptions local and expose full evidence in one tap. |
| S-390-94 and 2-390-27 | Prepared Neutral board has 42 assets and Create at y=213. Unprepared screen shows repeated recovery guidance. | One scoped status with all three recovery choices. Keep detail for incompatible assets. Resolve save semantics first. |
| 2-390-38 and R-390-101 | Generate y=530 and projection limitation y=625. At 320 the button needs about 222px of scroll. Controlled offer shows risk and Review in separate blocks. | Bind constraints to the search button. Give the verdict and principal cost priority over repeated setup text. Keep optional routes distinct. |
| 2-390-35 and T-390-81 | Empty calculator shows side controls at y=489. Shared create result auto-positions at scrollY 5,344 with a visible Difficult sell block at y=338. | Scroll offset is not manual effort. Consolidate the decision with prices and consequences. Remove one disclosure step for prices while retaining the full proof. |
| 2-390-19 and S-390-98 | Standings y=126, cutoff control y=378. On the long-name matchup the week section starts y=373 and a 10.25 tie is in progress. | Keep standings early. Put current score state before season browsing. Preserve long names and projected labels. |
| 2-390-08 and S-390-96 | Front Office identity heading y=602 beneath tools. GM profile explicitly lacks a grade. | Put franchise context before the directory. Keep separate access to each manager’s sample and history. |

Across 461/461 observations body scroll width did not exceed viewport width. This measurement cannot establish lack of clipping or overlap. The short Home frame demonstrates why. The [blue candidate list](audit/blue.csv) finds 41 literal sites using blue greater than green and at least 30 above red. Check the commissioner borders, transaction waiver text, chart series, status labels, legacy inline shell and nested history. Preserve link affordance and distinct graph series with text, patterns and markers. Reserve the neutral center intentionally. Computed colors, contrast, hover and focus remain open.

## Reuse and safeguards

| Existing source | Proposed shared behavior | Guard |
|---|---|---|
| dtos_app.py page, src/ui/design_system.py, static/js/contextual_navigation.js | Context, Back, local tools and five destinations with safe bottom inset | Recheck scope before restoration. Never recover a different account’s screen. |
| src/ui/badges.py, routes/teams.py, routes/transactions.py | Identity row with status, current owner and optional signed-in photo | Verified ID or fixed-size ghost. No portraits in Welcome. No helmet or third-party lookup. |
| routes/draft.py, routes/historical_assets.py, Trade workspace | Exact asset row shared by planning, holdings and offers | Visible origin, year, round and distinct holder. Keep converted picks and history. |
| src/core/intelligence/lineup_review.py, static/lineup-review.js, src/ui/matchup_season.py | Week, submitted, suggested, eligibility, clocks and independent coverage | No submission. Recheck stays explicit. Never sum mutually exclusive scenarios. |
| routes/market.py, src/ui/market_movement.py, components/franchise_value.py | Dated metric with unit, sample, start, end and source | Separate personal, neutral, realized, forecast, partial, unavailable and measured zero. |
| components/trade_workspace.py, static/js/trade_workspace.js and trade_comparison.js | Reuse valuation gauge, prepared evaluation and comparison tray | No new thresholds or engine. Keep original restrictions, strategy, repair and history. |
| Native details, rankings dialogs, inline planner controls and market_preparation.js | Named evidence, accessible status, cancel and focus return | Keep bounded status observation separate from initiating work. Retain existing lazy prepared reads. |

**Consolidation rule** — authorize no source deletion. For a repeated warning compare subject, scope, sample, date, mode, method, generation and meaning. Only identical records may share one labelled warning with local exceptions and links to every detailed row. Never consolidate a recorded and current verdict, zero and absent price, original and current owner, or current and playoff effects. The repeat counter is only a text heuristic.

## Decisions and next evidence

1. Keep the comparator in 06 deferred. Establish compatible player series, scoring rank and a shared period before proposing a pair picker. Preserve the existing bye and offer comparisons. Do not convert Market ranking into fantasy scoring ranking.
2. Decide whether 07 should change immediate revisioned writes into an explicitly saved draft with Undo. Until separately approved preserve the current commands. Define navigation loss, conflicts, tier editing, activation and cross-session behavior first.
3. Use team strength for 13 and leave FOIS attribution independent. Confirm the preferred entry from My Team versus Front Office. Require provable legal replacements and score samples before displaying specific names or grades.
4. Check the conditional kickoff asset, exact gauge color alignment, physical short-height behavior, large text and screen-reader order. Defer trophy, streak, matchup spotlight, peer plot, alert bell and any unsupported time switch. Confirm final 7B source before any UI implementation.

[Fixture plan](CHECKS.md) and [7B dependency](DEPENDENCY.md) define open tests. If separately authorized after 7B, preview a narrow 8B shared-shell journey from Home through Team, depth, player and Back, plus one equal-price Trade review. Review with Richard on his phone before scaling. Then 8C Home and team, 8D Player and Market, 8E Trade, 8F League and reports, 8G remaining and exceptional paths, 8H full acceptance. These are planning groups only. Keep opportunity discovery, separate Neutral pricing research, franchise planning, forecast accountability and independent reassessment in their existing sequence. No new simulator, prediction, AI, valuation or draft engine.

## Proposal files

[Changed files](CHANGES.txt) enumerates 20 staged additions under docs/design/phase-8a — seven Markdown files and 13 byte-identical original PNGs, approximately 19.24 MB of artwork. [Reference entry](docs/design/phase-8a/README.md) · [Binary-capable design patch](DESIGN.patch) · [Separate AGENTS patch](AGENTS.patch). The latter is review-only and is not staged. docs/DEPLOYMENT.md uses requirements installation and Uvicorn. No static route serves this directory. Validation container COPY directives inspected concern requirements. Git source checkouts and source archives can still include these bytes. No production packaging exclusion is assumed. Screenshots, audit ledgers, earlier art and PDFs are outside the diff. Existing DTOS.zip was not regenerated.

Before applying either proposal to a future branch, check its base and the new source contract. No push, PR, merge, dispatch, release, deployment or Phase 8B occurred.
