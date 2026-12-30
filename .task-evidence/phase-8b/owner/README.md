# DTOS • Compact preview foundation

[Open the full report](final-report.md) · [Phone review](Owner-review.pdf) · [Scout prompt](SCOUT.md) · [Downloadable HTML](DTOS.html) · [Implementation and QA](https://github.com/Richarddavis47/dtos/tree/32deaef1e1f80371f0b5681e5f6b248ee6e90642/phase-8b)

The build commands below apply to the source checkout.

This isolated document targets the application at 1e35cd76176bbe3781e00a741c2252ea4b6e4af5 (2367). The web app does not mount it. There is no new server dependency, migration, release path or feature flag. It is a candidate for owner review. Keep approval and implementation separate.

- [Owner preview](https://dtos-8b-owner-a91cf3.ricdav398.chatgpt.site) requires the owner’s ChatGPT session. The offline build uses silhouettes throughout.
- [Original direction and full-size references](https://github.com/Richarddavis47/dtos/blob/aab061906cc2c05b064e667fc9eebacd63674eee/phase-8a/docs/design/phase-8a/README.md) · [preservation ledger](https://github.com/Richarddavis47/dtos/blob/aab061906cc2c05b064e667fc9eebacd63674eee/phase-8a.1/preservation-inventory.csv) · [2367 supplement](https://github.com/Richarddavis47/dtos/blob/5100159fe4273b8195bf0a9b822679c1eac243bc/.task-evidence/phase-7g-2367/production/final/preservation.md)
- [Component and interaction catalog](COMPONENTS.md) · [Token definitions](tokens.css) · [Migration guide](INTEGRATION.md).

## Reproduce from the repository root

Use the existing DTOS development Python and Chromium installation.

```sh
python phase-8b/build.py /tmp/DTOS.html
python phase-8b/qa/accept.py /tmp/8b-acceptance
```

The generator reads the existing browser Eastern formatter and exact integer Market indicator from this checkout. It embeds the licensed OFL Outfit font and notice. No package installation, CDN script or server is needed for the offline file. Open as a web document with JavaScript allowed. A viewer that only displays files may block scripts. In a private development environment only, append `--portraits` to QA or `--private` to the build command to permit the existing numeric Sleeper image paths. Never distribute the private build as a public demo. The QA harness serves a loopback FastAPI route behind DTOS account middleware in a disposable store and never mounts it in the production app. Pass `--result-only` for the narrow replay layout check.

Direct entry anchors include #home, #team, #lineup, #changes, #player, #picks, #depth, #trade, #replay, #alternative, #empty, #league, #market, #rankings and #saved. Only the selected fixture entry point is restored after reload. History within the tab retains scroll and disclosure state. The tab keeps temporary drafts by league. Reload discards edits, reviews, league choice and filters. Browser Back can return to its original league. The separate recorded example is immutable.

## Proposed guidance for a later approved integration

Before a surface changes, review the compact original at full size, its corrections, the current script and data owner, the 8A.1 field and state records, the 2367 supplement and all subsequent accepted deltas. Update the mapping with observed proofs for that route. Keep the historical archive immutable. Accept a visual direction separately from a functional migration. Require owner visual review, equivalent fresh and stale records, keyboard, short phone, real Safari and account isolation checks. Keep the repository’s existing release controls. This proposal changes no governance.
