# Reproduce the Phase 6D comparisons

Use a disposable copy. Install Python 3, SciPy and NumPy. Run from this directory.

```
sha256sum -c SHA256SUMS --quiet
python compare.py
python holdout.py
python capacity.py
OPENBLAS_NUM_THREADS=1 python check-lineups.py
sha256sum -c SHA256SUMS --quiet
```

The scripts read recorded observations entirely offline. They verify matched IDs, search specifications, counts, asset sides, evaluation records, provider calls, normalized visible sets, capacity and optimal points. The independent optimizer uses maximum-weight bipartite matching, separate from DTOS. Tied optimal assignments may identify different equivalent entrants on another solver version. The test checks totals. The CSV also records the actual DTOS starters used for absence checks.

The full application replay requires compatible external inputs. Raw provider databases and personal sessions are omitted. The compact inputs, versioned method scripts, original timestamps, versioned source history and input digests document the experiment. Never run method scripts against production. The archive named archive.jsonl.gz is the original 2356 investigation. Before and after are a new pair. They use the same settings, ownership and dates within the pair. The numerical difference between the archive and the new baseline is not a product effect.

## Reading the files

* Format index 0 is Day Traders, 1 Granite Gridiron, 2 Arkham Asylum and 3 Dynasty Best Ball. Franchise numbers are local to the league. Picks encode year, round and original franchise. A number after the round is not the slot.
* Each evaluation occurrence counts once per search. The short package key hashes league index, oriented clubs and sorted exact IDs. It is not an evaluation identifier, strategy or evidence timestamp. Do not merge separate search decisions solely by that key.
* all-56.csv uses old for build 2356 and new for 2357 on matched data. archive_2356 refers to the earlier capture. prior_2355 and older columns are historical context. visible.csv expands qualified variants. order.json preserves exact differences in presentation. changed.csv lists assessment changes, not display order. Exploratory results are separate.
* Results with a capacity shortfall alone enter the capacity CSV files. Active out excludes players originally in reserves. Incoming players need active space, and future picks use none. A same-partner other_shape shares at least one asset in each direction and has no identified capacity block. That is not proof of a successful repair. IR options and the partial flag refer only to the new capture. The archive's B and F tags test today's observed roles against historical shapes. They do not assert historical eligibility.
* B denotes a conditional reserve path with unresolved evidence or no further trial. D denotes a cleared capacity block with a remaining negative strategic or partner decision. F denotes a shape to avoid without another proven solution. No automatic cut is priced at zero. Only fresh Win Now packages with a supported IR path received full revised decisions. Each trial uses one deterministic move set. A legal IR slot does not guarantee an overall endorsement.
* Inputs include the original 3,518 distinct reference assessments. reference.csv matches them to the main Win Now ledgers. Scope includes holdouts that are outside the main search population. blind.csv records the separate four held-out searches. The ten references and four additional named deals are reevaluated separately from discovery in review.csv. lineups.csv records each side before and after. The JSON field maps absent starters to conditional point change and the entrant. A null result means no full supported assignment.
* The benchmark's memory and latency are local observations. The browser studies replay generated responses through browser routes. The hosted and capped local gates independently exercise application execution. No projection request, waiver claim, transaction, manager intent or live trade is implied by a simulation.
