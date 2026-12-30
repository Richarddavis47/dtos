# DTOS Phase 8B • Owner visual review

30 December 2026 · Isolated design implementation · Owner approval pending

[Open the interactive owner site](https://dtos-8b-owner-a91cf3.ricdav398.chatgpt.site) · [Phone review](Owner-review.pdf) · [Offline HTML](DTOS.html) · [Scout instructions](SCOUT.md) · [Source](https://github.com/Richarddavis47/dtos/tree/32deaef1e1f80371f0b5681e5f6b248ee6e90642/phase-8b)

## 1. Executive verdict

**Ready for the owner to try.** The clearest test is Trade → Saved → Burrow. Both sides total 1,166. The white marker is centered on blue Even. You can also see that the other lineup gives up 20.05 projected points and why the offer warrants a hold. At 390 × 844 the five prices, both effects, warning and Compare alternatives action fit together above navigation.

The other strong change is Home. The earlier lock appears before the stadium. A pair of faces shows the conditional receiver decision and a single button opens the three connected changes. The most consequential compromise is My Team. It gives up immediate full-roster visibility to surface a missing successor before a manager trades one away. Owner review should settle whether that tradeoff works.

There was no application release, production deployment, tag, pull request, production routing change, customer write or Phase 8C implementation. The new code is isolated in phase-8b. Production was ready on v1.22.152 / 2367 at both checks.

## 2. Sources and boundaries

| Record | Verified identity or scope |
|---|---|
| GitHub main, PR #457 baseline | [1e35cd76176bbe3781e00a741c2252ea4b6e4af5](https://github.com/Richarddavis47/dtos/commit/1e35cd76176bbe3781e00a741c2252ea4b6e4af5) · tree a91cf36266543069389f23be3986546bc1bef4e6 |
| Live application | [Readiness](https://dtos.onrender.com/health/ready) returned that commit. [Existing immutable release](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.152) ID 503797188. See main-start/end, ready-start/end and live-release JSON. |
| 8A and 8A.1 | [aab061906cc2c05b064e667fc9eebacd63674eee](https://github.com/Richarddavis47/dtos/tree/aab061906cc2c05b064e667fc9eebacd63674eee) · docs/phase-8a-preservation. All 561 root records, 516 nested design records and 27 original-package records passed checksum verification. Nested lists overlap. |
| 7G | [5100159fe4273b8195bf0a9b822679c1eac243bc](https://github.com/Richarddavis47/dtos/tree/5100159fe4273b8195bf0a9b822679c1eac243bc/.task-evidence/phase-7g-2367/production/final) · 63 checked records. [Preservation supplement](2367-preservation.md) retained separately. |
| Isolated implementation | preview/phase-8b · 32deaef1e1f80371f0b5681e5f6b248ee6e90642. All implementation files are under phase-8b. Evidence is a follow-up on this branch. |
| Separate private static host | Site source f12673490215b7cae43d3ca364ae3043461e871e. Saved successfully with owner-only access. A fresh fetch produced the same HTML hash as the tested artifact. Independent unsigned request returned 401. [Receipt](preview-receipt.json). |

The original archive remains intact. The design review used its blueprint, screen specifications, page plans, acceptance rules, later corrections, 8A.1 decisions, integration and evidence studies, 461-frame archive and the two original ledgers. The 461 screenshots are preserved reference material. No claim is made that every previous screenshot was manually re-reviewed. All 13 full-resolution mockups were individually opened and inspected.

## 3. What to try

Use your existing owner session. Tap the league name to switch, the profile icon for account examples, or Week 17 on Home for edge states. Trade → Examples also opens them. The site uses disposable samples. It cannot submit a lineup or send a trade. Opening a sample does not trigger live analysis. Reload resets temporary choices. The self-contained offline file needs a browser with JavaScript enabled and deliberately uses silhouettes. A file previewer may only display a document.

| Journey | Where to go | Decision or return check |
|---|---|---|
| 1 | My Team → Bo Nix → Back | Same team and alert context. Nix has different sample Neutral and Custom values. |
| 2 | Home → Review lineup → Why these moves? | Follow one late WR condition, two linked flex changes and the earlier lock. Compare both full lineups in My Team. |
| 3 | My Team → Picks → 2029 third | Falcons originated it, Tankers hold it. Reveal the ID. A round price does not establish a slot. |
| 4 | Trade → Add asset → Jus | Herbert and Fields are on this side. Add Herbert, add the 2028 third, remove Herbert. The original 211 gap closes. Review the comparison. |
| 5 | Trade → Saved → Burrow → Burrow → Back | The five recorded prices and seller impact stay attached. |
| 6 | Saved trade → Partner consequences → alternative | The extra 211 restores price parity without replacing production. Compare the expensive illustration. |
| 7 | Header → league → My Team | Inspect all four formats, then come back to the original draft. |
| 8 | St. Brown → Game log → Value → Price history | Separate dated scoring and Market observations. |
| 9 | League → season report → Protect your QB depth | Check the 18.0 to 10.9 replacement and excluded options. |
| 10 | Trade → Find trades → empty search → rejected example | Read the seller cost and try another draft. The deadline still blocks live action. |

All ten paths passed in responsive Chromium at the five requested sizes. [Journeys](journeys.csv) contains 50 journey rows, five keyboard paths and one extended state sequence. [Focused result check](result-journeys.csv) adds the five final seller-impact checks.

## 4. Reference translation

The compact series uses the slanted DTOS mark, tight player identities, high-contrast figures, a green active destination and the five-part dock. The new wordmark, team shields, field lights and playbook graphic are original SVG and CSS. They express the reference language without importing another app’s branding or drawing a new player likeness. [Frame notes](reference-notes.csv) describe all 13.

- 01–03 informed the matchup strip, compact franchise overview, segmented lineup totals and row structure. The earlier lock takes precedence over the matchup. The PPG correction takes precedence over ambiguous generated headings.
- 04–07 informed the large profile, score bars, narrow value history, paired facts and personal-price list. A headshot replaces the concept helmet. Unknown images keep a neutral head-and-shoulders shape. The general comparison and a revision-safe ranking inverse still need separate product decisions.
- 08–10 informed negotiation, two-sided editing, exchange divider and Market result. The rejected example has no send action. Both packages can be inspected without changing prices. The small-screen picker is a native modal sheet.
- 11–13 informed field, standings, replacement logic and comparative meters. The sample withholds unsupported championship claims, positional deltas and manager grades.

## 5. Architecture and integration

[Integration audit](INTEGRATION.md) · [Component catalog](COMPONENTS.md) · [Token source](tokens.css)

Production composes FastAPI HTML, Python presentation helpers and route-specific browser modules. dtos_app.page checks scope and active data before building the shared shell. The static theme file is a placeholder. src/ui/theme.py and the specialist stylesheets carry the actual cascade. Legacy informational blue also marks scores and ranks. The new interface reserves the central blue zone for the Market meaning and keeps primary navigation green.

The preview bundles six plain browser modules, two stylesheets, an OFL font, the original browser Eastern formatter and the original exact-integer gauge function. No new framework, backend logic, app mounting or dependency was added. Separating fixture adapters from structural rendering lets future work adopt the icons, player rows, notices, option sheets, price and decision components. Whole-document CSS and the simulation router must stay isolated from the legacy page. Real adapters will need validated records, output escaping, ownership, authority and existing editor controllers. The route boundary, history and save behavior remain production responsibilities. The foundation is limited to the view layer. Those controls remain authoritative.

## 6. Component behavior and evidence

The palette begins with #030304 behind #101114 panels, #50f881 actions, #ffd04a caution and #1598fa parity. Dense rows use 13px metadata and 16px base text. The 44px control rhythm and shared dividers replace repeated cards. Large screens use two columns and a top navigation row. Compact mobile controls sit above the safe-area inset. A native dialog, keyboard-operable summaries, persistent labels, readable signed effects and a live status region carry interaction state.

Images use the existing numeric Sleeper player path, fixed image boxes, lazy decoding, no referring URL and a neutral fallback. No image binary is served as a new player dataset. The public offline document makes no portrait requests. Authenticated disposable captures include the existing player imagery. Unsupported, missing and broken images retain a stable box. The private site requires the portrait CDN to be reachable to display faces.

The practice leagues borrow supported team counts, lineup shapes, automatic format and deadline settings from 7G capture-coverage.csv. Club names, memberships, player pools, status, scores, prices outside retained examples, clocks and standings are practice scenarios. These do not describe an owner’s account. Day Traders is ten-team Superflex. Granite is twelve-team one-QB with kicker and defense. Arkham includes receiving and WR/RB flex. Best Ball is ten-team automatic Superflex. Arkham’s WR scoring adjustment and 26-player capacity are illustrative. They do not define league rules. The sample depth calculation holds all other slots fixed. It excludes a player already in Superflex, a bye, an out player and a zero projection. There is no new production protection threshold.

Clicking Back retains the tab’s scope, scroll, disclosures, search term and focus where the original control remains. Drafts use separate league stores. Saved Burrow review is a separate fixed replay. No account data, review marker, player search or draft is persisted to a backend. Loading, retry, stale review, tracking off, quiet Home and a badge glossary demonstrate states under the preview controls. Some statuses, including Suspended and Doubtful, are glossary-only. A true concurrency race is outside this isolated simulation.

## 7. Statistics, time and football integrity

- **PPG** uses the arithmetic mean of observed league-scored fixture games in Weeks 13–16. St. Brown’s 6, 19, 18 and 15 give 14.5. Breece’s 18, 16, 0 and 12 give 11.5. Fields has an observed negative and a separate zero projection. Unsupported games and byes are excluded. The profile gives the sample count. Production still needs a validated participation denominator, applicable period and scoring cohort. No scoring rank is fabricated.
- **PROJ** is a separate Week 17 estimate. The example changes 161.80 to 165.60. Olave 11.0 to St. Brown 12.6, Dowdle 10.2 to Allgeier 11.1 and Addison 10.5 to the depth receiver 11.8 illustrate the combined 3.80. The historical record supports the aggregate and condition, not these exact names, inputs or kickoff times. No partial plan is offered as independent optimizer advice.
- **Time** uses America/New_York for attributed instants and retains the machine datetime. In a Tokyo browser the December case shows EST and a summer probe returns EDT. The earlier example lock is 1 PM EST, ahead of the 4:25 PM EST game. Display changes do not alter eligibility. No calendar dates are converted as instants.
- **Valuation** uses independent Market and personal columns. Day’s illustrative Nix quote is 480 versus 584. A missing Skattebo Custom price prevents a personal total. Neutral remains explicitly available. No assumed counterparty preference. The 7C.1 production ranking history and settings were never accessed for this preview.
- **Historical trade** retains 480 + 475 + 211 and 776 + 390. Both are 1,166. Raw Market parity means an inclusive five percent of the larger total. It is separate from a strategic verdict. The recorded Week 12 lineups move 43.00 to 58.10 and 64.10 to 44.05. Their average weekly effects across Weeks 12–15 are +9.31 and −14.26. The package test and historic record support counterparty limitation. Hold is the concise management interpretation. The effects are projections requiring confirmation. A first in the expensive extension is only a hypothetical price test. The sample does not verify ownership or acceptance of that extension.
- **Rejection** illustrates the 7G Win Now record 0-main-0 / 6470a595e026. C.J. Stroud and original club 2’s two fourths total 931 against 919. The buyer’s weekly gain is +13.07 and the seller’s change is −11.37. This specific rejected example cannot establish that a bounded search exhausts every opportunity. No historical or prospective customer success rate is implied.

[Phase 7 trace](phase7-trace.csv) records what is visible, what the existing regression tests protect and what remains for integration.
## 8. Visual and structural acceptance

[Visual review matrix](visual-acceptance.csv) · [Comparisons](comparisons) · [Individual PNGs](shots) · [Screenshot index](screenshots.csv) · [Before and after](before-after.csv) · [Control measurements](action-measurements.csv)

The 28 related comparisons pair the build 2367 authenticated disposable browser records with the archived frame and current browser render. The baseline is the existing production **source** running against controlled data. No owner account screenshot is used. Baseline full-page images are cropped to the top 844 CSS pixels or their saved scrolled position. The old lineup detail is a 336 × 765 crop. Differences in fixtures, selected weeks, zoom, roles and disclosure state preclude a matched usability experiment. The separately retained Burrow facts allow exact value checks. Reference frames illustrate proportions and may contain generated data inconsistencies.

Manual assessment yielded **7 passes, 6 partials and 15 intentional deviations**. Partial areas are roster ordering, report depth, error recovery, Market breadth, personal editing and matchup detail. The presence of a frame does not establish working parity. The hero and field, slanted wordmark, dark panels, sports crests, compact headshots, tab weights, aligned prices, statuses, disclosure hierarchy and five destinations make the visual relationship apparent. The actual information sequence, side-by-side price editor, paired positional consequences, separate charts, table density and return behavior establish the structural change. Small displays exchange some density for larger controls. Several components still require device and real-record testing.

### Observed at 390 × 844

| Question | Before, related 2367 state | Working screen |
|---|---|---|
| When do I see the first Home decision? | Draft-priority title near y229 | Receiver decision y174, action y369. Risk visible. No scroll. |
| What does the roster emphasize? | First roster name near y389. Four visible roster entries. | Team constraint y202, depth link y424. Two compared players and three alerts. The full list takes more scrolling. |
| How much lineup can I see? | Different cropped advice region | Five complete rows, two totals, no scroll to review y325. Two taps to supporting reason. |
| How soon can I search? | Market input text near y334 and first result near y617 | Search y133 and first row y287. Nine full sample results. Before had only one match. |
| Can I inspect both sides? | Scrolled saved fragment presents both effects in sentences without the five-row package | Hold badge y111, gauge y531, seller warning y662, comparison action y729. Five rows. One tap to partner evidence. |
| How quickly can I switch leagues? | Old account entry captured, equivalent motion unmeasured | Two taps to change, two to return. |
| What does editing involve? | Different drafted package, prior evaluation workflow | Add, Picks, exact third, Review comparison. Four taps on the preloaded example. This measures local price review only. |
| What gets harder? | Three-team standings led the older League view | First field y124, five selected standings rows. Detailed QB depth link y919 requires scrolling. |

Old y values are approximate readings from captured pixels. Current y positions are CSS coordinates from Chromium. The bottom dock starts at y780. The action measurement file identifies the exact selectors. Repeated seller-risk explanations in the older fragment become one amber warning on the primary 390px result. Short displays intentionally add an early warning so loss is apparent before scrolling. No time-to-understanding or customer preference is inferred.

## 9. Accessibility and responsive behavior

- 320×432, 375×667, 390×844, 430×932 and 1280×900 covered the same journeys. The short phone shows the urgent decision and a complete Lineup review control ending near y362 above the dock. No full lineup row fits there before scrolling. Editable packages stack at 320. Landscape 844×390, short search viewport 390×400 and 125% type checks are separate observations. At larger type the visible lineup drops from five full rows to four.
- No document width overflow was measured in the 76 captured states. This does not prove zero internal clipping at every font or browser size. The evidence uses screenshot and manual inspection in addition to geometry. Use screenshots.csv for the temporary viewport sizes. Width in the raw logs denotes the test group.
- Keyboard launch and Escape restoration passed across all five widths. Native summaries expose expanded state. Control names in the Chromium accessibility tree and minimum 44px control boxes were checked on nine 390px offline views. The selected ten foreground/background combinations passed 4.5:1. See contrast.csv. This is not an exhaustive accessibility conformance assessment. No real screen-reader speech, iOS safe-area, physical Safari, embedded browser or software-keyboard acceptance is claimed.
- The private Site was checked through deployment status, audience, source and unsigned access. Authenticated disposable HTTP testing used the same generated HTML. Actual signed-in owner interaction on the hosted site remains for the owner. Some embedded viewers may suppress JavaScript or third-party images.

## 10. Preservation and gaps

[936-field mapping](preservation.csv) · [1,052 prior state records](interaction-coverage.csv) · [Phase 7 obligations](phase7-trace.csv)

The mapping retains original producer, calculation/source reference, route, units, interaction, role, evidence identifiers and open gap. It adds example location, action, visibility, accessibility, scope and related capture. Of 936 rows, 45 have first-view examples, 17 lead to a first expansion, 72 lead to detail, 22 are contextual and four explicitly identify unsupported data. The other 776 retain proposed destinations and original proof obligations. Those 160 cross-references do not equal 160 verified production fields. Screenshots are related context and may require the documented tap or fixture. The 1,052 historical observations remain a separate checklist. Actual new assertions reside in journeys.csv, result-journeys.csv and the QA script.

Deferred items include real editor mutation and conflict resolution in this design, route-specific live history, account and commissioner journeys, the comprehensive roster/pick ledger, official standings and playoff paths, real offer import, Balance, market preparation, prospective outcome reporting and manager cohorts. The application retains all existing controllers. The sample does not replace them or prove their future integration. No general player-comparison product, automatic trade search or attempt to solve remaining football uncertainties was introduced.

## 11. Performance and proportional validation

[Assets](assets.csv) · [Interaction samples](performance.csv) · [Final composite observations](observations.csv) · [Scoped controls](scoped.txt) · [Preserved attempts](attempts)

- The private document is 121,425 bytes, approximately 61,756 bytes with local gzip. The self-contained edition is 121,426 bytes. The module sources comprise 53,828 bytes of preview JS, 18,684 bytes of CSS before the embedded font and 31,492 bytes of WOFF2. Additional application code is the shared clock formatter and gauge function. These are file sizes. Actual phone transfer depends on host compression, portrait cache and connection.
- One document plus portrait requests was sufficient for the private sample. Across the five main journeys, the browser recorded 43–54 portrait request events per complete width run. These include repeated image elements and browser cache behavior. They do not imply that many fresh transfers. No application API, valuation, discovery or data-provider request was allowed. Initial Home displayed three loaded portraits at 390. The offline file loaded without portrait requests. The old sparse 2367 Home capture lists nine auxiliary resources, Team sixteen, Player seven, Market four and League four. Those pages have live responsibilities absent from the sample. Bandwidth and latency savings in production are unestablished.
- First contentful paint in local HTTP contexts ranged 424–852 ms, one initial load per size. Median click to second animation frame was 29–31 ms by width. It measures routine taps. Backend completion time was outside this test. The largest observed JS heap sample was 5,941,392 bytes. The largest recorded cumulative layout shift was below 0.001. These are sampled Chromium observations excluding new-input shifts and full process overhead. A single small fixture cannot establish production capacity.
- Six existing application controls passed in 51.288 seconds inside the existing validation image. The actual cgroup limit was 2,147,483,648 bytes, swap 0, CPU quota 200000 per 100000 and measured peak 1,009,532,928 bytes with zero OOM or OOM-kill events. The separate responsive harness ran outside that container. No production capacity certification follows. Controls included actual script and stylesheet delivery, evaluator rejection of the equal-price Burrow package, partial Custom editing, comparison costs, league switch isolation and cross-session saved review.
- The owner requested preview-only work. The full release process was excluded. The historical 7E contention, 7F scheduling and 7G mounting and retry findings favored testing actual assets early, using the existing image, reusing archived evidence, then checking the last isolated rendering change only. No local or hosted release gate is being counted as complete. No new release policy or runtime exception applies.

### Failed attempts and recovery

A managed browser blocked file navigation. The preview was exercised through HTTP instead. The initial chart scaled point changes without dividing by the observed range. Visual review caught clipped peaks. The fix preserves endpoint values and scales the sparkline. The initial compact result also placed the stop decision late. A later flex rule brought the two signed figures too close together. The final full-width grid and specific geometry assertions restore separation. The 320px version surfaces the seller risk early.

The first host regression run encountered HTTP 503 during disposable trade evaluation under high shared cgroup pressure. It was stopped after two affected widths. The complete selected group passed in the isolated image without changing admission. The initial QA script failed at the final offline tap because that context lacked touch capability. After correcting the harness the five-width pass finished. A DOM-only label probe then incorrectly included three controls hidden inside closed disclosures. The final check used rendered visibility and the browser accessibility tree. The last result-only change adjusted spacing and exposed the closed window. Its signed values, column geometry, warning, sheet and offline checks were repeated across the targeted views. The primary performance series precedes that small change. observations.csv replaces affected geometry with result-geometry.csv. Negative coordinates reflect scroll, while −1 is the sentinel for no matching selector. The site was updated with the corrected private document. No application service was deployed.

## 12. Requirement decisions

| § | Assessment | Basis or outstanding boundary |
|---|---|---|
| 1 | PASS | Approved main and live build verified. Isolated source branch. |
| 2 | PASS | Full archive, checksums, design records and all 13 originals inspected. |
| 3 | PASS | Compact direction, faces, ghost, blue center, PPG and PROJ. |
| 4 | PARTIAL | Connected interaction exists. Actual customer comprehension awaits testing. |
| 5 | PASS | Shared foundation and representative examples only. |
| 6 | PASS | Architecture and staged integration audit in INTEGRATION.md. |
| 7 | PASS | Tokens, states, motion, focus and responsive rules documented. |
| 8 | PASS | Measured first views and costs with unmatched states identified. |
| 9 | PARTIAL | Five destinations and local history work. Production-only specialist routes stay outside the sample. |
| 10 | PASS | Four independent fixture scopes with correct distinguishing formats. |
| 11 | PASS | Player states, profiles, prices, exact picks, fallbacks and separate roles. |
| 12 | PARTIAL | Status catalog and key rendered examples. Some conditions are glossary-only. |
| 13 | PASS | Visible decision and risk, one-tap reasons and deeper proof. |
| 14 | PASS | Labeled bars, meters, tracks and bounded trends. Optional scatter plot deferred. |
| 15 | PARTIAL | Honest fixture PPG. Shared live participation and scoring rank remain open. |
| 16 | PASS | All six connected families and related states. |
| 17 | PASS | All ten journeys in five viewport groups. |
| 18 | PASS | Ownership, partial search, distinct picks, sorted pool, add/remove and deduplication. |
| 19 | PARTIAL | All prior records retained. Full field parity remains unverified. |
| 20 | PARTIAL | 7B–7G trace and selected controls. No full live migration. |
| 21 | PARTIAL | Sample state variants cover the important distinctions. No real concurrent writes. |
| 22 | PARTIAL | Responsive Chromium complete. Physical Safari and native keyboard pending. |
| 23 | PARTIAL | Keyboard, touch, focus, contrast, labels, scale and disclosure checks. Device assistive technology pending. |
| 24 | PARTIAL | 28 annotated comparisons with unmatched captures and reference substitutions documented. |
| 25 | PARTIAL | Geometry, visible rows, action distances and taps measured. No human comprehension times. |
| 26 | PASS | Private owner URL, offline HTML, PDF and screenshots. Owner session untested. |
| 27 | PARTIAL | Browser and limited-container measurements. No live load claim. |
| 28 | PASS | Scoped tests and recovery retained. No production gates claimed. |
| 29 | PASS | Isolated docs and proposed guidance. Original governance intact. |
| 30 | PENDING OWNER | Review prepared. No assumed approval. |
| 31 | PASS | Isolated source, evidence, downloads and integrity manifest. |
| 32 | READY FOR SCOUT | Independent review requested through a separate handoff. No Scout approval claimed. |
| 33 | PENDING OWNER | Working direction ready for review. No rollout authority. |

## 13. Owner decisions and next boundary

1. Keep the earlier availability decision above the matchup, or give the field more prominence on quiet weeks.
2. Decide whether the My Team replacement comparison earns its space ahead of the roster.
3. Check whether the compact side picker and seller warning are immediately understandable at phone size. Verify the third’s original team and the meaning of Even.
4. Confirm the preferred balance between player history, current price and the main action. Resolve production PPG period, participation evidence and scoring rank before a live adapter.
5. Review physical iPhone safe areas, keyboard search, enlarged text, VoiceOver and Back. Preserve the approved original mockups and separately record corrections.

The foundation is ready for owner and independent Scout review. A subsequent migration needs explicit approval and new exact-source verification. No Phase 8C work has started.

## Files

The [evidence ZIP](DTOS-8B-evidence.zip) includes the text report, self-contained HTML, tables, technical documentation and sanitized attempts. [Screenshots](DTOS-8B-shots.zip), [annotated comparisons](DTOS-8B-comparisons.zip) and [phone PDF](Owner-review.pdf) are separate downloads. All are under 20 MB each. [SHA-256 manifest](SHA256SUMS) covers the separate artifacts. Each ZIP also contains its own checksums. Download HTML before opening. An HTML source viewer will not run the controls.
