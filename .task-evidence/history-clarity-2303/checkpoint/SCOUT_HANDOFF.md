# Build 2303 · prepared history and price evidence

Baseline v1.22.87 / build 2302, main and Render commit cd869bc1f78779a3e54502aea72c02b26dc1f5f0. Candidate v1.22.88 / build 2303.

| Surface | Before | After |
| --- | --- | --- |
| History index | Historical player-week import progress could label an active archive as pending. | Each season card reads the same prepared archive sections for its status, standings week, recorded matchups and transactions. Import-job details remain separate. |
| Completed trade | An unconditional partial-coverage paragraph followed the individual quote count. | Count eligible individual prices separately. The comparison can be withheld because of missing quotes, incompatible quote basis, unsettled consideration or dated estimates without confirmed package freshness. Comparable exact retained quotes can show their recorded package sums, with the underlying Market and grading limitations preserved. |
| Home | The edge referred to current prices but omitted that basis in the headline. Source-clock qualifications could appear as generic copy alongside the edge. | The edge explicitly refers to the current Market snapshot. The link opens the original trade for available pre-trade evidence. Individual source qualifications remain under Source & pricing. |

The authenticated Day Traders example and its 60 matchup / 279 transaction counts are audit observations supplied by the requester. The reproducible active-season fixture uses retained standings inputs with sparse weeks. Completed-trade checks use a retained Day Traders transaction and disposable prices, including a 54-day quote beside one-hour quotes, a genuinely partial package and an exact comparable package. The exact signed-in audit quote set was unavailable, so the report does not infer the 54-day age was a hard rejection threshold. Package eligibility still depends on the recorded reason and does not treat old prices as missing individual quotes. Home’s current publication timestamp is independent of historical quote observation times.

Scout route: Home → Original trade → Back; expand Source & pricing to compare current-basis metadata with the completed trade's Prices, dates and limitations. In History open the active season and compare the standings week and counts. Repeat in a second league. Fixture browser widths are separate from signed-in acceptance and physical iPhone Safari.

Candidate commit 613bca304a32759c818d7933404240b7a9737fb9 and tree a9025ed3186b5a4d90ea351d83a5e52213ed652f.
