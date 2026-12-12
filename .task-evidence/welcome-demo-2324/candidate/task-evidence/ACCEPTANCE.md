# My DTOS mobile launch acceptance

1. Open Welcome on an iPhone. Expand Team, Trade and Your values, then open the supporting disclosures. Both teams’ Trade projection and benefit lines use “best starting lineup under your league rules.”
2. With a disposable board in a signed-in session, open My DTOS and choose Custom DTOS. Use See missing prices and jump to the named saved rank. Confirm focus reaches that exact row.
3. Review and confirm removal of the final unpriced asset. Check that the success message and supported personal prices appear. Confirm the page stays within the viewport, the league picker and pricing tabs are reachable, and search, Position, Previous, Next and row controls remain usable.
4. Compare the saved order before and after the edit. Only the confirmed removal changes membership. Check that the price returns through recalculation without treating the edit as a new Market quote. If eligible later, Restart Rankings adds the player back by rebuilding the order and tiers.

## Evidence limits

- The owner recording supplied the baseline iPhone behavior. The candidate used disposable authenticated fixtures in Chromium at 320px, 375px, 390px and 1280px. Chromium reproduced cramped controls. It did not reproduce whole-page panning after removal in that fixture. Physical iPhone Safari and iPhone in-app candidate checks are open.
- The private audit reconciled exact IDs against approved current feeds. No private recording, rankings, names or IDs are included here. Current source checks do not establish the exact provider snapshot from the recording. Authorized production inspection returned HTTP 401. Signed-in live rankings acceptance is open.

The identical fixture passed the normal and confirmed-removal flows at 320px, 390px and 1280px with page widths equal to the viewport and all listed controls within the viewport horizontally. The narrow Position control now shows “All” in full. The edited example prices returned through recalculation. The exact-rank and Trade Back regression passed. The original caption still appeared in two live Welcome benefit paragraphs on build 2323.
