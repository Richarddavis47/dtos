# Same-source local retry basis

The exact candidate's full local attempt ran 4,744 tests and reported one failure. The synthetic Home endpoint in TradeRequestSchedulingTests took 296.611 ms versus its unchanged 100 ms bound. Both requests returned HTTP 200. The logged Home completion came before the Trade Builder request completed, and asyncio recorded the Home task turn as 0.308 seconds. The scheduler test does not call the modified Home brief endpoint. Neither the tested Home stub nor the Trade Builder route changed.

The failure sample around that time showed about 594 MB in the container once the preceding browser workers exited and no memory-admission or OOM event. The test batch did not record a Python collection trace at the original failure, so CPU scheduling, interpreter collection and cold request setup cannot be individually proven as its cause.

Matched 2 GiB probes kept all assertions and exercised preceding Trade browser/eligibility tests, then repeated the specific test. All 8 requests passed on both sources. Baseline measured 8.03–18.23 ms and candidate 7.57–9.79 ms. These are focused controls. The full gate is retried on the same tree with unchanged assertions, cap, test order, and admission settings. The first full result remains failed.
