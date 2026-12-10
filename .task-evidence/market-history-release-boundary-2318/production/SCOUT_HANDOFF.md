# Check compatible Market history across DTOS releases

DTOS v1.22.103 / build 2318 from [PR #407](https://github.com/Richarddavis47/dtos/pull/407). Candidate 8175dbef421a7eebbed7d55b5189953e49a72fbb. Validated tree c55dea4f432d5810220ab504be8d1bee0ee89dbb.

1. In the Day Traders Superflex fixture, open **Market → View my roster price history → Josh Allen**. Confirm 865 Market points and the dated +85.00 change from Aug 24 to Aug 31. Expand the evidence and check FantasyCalc and two retained observations. The original checkpoint stamps identify different builds with the same methodology digest.
2. Open **Player Details → Market and player sources → Observed Market history**. Confirm the same prices, dates, direction and provider. FantasyCalc’s own 30-day change stays separately labeled in raw provider units. Repeat at 320px and 390px in the Granite 1-QB fixture.
3. Compare the no-history and incompatible-format controls. The 865-point current price remains visible without a numeric change. Same-time observations do not establish a flat price. Equal eligible prices at distinct dates display **Price unchanged**. The existing trade-time control excludes prices seen only after the trade.
4. The live Allen case remains open. The scoped read returned 401, so the retained observations and signed-in customer journey could not be checked. If authorized access becomes available, verify both dated records and their price identities before assigning this cause to live Day Traders. Keep the inspection read-only.

[Matched images, trace and focused original logs](https://github.com/Richarddavis47/dtos/tree/9dbf7d7e19fdb28e52c8d708c06d270f1c8b1967/.task-evidence/market-history-release-boundary-2318/checkpoint-final-correction)

90 focused tests, 4,790 test executions in each canonical environment, all ten canonical gates under 2 GiB and all 13 required hosted checks apply to this exact candidate. Signed-in production and physical iPhone Safari were not exercised. [Immutable release evidence](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.103).

- [Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/runs/48424632065)
- [Product browser journeys](https://github.com/Richarddavis47/dtos/actions/runs/48424632240)
- [Validation tooling](https://github.com/Richarddavis47/dtos/actions/runs/48424632110)
- [Linux Asset Market lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/48424632046)
