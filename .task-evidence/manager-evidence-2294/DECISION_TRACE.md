# Decision trace for Home, Manager Grades and source status

The candidate is `8dd9bb5aa2e068c82c22fac204c597b2856f1516`, tree `0a7d8419ab4d91f9fc2776d5b2f114bdebd53ec4`. Production before the change was v1.22.78 / build 2293 at `a2ef091d98e725ee96d1b4c964790737ac4ec542`. The starting review cross-checked the existing Home and Account inventories and Front Office decision audit.

## Home

The authenticated Home endpoint in `routes/trades.py` starts from an admitted, selected-league publication. The read compares the published Sleeper projection snapshot, Market identity, team strength, manager grade revision and league source generations before serving prepared evidence. Its existing guard can return HTTP 409 when one of those changes during the read. The prior client displayed the same failed-brief state for this response and for a server failure. The client now represents a changing publication separately and clears obsolete content. The underlying urgent-versus-conditional order remains in the prepared selector. A successful read with no actionable finding, a read with inadequate evidence, and an actual failed brief remain distinguishable.

## Manager Grades

The HTML Manager Profile reads independently saved grades before requesting compact earlier snapshots. The saved current grade can still be read when the checked historical decoder rejects an invalid delta. On 2293 the timeline exception ended the whole page. The candidate confines that failure to the affected history. It retains the current grade's provenance and the RETAINED / NOT REVALIDATED label, leaves invalid historical rows and counts withheld, and changes no database bytes. Historical decisions can only use evidence available for their decision time. Later measured results remain a distinct FOIS input. The complete-history API's rejection remains under test.

## Settings

The earlier settings table used the process-wide registry even though the route already resolved the selected league's prepared data. It could miss a checked-empty period visible in native coverage and could print provider exception details. The revised table consumes the bounded prepared transaction metadata and validates the actual list shape, following the existing current-season acquisition contract. It also uses the prepared DynastyProcess and FantasyCalc outcomes, preserving zero counts and valid retained values after a failed refresh. A missing or conflicting list cannot establish zero. There is no new provider request or forecast computation.

The two native Week 9 reads give configuration and source coverage observations for Day Traders and Arkham. The controlled replays establish the before-and-after application behavior, and the two classes of evidence are recorded separately. The second account belongs to a disposable local fixture. No signed-in live app data or physical iPhone Safari result is included.
