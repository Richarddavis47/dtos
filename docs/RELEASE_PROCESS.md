# Release Process

1. Follow AGENTS.md and the explicitly authorized release scope. Preserve failed evidence.
2. Run focused tests while diagnosing; batch corrections before final validation.
3. Run the canonical `.venv/Scripts/python.exe -m tools.validation.validate_release`,
   full regression, lint, compilation, dependencies, whitespace, routes/OpenAPI and smoke.
4. Require ordinary, archive-warmed and combined-read Linux **application** lifecycle
   checks: cold construction, non-semantic reuse, one material replacement, compatible
   restart, provider-free requests, memory admission, responsiveness and cleanup.
5. Run lightweight browser product journeys with `requirements-validation.txt`:
   desktop/mobile navigation, authenticated A→B→A context, two accounts, Trade workflows,
   numerical contracts and accessibility. Do not create successful screenshot archives.
6. Review ancestry and diff; merge only green required PR checks. Release and deploy
   the exact merge commit; do not rewrite immutable prior releases.
7. Verify real authenticated production journeys and account/league/franchise isolation,
   full smoke, semantic inspection, stable-boundary restart and post-restart smoke.
8. Confirm storage/privacy, temporary-resource cleanup and clean synchronized main.

Current Visual, Live Visual, DINS and External Visual Mirror are retired. They are not
release gates and have no publication steps. Their historical failed evidence remains
accurate; old published release artifacts remain immutable. Shared product checks were
retained, not waived. Application memory and responsiveness contracts are unchanged.

See [validation architecture](VALIDATION_ARCHITECTURE.md). Version/build identity is
centralized in `app_metadata.py`. Stop for genuine unsafe or out-of-scope failures;
never weaken a gate or label an unexecuted check as passed.

## Independent execution when the managed executor is unavailable

Keep the hosted PR workflow and normal local run. For a clean candidate, use
`python -m tools.validation.release_pair --pr NUMBER --scratch PATH --out OUTSIDE_CHECKOUT`
before local canonical work. Select the actual writable scratch volume. Restore
an available managed executor or adequate temporary volume first. Preserve the
observations. Insufficient Docker storage requires the measured incompatible
image size. Two failed infrastructure observations must agree. Unknown errors,
product failures, application OOMs, assertions and slow runs cannot authorize a
change of location. A healthy preflight keeps the local requirement. Use the
same canonical image digest, lock, browser, observer and ten-gate command.

Once the primary PR check is registered, run
`python -m tools.validation.release_stages OUTSIDE_CHECKOUT` from the clean
checkout. Fetch the procedure source pinned in that module if absent. The
planner checks repository, PR, head, runtime and free standard Linux eligibility.
For an eligible failure it creates one source-bound independent branch with
four isolated jobs. It uses the sealed candidate bootstrap before starting any
suite. It also checks that the validator and observer remain unchanged. On a
private repository stop until included capacity and the no-spend limit are proven.
The two canonical jobs have 160-minute timeouts. Three supplemental jobs have
55-minute timeouts. Count normal PR checks, visual review, assembly and both
publisher jobs separately. Inspect retained bytes, queue and Actions limits.

After interruption run the stages command again, even with a new empty output
directory. It recovers the sealed remote plan for the selected source before
validating the branch tree. Do not generate another fallback plan for an active
source. This records registration, progress and
terminal transitions. Keep the external content-addressed receipts with the
source-bound evidence. A remote branch with the same parent and tree is reused.
A different tree, failures, missing artifacts or an incompatible runtime require
investigation. Use the original run ID to retry only a failed complete stage on
unchanged inputs. Preserve failed attempts. Never count a retry of the primary
as the second execution. Do not merge this tooling branch. No second owner,
secret distribution or personal access token is required.

The isolated publisher must read the execution plan from the verified
independent workflow revision. Compare the source and approved tooling delta,
validate the trigger with `eligible`, check both original archives with
`verify_runtime`, then `reconcile` their complete observed receipts. Check
GitHub repository, branch, actor, attempt, job, runner, artifact expiration,
hash, full test starts and stops, multiplicity, ten gates, cgroup observations,
process membership, container removal and all supplemental receipts. Keep
originals before expiration. A plan or local receipt alone confers no authority.
Require all standing customer controls. During **both** operations fetch and
verify the previous immutable tag, release commit, validated PR alias and
baseline tree. Require successful preparation, certificate and remote byte
readback before the exact-tree merge. Verify immutable publication, recovery,
production assets, health and the previous rollback record afterward.
