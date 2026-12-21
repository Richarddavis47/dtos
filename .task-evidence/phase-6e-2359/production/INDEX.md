# DTOS Phase 6E • candidate evidence

Decision **HOLD**. [Draft PR 448](https://github.com/Richarddavis47/dtos/pull/448) targets 2359. Commit 63264b390c6e7b5c311df91e001fb0c9945bf6f0 and tree 77d11456501fc72f23019b1fad54afdd034a807f. Production observed at 2358.

- [Report](final-report.md) and [PDF](DTOS-6E-Report.pdf)
- [Independent Scout instructions](SCOUT_HANDOFF.md)
- [Download evidence ZIP](DTOS-6E-Evidence.zip) and [SHA-256 manifest](SHA256SUMS)
- [Candidate files](changed-files.csv), [hosted jobs](validation.json) and [canonical gate outcomes](canonical-gates.log)
- [56 archived searches](historical-searches.csv), [24 Win Now](historical-win-now.csv), [31 individual choices](historical-visible.csv), [3,518 reference packages](historical-reference.csv) and [ten independent assessments](reference-assessments.csv)
- [Preregistered expectations](expectations.csv), [independent lineup checks](independent-lineups.csv) and [synthetic holdouts](synthetic-margin-holdouts.csv)

The historical exports preserve the 2357 capture and do not represent a new paired replay. See source-hashes.csv for the checked source subset. To reproduce the independent arithmetic, use Node in an isolated directory. Run `node audit.cjs /path/to/phase-6d-2357/production` against the published 6D evidence at 5f191c4b390eed0bb5f173dc79a2e71559e31678. Run `node sensitivity.cjs` in this export for the visible-offer and tie comparisons. Neither command contacts providers.

Verify with `sha256sum -c SHA256SUMS`. The archive includes its own manifest of the enclosed files. The repository manifest also covers the ZIP. An offline executor prevented local gates, hands-on screenshots and the full paired application benchmark. No release or new deployment.
