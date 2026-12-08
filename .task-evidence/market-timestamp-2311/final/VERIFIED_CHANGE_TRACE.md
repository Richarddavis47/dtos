# Market quote clocks and missing history

Production and GitHub main were verified on DTOS v1.22.95 / build 2310 and commit `52b5d19608c39035624ea65c90fca9ff970dcdbf`. Its validated tree was `ad8859592bdaaaeacdd83a7a4acfab79a1aa9803`. The next version and build were available.

## Day Traders completed trade

Sleeper records Markgus13–Connecticut Clams transaction `1434302289622859776` completed December 3 at 19:45:27.449 UTC in Week 13. It contains player `13345` and four exact picks, originally roster 6's 2027 second, 2028 second and 2029 first, and roster 7's 2028 third. The two comparisons below use those exact assets. The price records in the matched replay are controlled.

| Screen | Evidence | Build 2310 | Candidate | Limit |
| --- | --- | --- | --- | --- |
| Home, Current Market | A canonical player quote retrieved Dec 3 at 21:34 UTC. A prepared Market publication at 21:45 UTC. Missing pick prices. | Current Market edge withheld. Source details used a generic source observation label beside a raw retrieval timestamp. | Current Market edge still withheld. Why this edge and Source & pricing distinguish “DTOS retrieved Dec 3, 2026 · 21:34 UTC” from “Provider update time unknown.” The publication remains separately labeled. | Retrieval cannot establish provider freshness or support the missing pick prices. |
| Original completed trade | 5 of 5 exact assets have eligible observations before the trade. Four are one hour old. The player quote is 54 days old. A later player quote is present in the control. | Five individually eligible prices are available. The package total is withheld because whole-package freshness was not verified. | The same five prices, dates and package conclusion remain visible. The later quote stays excluded. | Decision-time package freshness is unverified. |
| Market, Josh Allen shape | Exact Sleeper QB identity `4984`. Controlled current price 865. No compatible earlier record in the empty-store control. | 865 with insufficient comparable evidence. | 865 remains visible. Quote evidence says when DTOS retrieved it. A separate mismatch control explains that an explicitly incompatible saved price has a different comparison basis. | The live retained index for Allen could not be read. |
| Market, Bijan positive control | Exact Sleeper ID `9509`, compatible FantasyCalc reference with a dated pair. | Both dates and FantasyCalc attribution support the numeric trend. | Same dates, provider and numerical change. Quote retrieval and provider time remain separate. | Two observations do not give a daily series. |

## Source-to-screen

- FantasyCalc public current values returned an HTTP Date and no verified source-update field. That HTTP response time and FantasyCalc's raw 30-day movement are not dated canonical prices. The existing adapter writes the receipt to `retrieved_at` and leaves `source_updated_at` empty. DynastyProcess supplies a documented `scrape_date` with day precision. Its existing ingestion preserves the date and a separate retrieval clock.
- `market_times` preserves those clocks from each admitted provider. The canonical `PlayerMarketFact` retains provider-level clocks. Home receives them through the detached current publication and Market through Asset Market. The candidate labels the clocks in both UI paths and retains exact timestamps in the disclosures. The existing gate for the Current Market bar remains in place.
- Historical review loads the exact canonical Sleeper asset identities. It keeps compatible prices captured no later than the trade, requires a common basis and contemporaneous evidence for the displayed total. In the established rule an exact quote has both its oldest contributing observation and its source-knowledge clock at the recorded trade instant. Dated estimates remain eligible as individual observations. The roughly one-hour quotes also fail exact timing, so the 54-day estimate is evidence of the gap and not its sole cause. It does not use the newer Home publication as trade-date evidence.
- Neutral movement uses the selected provider observation, exact Sleeper ID, normalized 0–1000 scale, reference format and methodology. The sparse reader uses exact asset IDs and admitted dates, with provider/format/scale compatibility checked before calculating movement. A later current price incompatible with the latest saved observation previously produced a generic gap. The candidate gives that verified reason when no numerical comparison can be shown. Same-instant evidence cannot create movement. A true zero remains visible when supported by distinct compatible dates.

## Allen access boundary

The public FantasyCalc response on December 8 shows Allen as provider ID `6170`, Sleeper ID `4984`, 10,122 native units. Bijan is provider ID `9833`, Sleeper ID `9509`, 9,501 native units. The configured external reference is 12-team 2-QB PPR dynasty even for leagues with other roster settings. The values are raw provider units and do not establish current DTOS Market points. Day Traders has ten teams, Superflex and one point per reception.

The same public Allen reference was observed at 10,038 native units on December 3 and 10,004 on December 5 in the earlier Scout evidence. Neither receipt shows that DTOS captured that quote into a comparable canonical checkpoint. The available production inspection credential returned HTTP 401. The signed-in Day Traders Market route, its account-scoped presentation and the private retained observation rows for `player:4984` and `player:9509` could not be inspected. The result neither proves an upstream gap nor a DTOS ingestion loss in the owner account. No historical values were reconstructed or imported.

- [Public current FantasyCalc reference](https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1)
- [Sleeper Week 13 transactions](https://api.sleeper.app/v1/league/1313066632158924800/transactions/13)
- [Prior dated observations and normalization trace](https://github.com/Richarddavis47/dtos/tree/evidence/market-history-evidence-2302/.task-evidence/market-history-evidence-2302)

## Superseded hosted wording assertion

The first pushed candidate changed the disclosure label while an existing beginner-navigation assertion still looked for “Source observation.” The fallback price and status were intact. The corrected assertion checks that the provider update is unknown and that the original retained retrieval timestamp remains visible. The same ten Home correction tests passed. The prior hosted failure and the interrupted superseded local run remain separate from final validation. [Original failed hosted job](https://github.com/Richarddavis47/dtos/actions/runs/48149357352/job/147771958364)
