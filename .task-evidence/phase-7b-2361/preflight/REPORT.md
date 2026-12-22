# DTOS Phase 7B | Trade efficiency
## Released build 2360 and preflight for 2361

22 December 2026 · Independent historical review · No release decision

**Keep Brown, check the seller’s quarterback cover, and negotiate before spending the second for Cousins.** The clearest problem is a set of favorably labelled choices with different costs and no explanation of what a higher price buys. Ranking alone cannot fix it. The less expensive Young route was already second while the expensive one was fifth.

This appendix describes build 2360. It contains no new application implementation, fresh provider capture, build 2361 result, preparation certificate or deployment. The run is reproducible from the sources below. No private preferences or production Trade requests were used.

## 1. Identity and release path

The production merge is 1e1a1862e0d35551df16eccabd0028a27df8325f on main. The application tree 1c9016e13f802752065fc57b5eca32eb21276730 matches tested source e1e171f12427dae0cb4993f97042b7ca247b79a1. The annotated, unsigned v1.22.145 tag points at the merge. Immutable release 492617605 has 26 attachments. GitHub run 51135455752 re-downloaded every one, compared its size and SHA-256 with the pinned release inventory, and checked the release checksum list. The release is available as a fallback. No rollback was attempted.

Render deployment dep-dclbnsff3r2c73du0iog was live at the merge, with completion time 2026-12-22T18:06:54.40442Z. At 18:25:03–04 UTC /health/live, /health/ready, /welcome and /account/sign-in returned 200. /api/my-dtos and /api/inspect/live/teams returned 401 without credentials. These checks cover public endpoints only. No signed-in or physical-device acceptance is implied.

Previous guarded preparation 51128510268 and publication 51131549719 both succeeded as Richarddavis47 on publisher 3fe1ad5c5cc029e2934889910a11aff69248d863. The workflow requires an approved workflow_dispatch actor and verifies the run. The current connector can read, push and observe workflows. Its exposed rerun methods cannot create an owner dispatch. A push is unsuitable evidence of a dispatch.

**Capacity test only.** GitHub Actions run 51135707975 used the released source on an Ubuntu 24.04 runner. It built the existing validation image, created a disposable SQLite database, loaded a synthetic Chromium page through Playwright inside the network-isolated container, checked membership and verified cleanup. The kernel reported memory.max 2147483648, memory.swap.max 0, cpu.max 200000 100000, peak 303280128 bytes, zero OOMs, zero kills and no remaining workload. The existing supplemental receipt verifier accepted the probe shape. Four scratch parts reassembled byte for byte. The verifier rejected a changed part. The separate readback runner reported 94,303,522,816 bytes and 18,408,967 inodes free. These readings describe short hosted probes only. Neither is a canonical run, local execution or a capacity guarantee for a full validation.

The local workspace was offline during this investigation. A compliant local execution requires direct kernel verification on an available machine. If unavailable, the smallest alternative requires separate authorization for 2361. Keep the normal hosted run. Put the complete local suite and its supplements on a different fresh runner. Bind any isolated publisher exception to one version, build, commit, tree, plan and original receipts. Check independent boot, runner, job, workflow, process, archive, inventory, full gates, kernel measurements, original logs, checksums and cleanup. No provision of the historic 2359 waiver or the 2360 approval grants this scope.

The existing plan expects the full validator, every required check, independent exact-source evidence, restoration preflight, native actuals, unused-memory recovery, resident refresh, preservation, focused, draft capital, feature, partner history, team need, protection, fixture isolation, harness and data checks. Preserve acquisition, franchise progress, completed trade, browser, lifecycle, prior-failure, publisher and standing visual controls. The historical 5,099 tests, 10 gates, 13 checks, 14 supplemental groups, 207 publisher checks and 76 standing screenshots describe the earlier release only. Recalculate discovery on the final source. Verify preparation, certificate and attachment readback before merging. Publish with that preparation ID on the same verified publisher. Keep PR 449 separate.

## 2. Scope and independent count

I checked the Phase 6F, Phase 7A benchmark and final evidence manifests. The 7A capture is dated 2026-12-22T08:32:21.653637Z. The 42 franchises have 1,202 roster assignments, 412 distinct matched players and 438 exact picks. The study used leg 15 rosters, injuries and standings in simulated open deadline weeks. This tests decision logic. It cannot prove that trades could be submitted at capture time, establish manager intent or measure future outcomes.

- Day Traders had 10 teams, 120 exact picks, week 13 deadline and week 14 playoffs. The independent opening screen supported 154 of 260 active players and 8 complete groups.
- Granite Gridiron had 12 teams, 108 picks, week 11 deadline and week 15 playoffs. The screen supported 153 of 236 and 6 complete groups.
- Arkham Asylum had 10 teams, 120 picks, week 12 deadline and week 15 playoffs. The screen supported 159 of 218 and 9 complete groups.
- Dynasty Best Ball had 10 teams, 90 picks, week 13 deadline and week 14 playoffs. The screen supported 177 of 299 and 7 complete groups.

All 42 have standings and the coverage file records weekly matchup counts. The independent lineup screen and the complete bilateral evaluator answer different questions. Missing depth comparisons remain unknown. Of 65 visible packages, 41 had exact package IDs in the preserved detailed rechecks. The other 24 cannot inherit the depth of similar trades. The archived methodology retained freeze digests and outputs while raw provider files lived on a disposable mount. A new comparison needs one common capture on the final source and released baseline if the original full state cannot be recovered.

**Historical 2360 tally.** 102 searches, 14,927 full evaluations and 11,739 distinct directed packages. Counts were 3,543 hard invalid, 6,715 strategically poor, 2,766 missing required evidence, 1,741 counterparty limited, 50 requiring a goal, 110 credible and two optional. The 51 primary entries and 14 grouped alternatives produced 65 visible choices from 64 distinct identities. 86 searches were empty. The requested 54 Win Now searches consist of 24 original and 30 additional, with 24 and 22 empty respectively. Eight separate goal and repeat controls remain in the 102. There were zero recorded prepared provider calls.

The 7A summary measured 1,246.49 seconds elapsed, 1,245.78 CPU seconds, 11.54 median seconds and 402,669,568 bytes peak process RSS for these 2360 searches. These are historical observations. The peak is not a container peak. There is no measured 2361 performance change.

## 3. How the selection process loses information

1. Ownership, roster admission and candidate construction precede bilateral evaluation. Trade For and Shop admit up to 240 evaluations over three phases. Recommended examines up to 6, 24 and 48 theses across phases with a 180-evaluation ceiling. Earlier phases can stop at five diverse results. The candidate admission code checks identity, scope and capacity. The historical data contains no exact within-search duplicate evaluation. Across searches 3,188 occurrences exceed the distinct count. Goals, sides and repeated controls make those unsafe to remove globally.
2. The shared evaluator separates Neutral prices, customer Custom valuation and partner evidence. Custom mode retains neutral partner dimensions. Personal preferences reorder within constraints. Both qualification paths respect the franchise guard. An optional trade remains a separate class. No proposed cost comparison may reverse a safety exclusion.
3. The ordering in services/trade_search_policy.py starts with verdict, franchise decision, goal-dependent weekly benefit and capital. It checks partner strength, confidence, package adjustments and distance from parity. Diverse selection groups by partner and primary outgoing and incoming identities. It admits up to three variants inside each family and favors new targets, outgoing assets and partners. A change of outgoing player can create a new primary card even if it buys nothing extra.
4. Trade For selects the fit leader plus the cheapest eligible exact-target gross send when priced. Extras received can differ. Shop uses the chosen return preference, roster need, reserve evidence, confidence and identity. Recommended applies personal preference after grouping. Shopping and targeted searches can group picks by year, round, range and slot without comparing original owner in the display signature. Inspect exact ownership before collapsing a choice.
5. The existing revision comparison demands identical totals on each side in every available valuation mode, matching personal intent, draft and capacity details and supported periods. It checks both sides, but cannot resolve a different-price comparison. Make It Cheaper has a separate 160-evaluation repair ceiling and three-result cap. Preserve that separate action, customer locks and explicit negotiation requests.
6. Current lineup detail and saved evidence need different treatment. The saved UI retains bounded evaluation and comparison records. Historical verdicts must remain as captured. A comparison must carry its own source and valuation context. Never issue new searches for opening details or returning to a saved offer.

Phase 6C’s rationale for alternatives and qualified empty results still applies. Phase 6C.2 showed why cheap shortlists can miss a quarterback tier-down. Phase 6D showed why counts can miss a real absence cost. Phase 6E preserved identity and added strategic context. Its incomplete 4,946-evaluation reconstruction cannot measure the quality of the 7A opportunities. Phase 6F had 14,766 evaluations per build on another capture. Differences across those dates do not isolate a software effect.

## 4. Package screen

I compared every unordered pair of the 112 credible or optional observations within a single request. There are 740 pairs. Exactly 48 share a return, 168 share an outgoing package, 71 share assets on both sides, 241 share at least one asset on one side only, and 212 are separate. The categories are mutually exclusive in that order. Different targets or partners require separate comparisons of the need being solved. Their weekly gains alone do not order them.

The narrow screen requires the same request, seller, partner, complete exact return, full prices, equal class, verdict, partner plausibility and reserve-loss flags. The lower-cost route must match or beat the other in all six production observations across both teams, using a 1e-8 floating-point tolerance. Missing values fail the comparison. No horizon is summed. This identifies **27 comparisons, 15 higher-cost packages in six searches**. Twenty comparisons have equal customer production. Seven distinct higher-cost choices were displayed. These are review candidates. Booleans cannot establish equivalent insurance, available capacity, pick timing, long-term utility, partner compensation or private price preferences.

- Day Traders number 7. Shipley plus club 3’s 2029 fourth costs 286 for DeVito. Connors or Ott with the same pick costs 248 and improves the buyer’s weekly change from 4.08276 to 7.82976. Their seller still loses 2.25104 weekly. The cheaper options existed before display. Check the seller’s return and the buyer’s reserve options.
- Day Traders number 21. The third-round route spends 15 extra compared with number 20 but retains an earlier fourth. That timing difference could matter. Keep the choice explicit.
- Arkham number 36. The separate Kupp and Brown case follows below.
- Arkham numbers 43, 44 and 46. The Smith plus club 4’s 2027 fourth opener for Mahomes costs 636. The other outgoing totals are 674, 649 and 709. They buy identical lineup outcomes. A different round may improve future compensation, but it supplies no immediate quarterback replacement. Verify the seller can live with the loss.
- Best Ball number 55. Mayer costs 124 more than McCord in the Daniels purchase. McCord terms lose the customer’s last projected QB reserve in two weeks. Mayer terms instead expose the partner, who loses a projected reserve and gets no confirmed weekly cover from Mayer. Paying more can preserve a useful player. Establish the partner’s reason before recommending it.

The 27 pairs overlap. No sum of gaps represents savings. A family of related offers is a single negotiation opportunity.

## 5. Three decisions that should change the conversation

### Bryce Young | Arkham club 2 buying from club 7

Phase 6F cards 35 and 37 were priced 493 and 694 for a 502 return. The 201 gap bought nothing in the recorded customer windows. In the 7A study Young remained 502. Club 2 owned its exact 2028 first worth 374. Kupp was 113 and Brown 319. So the same two constructions cost 487 and 693. The gap is now 206. Brown was tagged IR in that capture. A longer-term return to action remains unknown. Preserving his rights can be valuable even when he provides no confirmed weekly cover.

Both customer projections gain 2.7588 immediately, 7.42169 per supported week and 16.5494 across the playoff window. Young enters the projected lineup. Club 2’s projected QB backups rise from one to two, including Nix. Both offers spend its last 2028 first and leave two 2029 firsts. Neither includes an extra active player on net by player count. A move involving an IR player can have a different active-slot cost. Both passed the shared evaluation. No exact reserve move or release is established by that pass.

Club 7 receives zero immediate and playoff improvement in both constructions. Kupp adds 0.28536 weekly versus Brown at zero. The seller loses its last projected reserve QB in Weeks 12–18. Without Burrow, Jeudy enters in the recorded scenario. The seller’s absence cost rises from 11.99 to 40.87. The seller already has five firsts in the observed portfolio. Another first may matter, but it cannot fill a QB slot. The common seller problem survives both offers.

**Negotiate.** Keep Brown. Explore Kupp first only after checking seller cover. The pool also contains Higbee and the same first for 542. The buyer keeps the same immediate and playoff changes but drops to 6.96 weekly. The seller gains 1.11 weekly and 1.71 over the playoffs. Otton terms at 628 improve the seller by 1.34 now and 3.68 over the playoffs while giving the buyer less. These are genuine trade-offs, with no proof that either restores a quarterback. Walk away if the seller needs a replacement the buyer cannot spare. The Arkham clubs were 6–8 and 5–9 in the recorded state. The simulated Win Now goal does not prove either still had a championship path.

### McCord and the near second | Dynasty Best Ball club 8 buying from club 6

McCord was 138, Ayomanor 205, club 8’s own 2027 second 323 and Cousins 328. The displaced pair cost 343, a premium of 15. It gained 0.088 now, 5.04804 weekly and 25.1522 in the playoffs versus the seller’s 3.318, 1.86332 and 5.9986. The current projected margin changes by 0.088 − 3.318 = −3.230, moving a 0.94 edge to a 2.29 deficit. The old customer lost final reserve cover in Weeks 13 and 14. A different Ayomanor bundle retained the same conflict. The other three timing exclusions were not displayed. Check the actual deadline before considering a delay.

The replacement was already credible and moved into slot two. McCord plus the second costs 461, a premium of 133. The buyer gets 1.338, 5.61624 and 26.7432. The seller gets 0, −0.57028 and −2.8514. Incremental changes for the buyer are +1.250 now, +0.56820 weekly and +1.5910 over the playoffs. For the seller they are −3.318, −2.43360 and −8.8500. The new current projected edge is about 2.28 if the same margin applies. These are separate periods, not additive returns.

The extra 118 retains Ayomanor, avoids reinforcing a current opponent and uses the only 2027 second on club 8’s captured ledger. It leaves its 2027 first. Club 6 was 2–11, tenth by scoring and lacked a 2027 first. Near capital can matter to it, but no private goal is known. The exact replacement has no matched depth detail among the 65 rechecks. Do not transfer the displaced trade’s backup loss to this one.

**Negotiate before committing.** Holding preserves the 0.94 edge and the pick. Waiting may end the opportunity because Week 13 itself is the simulated deadline. Try a less expensive non-starter structure if the calendar allows. No other eligible Cousins construction survived in that request. Daniels for McCord plus a first gives more weekly help and a smaller playoff gain but hurts his seller. Nix costs the same as that Daniels construction for less help while causing a smaller seller loss. A favorable slot alone does not justify spending the second.

### Young for DeVonta Smith | Arkham club 7 buying from club 9

At 502 out and 441 in, the assumed starting lineups gain 8.641 and 2.1926 now, 7.37929 and 4.86697 weekly, and 23.655 and 24.479 over the playoff window. Smith was questionable. In the supported Week 12 scenario, club 7 retains two starting QBs but loses its only projected backup in seven weeks. Without Burrow, Johnston enters. The additional loss is 40.54 − 11.99 = 28.55. The difference versus holding in that scenario is approximately 8.641 − 28.55 = −19.909. There is no injury probability in this calculation. The partner’s projected QB backup count improves from zero to one.

The released depth helper marks any starting lineup conditional if a starter is not active. The franchise exposure loop skips the entire week when either lineup is conditional. This protects against treating uncertain forecasts as facts, but can leave a favorable verdict beside a severe conditional case. The broad reserve flag was false for both franchises even as the detailed QB evidence showed the loss. A generic reserve indicator is insufficient for package comparison.

**Require cover.** Confirm the receiver’s availability and establish a supported replacement before sending. The larger Smith and London return buys more weekly and playoff production at additional cost. Its QB risk still needs a separate check. Keep Young if the customer cannot tolerate that contingency. A single-QB team with another proven backup, a verified successor or a smaller adverse scenario can reasonably reach a different conclusion. An inactive prospect and a future pick cannot establish current coverage.

## 6. Independent assessment and next tests

The independent review covers all 65 visible choices. Four merit pursuit as presented, 38 require negotiation or verification, 22 favor holding and one lacks enough role evidence. The displaced Ayomanor construction is separately marked Wait with a deadline qualification. These are analyst judgments for a simulated open window. They cannot measure acceptance or win probability. Each CSV row includes the capture’s original class and verdict. Only the historical buyer and counterparty are represented.

The strongest positive controls are the smaller Slovis or Henry constructions for Stroud, the Pitts and Nix package with flat seller production, and Tucker plus the exact third for Goff with both sides improving. The Allen offer with a large projected gain is a useful premium counterexample. The Mahomes alternatives test identical output under different timing. Mayer versus McCord tests whether the risk moved from one club to the other. The Watson alternatives test early versus distant capital in a one-QB format.

Suggested decision order for the unimplemented feature:

1. Keep eligibility, ownership, deadlines, protection, bilateral legality and evidence compatibility ahead of all presentation changes. Keep neutral and personal costs separate. Apply personal preferences only to the customer.
2. Compare the exact-return families of already evaluated eligible choices first. Require compatible weeks, roles, projected coverage, absence impacts, draft retention, roster capacity and both teams’ results. Treat unknown depth as an unresolved condition. Never describe another club’s private preferences.
3. Prefer a lower-cost credible opener where the football evidence supports it. If it sacrifices cover on either side, surface the trade-off and the supported remedy. Preserve a higher price when it buys meaningful help. A different pick origin always keeps its own identity.
4. Keep conditional absence effects separate from the normal projection. Reassess any replacement promoted after a timing exclusion on its own terms. Do not invent a concession, walk-away number or acceptance probability.
5. Preserve saved decisions and limit all comparisons to one request’s compatible evidence. Reuse optimizer results. Review budgets only after measuring missed alternatives with the existing ceiling.

## 7. Sources and reproducibility

GitHub repository Richarddavis47/dtos. Every commit below is a fixed source reference. See also method-revision.txt and method-run.txt. The method and rationale mapping accompany the downloads.

- Phase 6F investigation 36e6db113fcdcc2c73de0f0f06d8b11384bf9449.
- Phase 7A preflight 4f8bc71b7ead2ab6e3f4f3b7c367d518d9b3c4be, raw benchmark ff6680f3b58339dd0eb1ab63ceba41551e73d72a and final a43735fb8c9ae5a2bb4b52ac2420d02269b370e6.
- Source files include services/trade_intelligence.py, trade_search_policy.py, trade_for_acquisition.py, trade_cheaper_repair.py, trade_depth.py, trade_franchise.py, shop_asset_search.py and recommended_trade_search.py. Inspect the two Trade JavaScript views for restoration.
- In separate checkouts, use the benchmark and final directories below .task-evidence/phase-7a-2360/production. Invoke python recount.py BENCHMARK_DIRECTORY FINAL_DIRECTORY OUTPUT_DIRECTORY with independent.json alongside the script. The method verifies both manifests, then checks each search count, duplicate identity, coverage of visible reviews and comparison totals.
- First recount 51136502011 stopped on six independently edited notes that omitted their classification field. The mapping was corrected, with all original assertions intact. Run 51136615265 succeeded. Both workflow revisions remain on the research branch. No changes were made to application code, protected branches or production data.

- Report packaging run 51137477380 found no original frozen file names in the paired result archive. It stopped when the version-reporting pipe closed early. The next revision reads the report library version directly and preserves the original error. No validation assertions changed.
