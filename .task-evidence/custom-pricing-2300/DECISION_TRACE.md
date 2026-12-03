# Custom Rankings pricing coverage

The source baseline is DTOS v1.22.84/build 2299. The Day Traders audit reported 226 Absolute Slot values and 625 Relative Priced-Order values. The exact owner board and publication were unavailable for replay. The reduced disposable board has 42 saved assets with 41 distinct supported quotes, one withdrawn quote, and a fixed order.

Absolute Slot retains all 42 slots. A missing quote can move the quote occupying a given slot. The evaluator compares the descending quote list with the missing input at the low and high supported bounds, then emits a price only when the endpoints agree. This monotone bound preserves invariant slots, including supported zeroes. Relative Priced-Order uses the same saved order and compatible quotes to price the 41 assets with quotes. The unquoted asset retains its saved position. Neither preview changes the saved method or price inputs.

| Scenario | Fixture evidence | Released result | Corrected result | Remaining gap |
|---|---|---|---|---|
| Josh Allen | Saved rank 1, Neutral 990 | Absolute price withheld. Slot explanation inside Edit. | Neutral 990 and the slot dependency visible on the row. Relative preview 990. | Absolute rank 1 could receive a quote from 990 to 1,000. |
| Bijan Robinson | Saved rank 3, Neutral 970 | Absolute price withheld. Slot explanation inside Edit. | Neutral 970 and the slot dependency visible on the row. Relative preview 970. | Absolute rank 3 could receive a quote from 960 to 970. |
| Method comparison | Same 42-asset order and quote snapshot | When previewing Absolute Slot, showed one unpriced asset even though it could price zero. It counted missing Market inputs. | Absolute 0 priced, 42 unpriced, of which 41 depend on the missing quote. Relative 41 priced, one unpriced. | Compatible current quote for fixture player 2. |
| Transferred future pick | Prepared 2028 original-franchise identity, new holder, Mid estimated from 2026 standings, provider generic round quote | Tier and generic quote shown separately. | Same tier, original franchise, current holder and Neutral quote. Trade continues to use the supported Custom value from the chosen curve. | No compatible tier-specific quote for this fixture. |
| Partially priced Trade | Same published evidence for Trade and My DTOS | Build and Evaluate gave a general Personal pricing warning. | Both name the affected asset and separate its missing own quote or unresolved slot from an unranked asset. | Custom evaluation for a package requires supported values for all its exact assets. |

The counts depend on the saved cohort, compatible quote coverage and price ties. Existing large-cohort replay verifies 12 Absolute and 589 Relative prices on a different 628-asset board. It cannot reconstruct the historic Day Traders counts. No provider price, price bound, pick-resolution rule, recommendation threshold or stored evaluation schema changed.
