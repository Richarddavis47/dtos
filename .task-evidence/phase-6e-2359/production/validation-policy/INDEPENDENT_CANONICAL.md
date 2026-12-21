# Independent canonical release validation

## Trust boundary

This is a release tooling template based on the 2358 Actions publisher. It does not authorize an application merge or publishing the example 2358 plan. The application PR stays separate. Keep the existing trusted publisher branch, actor, release ref, plan and write token restrictions. Never run publisher code from an application PR. Both modes require the full set of 13 hosted checks including Product Browser, all supplemental evidence, source-bound visual review, the prior-release ledger and the existing prepare, readback and publish sequence.

**A is preferred.** Retain the original local canonical and PR hosted canonical on the same source, including local manifest and checksums. Reject identical raw test logs, gate traces, results and hosted capsule markers presented as local. An unavailable machine, an uncapped session or a failed run supplies no successful receipt.

**B is an exception per request.** The ordinary PR checks still run. A separate policy PR supplies the local failure receipt and binds a candidate to two fresh, fully witnessed canonical runs. Older hosted evidence lacks the new independent kernel observations. It cannot fill either slot. This costs two additional Linux jobs during migration.

## Adoption and each request

1. Protect `validation/independent/policy` outside the candidate. Require an independent human approval on the last push, stale approval dismissal, review of trusted tooling, no direct/force pushes or admin bypass, and successful publisher and isolation (first) and isolation (second) checks. Require an equally controlled per-release publisher ref. Review repository Actions permissions, billing allowance and artifact retention. No extra purchase is assumed. Checking the protected flag alone cannot audit the details of a ruleset.
2. Start from the last reviewed policy. Record the real environment diagnostic in `.github/local-enforcement.json`. Include observation time, executor, reason, source pair, compliant false and original sanitized observations. The reviewer must independently check the outage and access to alternatives. Refresh the receipt if capacity changes. A hash establishes integrity, not truth. If a compliant executor becomes available, use mode A.
3. Update `.github/independent-request.json` on an isolated review branch. Pin the exact application SHA, tree, version, numeric build, PR, SHA-256 of that diagnostic and the test inventory. Compute the latter from the unchanged original PR canonical as SHA-256 of Python json.dumps(sorted(test_ids)).encode() over every start, preserving multiplicity. Reconcile discovery with source and validate checks and both policy workflow files. The supplied request is for PR 448. Never include credentials.
4. A different trusted human must approve the final head. Merge only to the protected policy base, retaining exactly the reviewed tree. The request path change triggers two distinct first-attempt workflow runs. Each uses an independently allocated GitHub-hosted Ubuntu 24.04 runner and a fresh checkout of both policy and pinned application. Never rerun an old job as the peer. After failure preserve receipts, address the cause, review a new request with fresh evidence and rerun both roles. A policy branch push without protection cannot execute the pair.
5. Each role extracts the original full runner and attribution observer from the reviewed workflow. Python 3.14.3 uses the pinned manifest. Dependency install occurs before validation. Compare full pip, Chromium and dpkg inventories and requirements hashes, retain each image ID. Image layer timestamps can differ. No shared writable cache, volumes, test processes, browser profiles, fixture stores or databases. The validation container uses private cgroup v2, Docker init, no network, two CPUs and memory and memory-swap both 2g. The kernel must report memory.max 2147483648, memory.swap.max 0 and quota equal to twice period. Python, test PIDs, Node and Chromium must be witnessed inside. The namespace confines processes between samples. Samples alone cannot enumerate every short-lived subprocess. Require no OOM or kills, bounded peak, original successful cleanup, exited container and no residual application processes. Failure to observe required evidence is a hold.
6. On the trusted release tooling ref based on the production baseline, carry only the publisher allowlist. Use the reviewed publisher, capsule, witness, both workflows, tests and independent verifier. Keep the existing release regression suite with matching per-build plan and fixture names. The recovery workflow changes only /2358.json and guarded-release-2358- for the target build. Keep the policy request and diagnostics on the policy ref. Bind the standard release plan to the approved policy merge SHA. Add the following fields, with actual identities in place of placeholders.

```json
{
  "validation_mode": "B",
  "independent": {
    "review_pr": 0, "source": "<policy merge commit>",
    "request_sha256": "<exact request file bytes>", "inventory": "<reviewed inventory>",
    "primary": {"run":0,"job":0,"artifact":0,"sha256":"<original ZIP>","entries":0},
    "secondary": {"run":0,"job":0,"artifact":0,"sha256":"<original ZIP>","entries":0}
  }
}
```

Entries count rows in each manifest.json. Preserve canonical_entries for the PR original. Omit the local-canonical subtree from B recovery. Use supplemental-capital-capture/, supplemental-preflight/, supplemental-restoration-unused/ and supplemental-resident-refresh/ in place of the four local-prefixed supplemental paths. Retain all other evidence and assertions, including the distinct feature, acquisition, timing, browser and protected-asset checks. Run supplements in their required isolated environments. The visual package contributes its customer-acceptance/ tree, not an entire recovery archive. Recheck the unchanged 512 MiB safety bounds before preparing. Stop on overflow or expiry.

7. Run guarded audit and prepare on the exact reviewed tooling revision. It must independently read GitHub reviews, policy tree, role runs, jobs and artifact metadata. It redownloads the originals, checks contents, checksums, process evidence and exact inventory, and rejects reuse. Inspect VALIDATION.json, evidence-manifest.json and SHA256SUMS. Confirm the unpublished release attachment readback. Only then use normal protected application merge and guarded publish tied to the preparation run. Check immutable asset hashes, deployed source tree, startup, readiness, liveness, authentication and authorized read-only customer smoke. Preserve failures and timestamps. Never merge over an unexplained mismatch.

## Cost and residual risks

At 5482 seconds per prior execution, allow about 183 extra runner minutes plus provisioning, image build and upload. Two 175-minute timeouts bound job time at 350 minutes per request. Test probes and release supplements cost additional minutes. Check included capacity and storage before activation. No change to a budget or paid plan is authorized.

Independent provisioning catches cross-run variability and shared-state errors. GitHub control plane, runner pool, base image, package sources, checkout actions, repository, validator logic and reviewed publisher still share failure modes. Dependency equality detects drift between jobs but does not establish upstream correctness. Review pinned actions and image, requirement changes, original test discovery and independent business controls. Require clean environments and read-only checkout tokens. A compromised administrator or trusted workflow remains outside this verifier's trust model. Keep original archives and review receipts beyond Actions retention. Revoke approval or revert to A if any constraint cannot be established.
