# Customer route acceptance

Candidate `ab7e2613f44d2739c84171c3d73c871248b6dd29`. Prepared fixtures in responsive Chromium.

| Journey | Status | Evidence covered |
| --- | --- | --- |
| Welcome and three read-only demos | Fixed and retested | Public entry, exact demo values, keyboard, touch, no JavaScript, no external data changes |
| Create Account, sign-in, recovery and Connect Sleeper | Fixed and retested | Real form routes with disposable accounts at 320, 390 and 1280 pixels. New connection and empty results |
| League picker and Account | Passed | Active league and franchise name, another league, correct return during preparation and private account scope |
| Home, My Team and playoff checklist | Fixed and retested | Confirmed action, conditional linked Superflex moves, a ready 1-QB lineup, pending opponent, roster navigation and return |
| Matchups, selected week, standings and player return | Fixed and retested | Week navigation, long team names, actual and projected points, dated source evidence, historical fixtures and bounded requests |
| Build, Evaluate, Recommended, Trade For, Shop and Comparison | Fixed and retested | Neutral and Custom, both teams’ impact, retained original package, exact assets and protections, explicit preview and Back |
| Trade shortlist | Fixed and retested | Save, reopen a dated evaluation, remove on phone, separate franchise/account and read-only comparison |
| Market, trend evidence, player and pick details | Fixed and retested | Stored prices, distinct-time movement, exact drafted pick, missing and incompatible values, no price inferred |
| My DTOS and Trade price recovery | Fixed and retested | Saved position, exact Sleeper identity after cache restore, compatible zero, missing price, another account and league, Back |
| Draft Capital and the My Team Picks view | Fixed and retested | Exact year/round/origin identities, known franchise labels, retained ownership, no raw displayed pick ID |
| Transactions, completed trade and Season or Franchise History | Fixed and retested | Completed and pending, empty and unqueried, date cutoff, package gaps, pre-trade eligible asset values and Back |
| Settings and Sync Status | Fixed and retested | Prepared league sources, deferrals and failures, switching account-scoped state, no implicit refresh on status read |
| Front Office, Manager Grades, Manager Profile, Commissioner, Analysis and Calibration | Fixed and retested | Grade dates and retention, source limits, missing and zero evidence, plain source names, keyboard-expanded details |
| Weekly report | Passed | Supported score, period status, links and next action with existing fixture |
| Signed-in Day Traders | Blocked | The authorized owner inspection returned HTTP 401. The owner’s private roster and quotes could not be checked. |
| Physical iPhone Safari | Open | Browser viewport and touch emulation were available. No physical device session was available. |

Responsive checks cover the listed fixture states. A fixture date or player price is not a statement about the live league.
