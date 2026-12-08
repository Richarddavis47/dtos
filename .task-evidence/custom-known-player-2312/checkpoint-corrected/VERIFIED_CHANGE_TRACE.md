# Saved player names and missing Market prices

Build 2311 saved exact asset IDs in the account, league and franchise ranking document. To render a missing-price row, My DTOS queried the prepared Market directory by that ID and then looked in the active league's filtered Sleeper player catalog. Sleeper preparation retains public names in the canonical identity store before applying the league's relevance filter. An exact public identity could survive there after both of the old lookups stopped finding the player. Trade consumed the same My DTOS issues and inherited the unresolved label and the combined identity/price explanation.

The correction uses exact Sleeper player IDs and consults the retained public identity if current player or roster metadata cannot name the asset. It rejects mismatched embedded IDs, including a price row with the wrong asset type. It does not match by name, add a player to Market, or infer a price. The scoped ranking document retains the same order, revision, method and protections. The fallback does not open a provider feed or historical price archive.

The audit's 36 entries describe that owner visit. The authorized browser connection was unavailable. The examples below use disposable authenticated accounts, controlled prices and fixture leagues using Superflex and 1-QB rules.

| Check | Build 2311 | Release candidate |
| --- | --- | --- |
| Exact saved Sleeper player survives in retained public metadata after Market and current catalog drop the row | “Player identity not confirmed” and a combined identity/price warning | Verified player name and position, the same saved rank and a missing-price explanation |
| Exact identity cannot be established because metadata refers to a different Sleeper ID | Could display the wrong name from a mismatched key | “Player identity not confirmed” and an independent missing-price explanation |
| Price payload names another asset type | Mismatched row could contribute a label | Verified Sleeper name remains; incompatible price stays withheld |
| Compatible quote returns with a supported zero | Available pricing | Supported zero and dependent pricing return without board edits |
| Trade → See missing prices → saved row → Back | Exact recovery link and saved draft | Same recovery path with the verified name. Draft, valuation mode, exact pick and protection remain intact |

Absolute Slot continues to withhold values whose slots depend on a missing quote. Relative Priced-Order uses compatible prices in the saved relative order. Existing compatible Neutral and Custom values and the meaning of an explicit zero are unchanged. Metadata, prices and private ranking intent do not substitute for one another.

## Prior validation and correction

Product Browser on the first candidate found a display regression at all four exact-pick widths. The attempted saved-rank heading overrode the existing “Unranked” Neutral pick label. The final candidate restores the original heading and relies on the existing exact saved-rank link and Custom row. No test expectations were weakened. The focused rerun includes the failed exact-pick test and the new named player regression.

The same original hosted run stopped Projection during Chromium setup and History before finishing. Checkout had consumed 9 minutes 48 seconds and 8 minutes 8 seconds of their ten-minute jobs respectively. The final workflow checks out the exact candidate and fetches only the same historical tag or commit each comparison uses. Test commands and time budgets remain the same. A separate shallow-fetch receipt verifies both prior source trees. The superseded local canonical was intentionally stopped with no OOM after the hosted product regression. Its original console, memory and test traces are retained separately.
