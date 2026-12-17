# First complete local canonical attempt

Local canonical validation on commit `0effbf5909ed6e14a96c87c6c41bb82030b238be` and application tree `f7d6459aa93f7d86c56967a1687d8a5837108171` failed one required timing assertion. The lightweight request measured 117.99 ms against the 100 ms limit. The test still confirmed that Team HQ was running separately until the lightweight request completed. Review confirmed the lightweight route under test is a stub and the candidate’s Team HQ changes occur after its worker returns. The CPU sample measures quota throttling across the run.

The unchanged scheduling test passed all sixteen focused replays under the same 2 GiB and two-CPU limits. A separate exact-source local canonical retry is underway. The original failure remains part of the evidence. The guarded release requires completed passing local canonical validation.

- [Hosted validation and checksums](https://github.com/Richarddavis47/dtos/tree/6d4294e568b2634dcb7a5c864f06fbdb0207c537/.task-evidence/customer-experience-2346/hosted-validated-0effbf59)
- [Exact PR checks](https://github.com/Richarddavis47/dtos/pull/435/checks)
