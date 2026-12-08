# Market quote timestamps and missing history

[PR #400](https://github.com/Richarddavis47/dtos/pull/400) prepared DTOS v1.22.96 / build 2311. Candidate `f9871d9b24ceab9e76f68a080c7ed28f9680ced9`, validated tree `c5e0d29a6b7c5a7f189eccb1fe9c334126dd6134`. [Before-and-after images, exact-asset replay and source receipts](https://github.com/Richarddavis47/dtos/tree/056174136401284908842f0a12e610fbd0cc39f5/.task-evidence/market-timestamp-2311/checkpoint).

## Scout acceptance

1. Open the Day Traders replay for Markgus13–Connecticut Clams. In Why this edge and Source & pricing, the current FantasyCalc price was retrieved by DTOS at 21:34 UTC on December 3, 2026. FantasyCalc supplied no verified update time. The snapshot has its own label. Missing current pick evidence withholds the Current Market edge.
2. Follow Original trade and open Prices, dates and limitations. Five of five exact assets have eligible pre-trade prices. Four are one hour old and one is 54 days old. The total stays withheld because the quotes are dated estimates. The synthetic quote captured after the trade is excluded. Back returns to Home.
3. Open Josh Allen’s Market price details. The 865-point control remains visible with no numerical change. The incompatible-history control likewise preserves the current price and explains why it cannot be paired. In the 1-QB control, Bijan’s comparable FantasyCalc observations move from 800 to 820 between August 24 and 31, 2026. A verified zero needs two distinct observation times.
4. Check at 320px and 390px. The screenshots use Chromium and controlled records. Physical iPhone Safari remains open.

## Allen history evidence

Sleeper identifies Allen by `4984` and Bijan by `9509`. The public FantasyCalc response in the configured 12-team 2-QB PPR dynasty format returned raw values of 10,122 and 9,501 on December 8. Those values and the provider’s 30-day field cannot establish DTOS’s historical 0–1000 values. The available read-only production credential returned HTTP 401 and the owner browser was disconnected. The account-scoped Market screen and stored observation rows for both exact players could not be inspected. The owner history question remains open.

## Validation

The candidate passed 121 focused checks and 4,761 tests in both canonical suites, including all ten local and hosted canonical gates. All 13 required hosted jobs passed. [Immutable release archives and checksums](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.96).

- [Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/runs/48150421710)
- [Product browser journeys](https://github.com/Richarddavis47/dtos/actions/runs/48150421735)
- [Validation tooling](https://github.com/Richarddavis47/dtos/actions/runs/48150421659)
- [Linux Asset Market lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/48150421741)

The superseded hosted wording assertion and interrupted local attempt remain separate. There were no pricing, history-admission, compact-response-field or quote-expiration changes.
