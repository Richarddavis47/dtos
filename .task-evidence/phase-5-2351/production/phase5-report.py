from common import *
def r(f):return json.loads((BASE/(f+'.json')).read_text())
s=load_source()
live=r('production-final-original')
sha=r('release-checksum-receipt')
local=r('local-verified')
host=r('host-canonical-verified')
site=r('live-public-demo-smoke')
startup=r('merged-checkout-verified')
read_only=r('owner-browser-observation')
public=r('independent-secondary-route-smoke')
assert live['immutable'] and sha['immutable'] and sha['independently_verified']==23
assert all(x['source']==s for x in [live,sha,site,startup,public])
assert startup['passed'] and site['passed'] and public['deployed_tree']==s['tree']
assert sha['deployed_commit']==public['deployed_commit']==live['ready']['deployment']['commit']==live['merge']
assert all(r(x)['outcome']['passed'] for x in ['guarded-prepare-original','guarded-publish-original'])
assert r('production-roster-route-verified')['merge']==live['merge']
assert r('production-static-verified')['passed']
assert [row['width'] for row in site['records']]==[320,375,390,430,1280]
assert len(r('production-stability')['checks'])==3 and all(v['http']==200 for v in r('production-stability')['checks'])
assert set(read_only['http_status'].values())=={401}
assert len(r('validation-runs')['runs'])==4 and all(i['conclusion']=='success' for i in r('hosted-active-status-original')['checks'])
url='https://github.com/'+s['repository']
download=url+'/releases/download/v'+s['version']
matrix=(BASE/'requirement-checklist.md').read_text().split('| Part',1)[1].split('| 14. Publication',1)[0]
files=len(r('production-static-verified')['assets'])
body=f"""# DTOS customer readiness · v{s['version']} / build {s['build']}

**PASS WITH LIMITATIONS.** The verified workflows support customer use. The most consequential defect found during the audit changed the outgoing side of a hypothetical trade. That is corrected. No unresolved critical or high-severity issue was demonstrated in the exercised scope. The release does not certify every live account, physical device, provider value or possible manager decision.

## Release record

- [Baseline](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.135) · {s['baseline']} · tree {s['baseline_tree']}
- [PR #{s['pr']}]({url}/pull/{s['pr']}) · validated candidate {s['candidate']}
- [Production merge]({url}/commit/{live['merge']}) · {live['merge']} · application tree {s['tree']}
- [Immutable release]({url}/releases/tag/v{s['version']}) · [Readiness](https://dtos.onrender.com/health/ready) · deployed {live['ready']['deployment']['deployed_at']}
- [Guarded preparation]({r('guarded-prepare-run')['action']}) and [guarded publication]({r('guarded-publish-run')['action']}) · publisher {r('publisher-branch-receipt')['commit']}
- [Acceptance archive]({download}/Customer-Experience.zip) · [Original failures]({download}/Prior-attempts.zip) · [Scout instructions]({download}/SCOUT_HANDOFF.md)

## Defects and response

| Severity | Before | Correction and evidence |
|---|---|---|
| Critical for planning | The signed-in redirect collapsed repeated query keys. A second move could erase the first. Sending two players could send only the second in the preview, and a blank optional field could erase the only selection. | The planner preserves the ordered move, give and get fields through authorization. Identity fields remain single-valued and scope-bound. Form replay confirms one-for-one, two-for-one, excess-field rejection, reload and Undo. No Sleeper transaction was sent. |
| High | The action list used the original roster, so simulated departures could be selected twice and reserve options could outlive their available slots. The headline could ignore planned arrivals. | Use the simulated roles, remaining capacity and spent assets. A 23/25 fixture plus one retained rookie shows 24/25 and one opening. Removing one player then returns the active count to 23. A separate 22/22 consolidation ends at 21/22. |
| High | A pick with a year field could disappear from the rookie menu when only season was read. | Use the applicable draft year, guard conflicting records and keep all eligible later picks available for trade modeling. |
| Medium | The class boundary was unclear. When only one side of a lineup comparison was supported the preview lost the known projection, including zero. | Identify the class on the form and show known points and affected counts separately. No total is invented. |
| Low | The closed native selector can abbreviate a long choice at 320px. Some optional screens have terse technical labels or extensive scroll depth. | Full names and counts wrap in reviewed result views. Record these residual usability limits for a future targeted pass. |

The changes touch the planner service and component, signed-in request handling, five new regression tests in one module, app metadata, roadmap, planner documentation, changelog and release notes. See candidate.patch and candidate-changed-paths.txt. There is no ranking, pricing, scoring or trade-qualification change.

## Acceptance matrix

| Part{matrix}| 14. Publication | PASS | Both exact-source validations, 13 hosted checks, publisher, merge, deployed tree, public smoke and verification of 23 downloaded attachments. |
| 15. Report and handoff | PASS | Independent instructions, evidence links, failure record and SHA-256 list below. |

## Workflow verification

Open registration remains available. Local disposable account creation, sign-in, recovery and sign-out succeeded. The old session was rejected and the old code could not be reused. A → B → A and a separate account C exercised Home, League, My Team, manager grades, Market, Trade Center and all four build and search pages, picks, the matchups hub and detail, transactions, player, Front Office, settings and commissioner. Other focused routes include public demos, account and Custom, reports, manager and franchise history, scenario planning, watch lists, drafting and the planner. The route inventory includes operation and API entries. It does not imply manual testing of every permutation.

Home review checks cover explicit start, acknowledgment, independent sessions, stale forms and rollover. Saved offers were inaccessible to a different account and league. The saved evaluation retained its date, terms and assessment after current data changed. The initial shared-host deferral was preserved. The isolated replay succeeded under the real memory limit. The two superseded hosted runs were cancelled after discovering the repeated-field problem. No validation from the earlier source was counted toward the final gates.

## Independent examples

For the controlled Burrow example, 480 + 475 + 211 = 776 + 390 = 1,166. The exact third was The tankers' 2028-R3-1. The independently enumerated starters change 43.00 → 58.10 and 64.10 → 44.05. Equal prices coexisted with a serious partner loss. The owner verdict remains separate from the difficult sell. No automatic Find or second Evaluate on Back. Recorded prices survived the 390px failed Balance and incomplete reevaluation. The archived one-for-one overpay, rejection, comparable proposals and concession controls are scoped to tested inputs.

{(BASE/'data-state-evidence.md').read_text()}

## Measurements and validation

The first values below are first observations in an isolated prepared fixture. The repeat is a later same-league entry or a subsequent request. Treat these as point measurements, not production service levels.

| Operation | First | Subsequent |
|---|---:|---:|
| Login | 204 ms | 174 ms |
| League activation HTTP | 27 ms | 14 ms |
| Home DOM ready | 218 ms | 142 ms |
| My Team | 138 ms | 113 ms |
| Market | 88 ms | 81 ms |
| Player Details | 143 ms | 95 ms |
| Transactions | 107 ms | 63 ms |
| Trade evaluation service | 78 ms | 35 and 38 ms |
| Trade For, 46 full evaluations per search, Win Now | 565 ms | 577 ms |
| Roster planner 390px | 307 ms | 244 ms |
| Saved comparison visible at 390px | 1,065 ms | 640 and 571 ms with changed assumptions |

Franchise history took 123–208 ms across four viewport runs. The retained-pick planner interaction took 168–296 ms with zero POSTs. The separate keyboard and touch planner removal journey took 401–541 ms. The 72-entry process sample started at 133,283,840 bytes and ended at its sampled high of 170,840,064. This sample does not establish long-run leakage or complete return to the starting size. The isolated customer probe peaked at 754,995,200 cgroup bytes. A pressure scenario in an actual 2 GiB container used synthetic padding and a 10,000-identity catalog. Admission correctly declined unsafe work. Cleanup released 220,188,672 raw bytes, maintained the FOIS reserve and allowed the subsequent retry. Reported restoration time was 1.36 s. No live Granite stress was applied. Identical frozen inputs were shared only after checksum verification to fit local temporary storage.

Both canonical suites ran 5,025 executions and passed ten gates each, with matching test identity and multiplicity. Zero skips in those suites. Local ran for {local['elapsed_seconds']:.1f} s and peaked at {local['kernel_peak']:,} bytes. Hosted ran for {host['elapsed_seconds']:.1f} s and peaked at {host['kernel_peak']:,} bytes. The cap was 2,147,483,648 bytes. Previous peaks were 1,741,512,704 and 1,887,105,024 respectively. Different runners and timing prevent causal performance claims.

Overlapping separate batches included 96 planner and prior-release tests, 116 data and recovery tests, 108 Trade tests, 126 feature-preservation tests, 10 isolation tests, four harness controls and 184 publisher controls. Product Browser ran 833 + 38 + 239. My Team ran 255, beginner navigation 183, public welcome 429 and historical timeline 281. Tooling ran 93 + 8 + 73 per OS. Windows skipped two POSIX signal tests that ran on Linux. Cross-version projections, resident refresh and all three Linux lifecycle jobs also passed. Counts are deliberately not summed as unique tests.

"""
for group in r('validation-runs')['runs']:
 body+=f"- [{group['name']}]({url}/actions/runs/{group['id']}) · "+', '.join(group['jobs'])+'\n'
body+=f"""
## Visual and production boundaries

The matched suite covered 18 families and 76 renders at 320, 375, 390 and 1280. All 68 unchanged images were checked against immutable baseline pixels. The eight differing images showed clock updates and a small focus-outline variation. Reviewed separate planner, transaction, data and evaluation screenshots, including 320×432, and 1440px evidence details. This was a rendered sample audit with focused crops and interaction checks, not a first-time user study.

During deployment, the readiness probe saw the prior build at 07:22:39 UTC, then four HTTP 502 responses at roughly 15-second intervals, then the correct build at 07:23:56. This is a sampled transition and does not establish the exact length of any interruption. Three additional probes after publication returned 200. Keep rollout interruptions under review. After deployment the readiness endpoint reported the expected commit, GitHub returned the matching tree, {files} served frontend assets matched the source, and all {len(public['checks'])} secondary HTTP checks passed. Welcome and three interactive disclosures, account links and overflow were checked with public Chromium at 320, 375, 390, 430 and 1280. The private planner route required authorization. A clean local main checkout started and stopped.

- BLOCKED · Signed-in owner inspection. Both configured inspection endpoints and the separate anonymous private-account probe returned 401. No live private account change, offer, real lineup edit, or Home review action.
- NOT TESTED · Physical iPhone Safari, embedded ChatGPT webview and real cross-device production synchronization.
- OPPORTUNITY · First obtain read-only named-league confirmation and separately run disposable device synchronization. Next repeat the short-phone journey in Safari. Then assess the most verbose advanced views and clearer tier and missing-price wording with first-time users.

## Immutable attachment checksums

The following SHA-256 values were matched against downloaded bytes. The checksum list itself is independently hashed.

"""
for item in sha['assets']:
 body+=f"- [{item['name']}]({download}/{item['name']}) · `{item['sha256']}`\n"
body+='\n'+(BASE/'SCOUT_TASK_DRAFT.md').read_text()
(BASE/'final-report.md').write_text(body)
