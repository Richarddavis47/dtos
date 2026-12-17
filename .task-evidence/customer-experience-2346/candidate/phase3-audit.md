# DTOS Phase 2 restoration and Phase 3 source audit

## Starting identity

The public readiness response named v1.22.130 / build 2345 and deployed commit `04cc36defb45348e0d9d27258f70fb1176463e5b`. GitHub main and the immutable v1.22.130 release pointed to that same commit. The application tree is `00b33cf9d9559ac7b8cae386ccf19888533ed4a6`. The next available version and build were v1.22.131 / 2346. See baseline-original.log. The read-only signed-in inspection endpoints returned HTTP 401 for this session. No account-wide export, write to owner data, real trade or Sleeper lineup change was attempted.

## Verified defect and causal trace

The browser passed the intended asset presentation through `assessmentContext`. Its contextual Back and navigation restoration used `restoreContext`, whose separate field list omitted `proposal_presentation`. The registered exact assets, aggregate totals and lineup effects survived through other fields. The fallback correctly refused current names for prior evaluations, leaving five unnamed assets and no individual price rows. The package adjustment also lacked a saved evaluation field even though its derived decision survived. The candidate restores the same size-bounded record used at capture and keeps both the package assessment and exact price display. Comparison and saved-offer display rely on that original source. No revaluation or provider lookup runs on return. The expanded price disclosure is keyed by the recorded evaluation within the active draft scope.

Original capped reproduction at 390 and 1280, using the immutable source and one real Evaluate request, showed five unnamed assets and zero price disclosures after contextual Back. The controlled prices were 480 + 475 + 211 and 776 + 390, independently summing to 1,166 on each side. The before-and-after experiment holds the team, projections, assets and evaluation fixed. The figures are fixture evidence and the Nix/Young split is synthetic. The initial native attempt was refused by normal Trade admission, because the unrestricted shell did not supply the production 2 GiB runtime. That log remains separate. The existing canonical image with the normal 2 GiB limit reproduced the issue.

## Price window discrepancy

A change of −84 ending at 858 implies 942 as its starting value, while −83 ending at 858 implies 941. Distinct eligible starting dates can produce those exact results. The original authenticated checkpoint sequence could not be read through this session. Controlled tests exercise both arithmetic cases. Source inspection and fixture reproduction established a separate visibility defect: Market can show compatible saved checkpoint movement without a compatible new endpoint, while Player Details previously required the stricter trade-signal field and omitted this comparison. The shared read now shows the recorded endpoints and dates on both surfaces. A history-only interval stays ineligible as a fresh trade signal. Missing current prices stay missing. No historical values are invented. Franchise Value and Offseason show the dates of their own comparisons beside each corresponding change.

## Other presentation boundaries

Trade rating and pricing use the existing evaluation and exact assets. The new decision labels apply to presentation. The original verdict and eligibility codes remain available in diagnostics. Both teams' costs and potential improvements stay visible, as do future trade restrictions. A close raw spread and a difficult package can coexist.

Lineup changes group entering and exiting players by stable identity. Slot-to-slot repositioning stays available on expansion along with the pre-existing eligibility and lock rules. The controlled five-slot example contains two actual substitutions, a submitted estimate of 169.87 and a suggested estimate of 172.23. Their difference is 2.36. Best Ball remains separate. The starting lineup calculation itself is unchanged.

Grade, Market, account and league status presentation distinguish a verified zero, missing inputs, saved earlier results, dates and actual sample counts. The coverage of a source is separate from the number of usable comparisons. Supporting calculations and specific records remain available in the existing detail controls.
