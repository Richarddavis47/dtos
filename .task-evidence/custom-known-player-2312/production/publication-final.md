# DTOS Saved player names on Render

DTOS v1.22.97 / build 2312 is ready on Render. Production commit `8090ff950940c98a5de4f4da9abaa84e227975b4` has validated tree `8f3ac5fb40f5eecfd3c2338dd703f87f160cd6f5`, exactly matching PR candidate `4bec1830980ed0119352e864305a62836cc1bcb3`. Render reports deployment time 2026-12-09T01:38:14.293856+00:00.

- [Immutable GitHub release and 23 evidence assets](https://github.com/Richarddavis47/dtos/releases/tag/v1.22.97)
- [Guarded preparation](https://github.com/Richarddavis47/dtos/actions/runs/48205640222) and [guarded publication](https://github.com/Richarddavis47/dtos/actions/runs/48206407650)
- [Original local console parts and hosted check records](https://github.com/Richarddavis47/dtos/tree/17f775ca9bd5286c3acefd632247d0889d78665d/.task-evidence/custom-known-player-2312/final)
- [Matched before-and-after images and original focused console](https://github.com/Richarddavis47/dtos/tree/3f7f80c6930c734a44f0ff1398241199d0a7a462/.task-evidence/custom-known-player-2312/checkpoint-corrected)
- [Public Render readiness](https://dtos.onrender.com/health/ready)

4,764 local tests and the ten canonical gates passed under 2 GiB. All 13 exact-source hosted checks passed, including 1,104 Product Browser tests. The signed-out smoke confirmed public health, Welcome and sign-in. It also confirmed that the two private reads require authentication.

The screenshots and decision traces use controlled Chromium fixtures for both league formats. The audit count of 36 comes from the owner visit. An authenticated owner browser session was unavailable, and physical iPhone Safari remains unverified.
