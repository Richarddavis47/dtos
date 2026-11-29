# Trade For walk-away evidence

## Latest candidate

Build 2286 is held on `d90133d8b561a8187dd86ec2318e955b847313c2` (tree `3ea50891afef8c7aaf4380bf69444bea6817f4ef`). The four Trade browser fixes passed in targeted and full-suite runs. Two other Trade browser cases still block full local validation. Hosted passed all 13 checks. [Root-cause evidence and exact final gate results](trade-browser-pressure/README.md)

## Earlier evidence

**Release held.** [PR #375](https://github.com/Richarddavis47/dtos/pull/375) contains candidate `3f3a19689b70beb01b1b5e9eb8e885917a83a094`, tree `9f5d965fe9b0e513e1d200de0e7e0bb1fcb2cceb`. All 13 hosted checks passed. The clean-runner replay completed all 4,699 local tests with one error and one failure. Four earlier local attempts are also preserved. Production remains v1.22.70 / build 2285. [Gate outcomes and exact blocker](RELEASE_HOLD.md)

- [Decision trace](DECISION_TRACE.md) · [Machine-readable cases](walk-away-decision-trace.json)
- [320px fixture](exact-source-fixtures/walk-away-320.png) · [390px fixture](exact-source-fixtures/walk-away-390.png) · [Exact-tree screenshot receipt](exact-source-fixtures/receipt.json)
- [Original hosted consoles](original-tests/hosted-original-consoles.zip) · [Original local attempts](original-tests/local-attempts.zip) · [Checksums](SHA256SUMS)
- [Independent Scout acceptance](SCOUT_HANDOFF.md)

The captures use prepared responsive Chromium fixtures. They cover explicit activation, exact picks, both verdicts, optional explanation, fixed-navigation clearance and draft restoration. Signed-in production and physical iPhone Safari remain unverified.

## Clean-runner follow-up

Both existing Rebuild journeys passed individually with the preview unopened. The complete local run hit a roster-space admission deferral and an independent FAAB replay timing assertion. The draft and production status are unchanged. [Exact-source replay, matched memory evidence, and original consoles](clean-runner-replay/README.md)

## Revised build 2286 candidate

The matched Rebuild comparison reproduced the memory deferral on both builds. The corrected transport and FAAB timing control passed both focused and full-suite execution. Other Trade browser deferrals blocked the mandatory local gate. The publisher remains pending a passing final local run. [Reproducible diagnosis, final gate results, original logs and checksums](guarded-rebuild-repair/README.md)
