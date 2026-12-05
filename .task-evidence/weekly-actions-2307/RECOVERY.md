# Build 2307 recovery

The release candidate is 8c70d27323eff8a49d0c98dc45f83845afa02bc7, tree 371d8ae26f9c9f55ba0af152bf8e3aa4db6b9e80, draft PR #396. Production and main were checked at v1.22.91 / build 2306, 18843668ace8171e761bf1cc8a1cfc309cde4938. v1.22.92 / build 2307 is untagged.

Corrected focus passed all 72 tests with no OOM under 2 GiB. See trust-exact/original.log and release/public-evidence-receipt.json. The earlier draft bca77e0 had three Front Office brief assertions fail in hosted beginner-navigation. Do not reuse any earlier-tree results. Its local run was stopped deliberately, exit 143, to avoid repeating a suite already shown to fail on that source. Originals and attempt disposition are in release/prior-attempts.

### Active exact-source checks

- Local canonical container dtos-2307-suite-final-full, ID e90a5d3a69b42e15482838204b52bc200885a7a420e961d42d2b94c6c5666bf0. Do not launch another full run if this is active.
- The extracted runner logs live at /dev/shm/dtos-2307-canonical/full. Its authenticated Docker exit state, monitor log, and second byte copy are handled by /tmp/dtos-2307-canonical-controller/run-canonical.py. The preserved runner is release/run-canonical.py. See canonical-controller-original.log.
- Hosted exact runs 47471552833 (Canonical), 47471552806 (Product), 47471552728 (Tooling), and 47471552772 (Lifecycle). Checks on the final head are followed separately from prior attempts. Collect all 13 required jobs via release/build-artifact-queue.py after the runs end. host-controller.js indexes and seals original artifacts after local scratch is released.
- finish-local-controls.sh checks the true exit and runs the standing local supplemental commitments after the canonical run exits. It is currently attached via controls-corrected-original.log.
- Publisher worktree /workspace/dtos-publisher-2307 is based on release baseline and isolated from the feature tree. The guard code and regressions carry forward from v1.22.91. Do not dispatch until canonical, hosted, resource, and current screenshot review receipts exist.

When the native sidecars complete, inspect the changed Home and Front Office images identified by release/visual-reuse-proof.json at 320px and 390px as well as desktop. Record the manual review through seal-reviewed-visual.py. Then prepare the guarded publisher via final-preparation.sh with a verified transport directory. Keep the other publication decisions bound to the exact receipt and current main. Publish-controller.js monitors both phases, verifies Render and records the owner-access limitation. Baseline owner inspection returned HTTP 401. No physical iPhone is available in the selected environment.

The intermediate 66eb919 attempt passed the earlier brief assertions, then failed the standing Front Office trust sentence in local regression batch 3 and hosted Product. The original failure and the deliberately ended local run (exit 143) are retained separately. Exact 8c70d27 restores that qualification and the supported starter comparison wording, while retaining the specific new information.
