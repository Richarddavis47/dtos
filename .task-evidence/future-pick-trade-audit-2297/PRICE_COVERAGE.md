# Pick price coverage at the audit capture

| Provider and reference | Class | Coverage |
| --- | --- | --- |
| FantasyCalc 12-team Superflex PPR, canonical reference | 2027 | Rounds 1–4 each have Early, Mid, Late and generic quotes. |
| FantasyCalc 12-team Superflex PPR, canonical reference | 2028 and 2029 | Rounds 1–4 each have a generic quote. Coverage for tier-specific and exact-slot prices is absent. |
| FantasyCalc 12-team 1-QB PPR, comparison | 2027–2029 | Same types of coverage with distinct native prices. DTOS's configured single benchmark is Superflex PPR. |
| DynastyProcess 1-QB and 2-QB source columns | 2026 | Exact slots 1–12, rounds 1–5. This is the earlier class. |
| DynastyProcess 1-QB and 2-QB source columns | 2027 | Rounds 1–5 have generic and tier quotes. |
| DynastyProcess 1-QB and 2-QB source columns | 2028 | Rounds 1–5 have generic quotes. |
| DynastyProcess | 2029 | No quote rows found. |

The DynastyProcess snapshot reports November 27, 2026. Its observations were outside the 48-hour pick-price freshness window at the December 2 replay. The separate raw formats and all exact supported round and tier rows are indexed in `public-price-coverage.json`. FantasyCalc did not provide a source-update timestamp in its pick rows. The replay preserves capture time and the provider's comparison scale.

A standings estimate, a native draft assignment and a Market quote each have their own evidence. The report shows a generic fallback when the selected exact slot or tier lacks a compatible quote. A source update can change price without changing the standings estimate.

[FantasyCalc Superflex benchmark](https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1) · [FantasyCalc 1-QB comparison](https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=1&numTeams=12&ppr=1) · [DynastyProcess source](https://github.com/dynastyprocess/data/blob/master/files/values.csv)
