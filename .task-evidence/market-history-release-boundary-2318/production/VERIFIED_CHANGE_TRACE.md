# Retain compatible Market history across app releases

Render and GitHub main matched DTOS v1.22.102, build 2317, commit efc493707b082a07a9d369f52c98f3002509bce8. PR #407 is the release candidate. An unrelated documentation draft was open.

## Day Traders production evidence

The build 2308 and 2311 audits retained examples of Allen with a current price and no older comparison. The December 9 read of the configured inspection endpoint again returned HTTP 401. The audit did not read the owner's Market or Player Details pages or Allen's private stored observation rows. It cannot determine whether the original live case reflects a missing capture, incompatible price evidence or the release boundary reproduced below.

FantasyCalc's approved public current endpoint mapped provider ID 6170 to Sleeper player 4984. At the audit retrieval on Dec 9 at 22:47 UTC it showed 9,992 raw provider units, with a native 30-day field of −713. Bijan Robinson, Sleeper 9509, showed 9,499 raw units with a native 30-day field of +557. The response supplied no verified provider update stamp or dated historical pair for those movement fields. Earlier public receipts from Dec 3, Dec 5 and Dec 8 observed 10,038, 10,004 and 10,122 raw Allen units. Those separate receipts cannot establish what DTOS stored or reconstruct canonical 0–1,000 history. The configured FantasyCalc reference is 12-team 2-QB dynasty PPR. Day Traders is 10-team Superflex PPR.

## Reproduction and correction

The admitted ingestion path binds the exact Sleeper asset and selected quote to the recorded source, provider format, normalization, Market pricing methodology and observation clock. The sparse store retains event-backed quotes and can reuse identical material evidence. The shared service checks the observation and knowledge timestamps against the requested cutoff, then checks pricing compatibility. Player Details links to that same Market comparison and separately labels FantasyCalc's 30-day change in native provider units.

The matched Day Traders and Granite fixtures retained both 780 and 865 Market-point observations on the same basis and with the same methodology digest. The first failure was in comparison_reasons. It compared the entire checkpoint stamp, including the app version, and labeled different releases as different methods. The correction treats the version prefix as provenance when the explicit price identity and methodology digests agree. The 85-point dated result now renders on both journeys. Genuine methodology changes and incompatible observations remain blocked. No stored evidence was rewritten.

Controls cover an empty store, incompatible reference format, same-time evidence, distinct-time true zero, Bijan as a dated positive control, the historical trade cutoff, and active-league isolation. No public price history was imported into DTOS.

- [Build 2308 trace](https://github.com/Richarddavis47/dtos/blob/ecbb65ffbe58adad99ae4f6e9b83bdb7fcd34e49/.task-evidence/pick-market-2308/VERIFIED_CHANGE_TRACE.md)
- [Build 2311 trace](https://github.com/Richarddavis47/dtos/blob/4dbc7397159fe009f7561a3975714a7c1e8170be/.task-evidence/market-timestamp-2311/production/VERIFIED_CHANGE_TRACE.md)
- [Approved FantasyCalc current reference](https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1)


## Preserved hosted timeout

The first Product Browser job passed the 828 and 38 test batches. Its retained-history batch reported all 239 tests passing in 306.106 seconds, but GitHub recorded a timeout at the unchanged five-minute step limit. Later resource checks were skipped and their artifacts were absent. The previous release's 238-test batch took 278.228 seconds. The audit did not establish an application slowdown. The retry targets the failed job on the exact same commit and preserves the earlier job console and available original artifacts. Only a complete passing attempt can satisfy the gate. [Original failed job](https://github.com/Richarddavis47/dtos/actions/runs/48424632240/job/148734802506)

The second Product Browser attempt spent 14 minutes 47 seconds checking out the exact source. It passed the 828- and 38-test batches but the 45-minute job cap canceled the retained-history step after 4 minutes 25 seconds. It reached neither the final retained-history outcome nor the later resource checks. The third attempt reuses the same source and all unaffected hosted checks. [Canceled second attempt](https://github.com/Richarddavis47/dtos/actions/runs/48424632240/job/148759340815)

The third attempt completed every Product Browser step and all 1,105 tests. [Passing same-source Product Browser job](https://github.com/Richarddavis47/dtos/actions/runs/48424632240/job/148784803111)
