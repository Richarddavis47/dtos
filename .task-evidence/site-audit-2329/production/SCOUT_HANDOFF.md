# Scout handoff · DTOS v1.22.114 / build 2329

Candidate `e2a6268c026fa252df3bb6af464cdd2f1d9d6e88`. Validated source tree `baa5248152f2cad63e78e75b53ec24666d3151c8`. Baseline v1.22.113 / build 2328 at `4ee711b600e3c423f1f542fd4e52a5adb978507b`.

Account and Your leagues resolve the same verified, league-specific franchise name as the switcher. Playoff Matchup Watch reads prepared NFL kickoff and final-game evidence independently of fantasy projections. Home reports a newly confirmed exact pick slot. Commissioner explicitly discloses tied roster-fit scores. After a confirmed closed deadline, Better Offer explains the missing current lineup comparison and points to the existing price preview.

A controlled Day Traders Week 14 replay found kickoff evidence for 11 of 11 submitted starters on each side. The released Watch reader reported zero known kickoffs on the same lineups with its prepared lineup profile absent. Authenticated read-only DTOS inspection returned HTTP 401.

The full local and hosted canonical validation ran 4,815 tests and passed ten gates under 2 GiB. All thirteen hosted checks passed. The focused run passed 109 tests.

Signed-in Day Traders acceptance and physical iPhone Safari acceptance remain open.

[Canonical release recovery](https://github.com/Richarddavis47/dtos/actions/runs/49055836981) · [Product browser journeys](https://github.com/Richarddavis47/dtos/actions/runs/49055837004) · [Validation tooling](https://github.com/Richarddavis47/dtos/actions/runs/49055836956) · [Linux Asset Market lifecycle](https://github.com/Richarddavis47/dtos/actions/runs/49055837001)

## Independent Scout acceptance

Use a signed-in Day Traders session read-only. Repeat on a physical iPhone in standalone Safari. Record the phone model, iOS version, time zone and build number. A 320px or 390px Chromium replay is browser evidence only.

1. Compare the Day Traders league switcher, Account and Your leagues. Each should show **Chase Bank** once as the team, with the Sleeper username separately identified on Account. Open a second connected league with a different franchise name. The original franchise should return when Day Traders is selected again. Please use an already prepared session and leave saved preferences and lineups alone.
2. Open the current playoff matchup and compare both submitted lineups and Sleeper scores. Verify the clock for the next group of players against the phone’s time zone. One missing game record should leave the other team and all supported starters visible. If a game has started and the approved source has yet to publish a result, expect a specific game-status explanation. A score of zero alone cannot establish whether it has started.
3. On Commissioner, open **Detailed Evidence · league assessments**, then compare a listed pick with the same exact pick in Pick Details and Market. Compare year, round, original franchise, current holder, tier or slot, quote and pricing basis. Partial price coverage should stay visible. Tied roster-fit scores should read as tied. A league without verified fit should show the evidence gap without a fallback score.
4. On Home, a transferred original pick follows its original franchise’s tier. Verify that **Pick Watch** can show a tier move without implying a price move, and that a newly verified Sleeper draft slot can appear. An unchanged tier should produce no alert. Follow the exact pick link and use the in-app Back control to return to Home.
5. With a confirmed closed deadline, Home and Front Office should direct the manager to the manual Trade Calculator. Review two disposable draft packages of different balance and verify Balance, Evaluate and preview availability. Leave everything as a preview. Discovery should stay closed. Use a disposable fixture for edits or extensive workflow testing.

## Reproductions and supported limits

| Area | Build 2328 reproduction | Candidate behavior |
| --- | --- | --- |
| Account franchise | Source-independent Account request could see only the legacy saved manager name. The Your leagues card printed the saved label a second time. | Account and the switcher use the same existing league-scoped franchise resolver. A known missing team name has a single plain fallback. No hydrate or membership rewrite is required. |
| Matchup Watch | The old reader required a compatible team-strength schedule. In the controlled Day Traders replay without that profile, it verified 0 of 11 kickoffs for each side. | The approved globally prepared NFL season schedule supplied 11 of 11 verified kickoff times for both teams. Each side had 10 upcoming and one completed game at the replay clock. Actual fantasy scores were 4.54 and 2.82 from Sleeper. |
| Commissioner | A counted top tie could be presented as a limited roster-ID-ordered list. | A supported common lead is explicitly tied. The exact Neutral pick quote matches Pick Details and Market. Missing comparable evidence cannot establish a high-priced pick or a roster-fit score. |
| Home Pick Watch | A confirmed exact slot could be dropped when the unresolved estimate used a different method. | Canonical Sleeper slot proof can follow that transition. The ordinary time, league and exact-identity checks still apply. Transferred picks and genuine tier movements have their own fixture controls. |

The Day Traders capture used public Sleeper and nflverse source records at 2026-12-12 22:46 UTC. Next verified kickoff in the replay was December 13, 18:00 UTC (1:00 p.m. EST). The authenticated DTOS read-only endpoint returned HTTP 401. This blocks verification of which schedule condition occurred in the production process and of the signed-in display. The approved schedule supplies kickoffs and published final results. It has no independent live-game marker for the elapsed game cases tested. Safari hardware acceptance remains open.

Lineup Review, My Team, Playoff Readiness and the checklist still use their verified prepared lineup profiles for actionable advice. Their shared schedule preparation now evaluates schedule knowledge separately from the projection timestamp. Bye Planner keeps its full-schedule coverage requirement, and Player Details uses compatible player-week evidence. Matchup Watch resolves submitted player identity and team before using an approved schedule fact. No Watch visit triggers a provider fetch or rebuild.

The independent closed-window Calculator replay found a separate build 2328 error. Better Offer indexed a missing current-week horizon and returned HTTP 503. The final candidate returns the confirmed deadline and directs the manager to **Even out the price**. It keeps the original proposal and does not generate candidates without a current lineup comparison. Balance and manual Evaluate accepted both disposable packages, 821 sent for 773 received and 250 sent for 973 received including the exact 2029 third. The prepared comparison opened without evaluation, search or a draft change at 320px, 390px and 1280px. The original 503 and fixed replay are included in the evidence.
