# First-use copy and phone layout

| Surface | Build 2305 | Build 2306 candidate |
| --- | --- | --- |
| Welcome | Registration link below the three demos | An account action beside the primary demo entrance, with 44px minimum tap height |
| Account and leagues | Generic account setup and a second account system to understand | Explain the DTOS login, identify the profile username to enter, and tell managers what the Active league label means |
| Trade | Terms including legal-lineup production and usable cover | Projected points from the best lineup, backup options, and plain goal explanations. The original stored decision still drives the view |
| Market | Missing comparison or numerical zero | A missing or incompatible earlier price has a reason. A verified zero says Price unchanged and retains the numerical comparison |
| Manager grades | Retained status with timestamp behind evidence controls | Last calculated grade and recorded date. RETAINED / NOT REVALIDATED remains visible on the grade |
| My Team and Matchups | Superflex name in an actionable fallback | Explain eligible starting positions when a fallback includes that slot |
| History | Generic weekly evidence message | Say when no completed matchup scores are saved for that season |

The first focused attempt found the new Welcome link was shorter than the 44px tap-target contract, and one Trade fixture still exposed the old backup wording. The final candidate uses a standard Welcome action and translates the prepared Trade warning at render time. The original failed attempt is preserved separately.

Both production readiness and main initially reported build 2305 at 5dde3fc2c9a1624ff369ce8a291dbef0b6c31853. Responsive fixtures exercise the real rendered routes with disposable accounts. The production account endpoint returned 401 without an owner session. Physical iPhone Safari was unavailable.
