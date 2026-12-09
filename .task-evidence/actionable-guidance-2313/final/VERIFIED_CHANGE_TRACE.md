# Weekly guidance evidence trace

Production and main were verified on DTOS v1.22.97, build 2312, deployed commit `8090ff950940c98a5de4f4da9abaa84e227975b4`. The proposed build is 2313.

## Why the screens disagreed

Matchups joined the selected week and league scoring to a prepared Sleeper row. It identified a confirmed absence independently of the player’s scoring number. That absence was excluded from the submitted projection, leaving the known subtotal visible. The existing full-lineup review then required a comparable complete baseline and prepared optimum. With an absent starter and an unrelated projection gap, it returned no recommendation. Home and Front Office reused that result. The competitive outlook and partner analysis use broader comparison evidence and cannot establish a lineup move on their own.

A controlled Week 8 fixture uses the same shape without using private production data. The current slot and both kickoff clocks are known in the actionable case. In the locked replay the submitted starter’s kickoff has passed. A separate replay has an unknown lock, and the 1-QB control with no eligible QB on the bench shows why it cannot recommend a replacement. The next playoff opponent is unconfirmed in a separate prepared fixture. The service makes no head-to-head claim about that matchup.

| Evidence | Build 2312 | Candidate |
| --- | --- | --- |
| Submitted QB listed Out, other starting projection missing, owned QB backup with a compatible projection and both kickoffs open | Matchups shows the absence and partial score; no specific replacement on Home or Front Office | A named replacement in the same QB slot links to the selected Week 8 Matchup. The submitted starter and partial subtotal remain visible. |
| Same absence after the starter’s kickoff | Reported as availability or projection context | The locked slot is explicitly explained. The card does not recommend using the spare QB there. |
| Missing eligible backup projections or unclear partner need | The partner can be marked unconfirmed with broad coverage copy | The card names the missing position or projection input where the diagnostic supports it, and keeps one-sided leads distinct from supported two-sided evidence. |

The single-slot check leaves every other submitted assignment fixed. It reuses the build 2310 kickoff resolution and manual-substitution support, accepts only a currently eligible bench player with a compatible Sleeper projection, and checks both players’ locks, recorded scores, submitted roster assignments and evidence age. It never submits or solves lineups, and it does not calculate a point gain from an incomplete baseline. Earlier expiry is retained. An unsupported move stays context. Existing bye plans may still supply a supported later action. Trade’s search remains explicit and its bilateral offer evaluator is unchanged.

The original signed-in audit’s exact observation time, player-week rows and kickoff state were unavailable. The same league rules were checked in public Sleeper metadata. The physical iPhone/Safari and authenticated owner journey were not tested. The fixture names, scores, absolute kickoff times and moves are controlled data.

## Local validation repair

The first exact-source local run failed the existing FOIS cancellation test at its one-second worker-start assertion. It was stopped after the failing regression batch completed. The memory trace shows approximately 507 MiB used at the assertion, with no cgroup OOM events. The executor readiness probe had completed, but the real worker still had to import the fixture module before it could write the marker. A controlled 1.3-second delay applied only to that spawned worker’s fixture import reproduced the same local failure. Warming the test callable before the cancellation barrier passed the matched replay with the same delay. No application runtime, admission rules, test deadlines, or cancellation assertions changed. The first candidate’s logs are separate from final-source logs.
