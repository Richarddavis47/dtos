# DTOS compact system • v0.1

The selected compact 01–05 and 08–13 frames define the shell, emphasis and page proportions. 06 is a visual reference for paired values only. 07 informs the read-only personal list. Owner amendments govern helmets, missing photos, PPG, the central blue Even band, urgency, historical context and preservation. This is one responsive family.

## Token catalog

The executable catalog lives in [tokens.css](ui/tokens.css). The near-black field, lightly separated charcoal cards, white heading hierarchy, mint controls, warning yellow and short electric blue band follow the compact images. Their raster gradients, small label sizes and inconsistent controls were regularized. Colors are design selections, not exact colorimetric matches.

| Purpose | Values and application |
|---|---|
| Background / sub-surface / card | #030304 / #090a0c / #101114. Keep a black gutter between short panels. |
| Elevated / interactive | #17191d / #212326. Limit shading to small separation, the matchup lights and selected playbook. |
| Boundary / internal rule | #494c51 / #383a3f. Related rows share a panel. |
| Heading / text / meta | #f9f9fa / #d1d2d6 / #b5b7bf. Use signs and words with color. |
| Brand / gain / loss | #50f881 / #62ff91 / #ff7b7e. Dark type on filled controls. |
| Caution / Even / focus | #ffd04a / #1598fa / #ffdf74. Blue identifies raw parity. The printed label sits on charcoal. |
| Selected / disabled / pending / error | #072816 / #92959a / #d9e6e0 / #ff8787. Always label the condition and announce changes. Some tokens are reserved for future adapters. |
| Type | Outfit variable 100–900, system fallback, 16px body at standard settings, 13px meta, 14.4px labels, 19.84px sections, 27.52px titles. Weight 500 for body, 670–820 for decisions. Body line height 1.3, prose 1.38, numbers 1.13. Tabular numerals and explicit signed deltas. |
| Rhythm | 4/8/12/16px scale, 10px gutters and panel gaps, 12px card inset, 11px corners. Small-width insets 9px, desktop 16px. 44px minimum action height. Native details and 44px or larger buttons. Compact badges 12px, never tiny independent actions. |
| Imagery and icons | Nominal 42px heads, 38px lineup height, 86px profile and larger paired heads. SVG controls 16–24px, ticket 32px. Use silhouette and visible identity. No helmet art. |
| Motion / elevation | 115ms control feedback. Reduced motion removes transitions. Opaque cards, dark native scrim and contrast outline. Shadow only helps the Market marker stand out. |
| Breakpoints | Below 366px stack editable packages and reflow filters. Short phones use a shortened Home comparison. At 760px center dialogs. At 960px use a top dock, two content columns and a capped reading width. Account for safe insets and viewport changes. |

## Shared components and states

| Component and owner | First view | Interaction and guard |
|---|---|---|
| shell.js / redraw, push, snapshot | DTOS mark, named league, sample franchise, title and five destinations | Change league via sheet. Return by identity, scroll, filters, disclosures and focus. Preserve submitted data and drafts separately. Native dialog, Escape, explicit close, focus return. |
| primitives.js / btn, tabs, fold, note, badge | Decision, risk and next action | Native button states, summary, current navigation, live status and next-level detail. Keep decision-critical conditions outside disclosures. |
| avatar, line, member, duo | Photo and ghost, opposing choices, slot, separate PPG and PROJ | Profile or exact pick detail by stable ID. Images are decorative next to text. Reserve dimensions before decode, remove failed image, no substitute player. |
| matchup, crest, trendPanel, meter | Signed projected edge, named teams, record and strategic constraint | Matchup and league report show starters, average and reserve. Initials represent simulated clubs. The field and play diagram are decoration. |
| team.js / home, roster, lineup, changes, depth | Urgent lock, next review or Best Ball context | Keep the earlier deadline beside the condition. Affected WR pair is conditional. Two flex changes are linked. No independent adoption or automatic grading. The footer opens fixture states. |
| picks, pick | Ticket, year, round, originating team and Market | Current holder, exact league and ID, estimate and unknown slot on expansion. No production assigned. |
| market.js / details, market, search | Four facts, distinct scoring and Market series, name / position filters | Open game log or dated prices. Use signed tiles when negative values make an upward bar misleading. Keep missing, zero and inactive distinct. Asset IDs scope navigation. |
| trade.js / picker, calc, packages | Two named sides, individual prices, raw totals, remove and add | Search only the side’s eligible sample pool. No duplicate. Position order QB, RB, WR, TE, remaining positions then picks. Neutral descending with stable ties, missing last. Queries prioritize prefix matches. Preserve selection order. |
| gauge, assessment, impact | Centered marker when equal, raw comparison and separate strategic decision | Use exact unrounded larger-side 5% window, blue 38–62%, red left and green right. Only labeled arithmetic for edited fixtures. Missing Custom remains missing. Neutral expansion is explicit. |
| archiveLeague, archiveAsset, tradeCase | Closed historical record, both impacts, risk, alternatives | No new evaluation on entry. Compare price of retaining the third, an expensive illustration and the original after-trade lineup. Distinguish a price test from a legal, endorsed offer. |

## State catalog and statistical meaning

- Home week control exposes quiet snapshot, disabled tracking, stale review, account example, loading, failure and retry. Changes to this sample are ephemeral. No consent or settings are written. The availability key explains Out, IR, Doubtful, Suspended, Questionable, Bye, Taxi, Locked, Active, no projection, limited evidence, conditional, submitted, suggested, open spot, pending and historical. Some are vocabulary examples only.
- Roster shows the zero in Fields, missing active rookie, bye for Herbert, unavailable Hurts and locked Robinson. Arkham includes IR. Granite’s defense has a negative projection. Best Ball displays automatic scoring and reserves. These are independent practice rosters.
- PPG is the arithmetic mean of observed fixture game scores in Weeks 13–16, 2026 for that format. Count genuine zero and negative games. Skip missing games and byes. Leave unknown if no scored games. Show sample size in Player → How is PPG calculated? PROJ is Week 17 only. Never infer a participation denominator from a weekly slot. Scoring rank is withheld.
- Scoring chart labels each week and value. Market history uses four points over 30 days, an accessible SVG description and dated expansion. Direction comes from endpoints. Do not join missing observations or infer an injury caused a price move. Market is shared, Custom is personal to the comparison, partner preferences are unknown.
- Trade → Find trades shows a closed window. Rejected and empty examples provide a reason and route forward. Saved review is distinct from a newly constructed draft. No Balance run, lineup submission, account change, ranking mutation or implicit discovery. A projected edge is neither a guaranteed outcome nor proof of delivered accuracy.
