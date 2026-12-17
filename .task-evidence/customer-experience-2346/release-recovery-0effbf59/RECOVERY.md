# DTOS build 2346 release recovery on the current source

Build 2346 remains in PR #435 at commit `0effbf5909ed6e14a96c87c6c41bb82030b238be` and tree `f7d6459aa93f7d86c56967a1687d8a5837108171`. All thirteen hosted jobs passed. The first complete local run failed the unchanged 100 ms scheduling check at 117.99 ms and its originals are preserved. The same check passed sixteen focused repetitions under the original resource limits. A full same-source local canonical rerun is active.

The initial shell GitHub credential later returned HTTP 401. The workspace’s managed HTTPS proxy supplied an active identity with the expected account. Authenticated API reads and a dry Git push confirmed access. The task-local client in this evidence uses GitHub’s documented draft, API and workflow dispatch endpoints through that existing connection. Run the guarded release scripts with the stale shell credential omitted and the task-local client on their PATH. The publisher’s source checks, guarded Actions jobs and immutable attachment checks stay in place.

- [Candidate and Scout task](https://github.com/Richarddavis47/dtos/tree/04f114472bde60a2269b8ac77dc30d7bcb9e52ab/.task-evidence/customer-experience-2346/final-candidate-0effbf59)
- [Hosted proof and original Product Browser console](https://github.com/Richarddavis47/dtos/tree/6d4294e568b2634dcb7a5c864f06fbdb0207c537/.task-evidence/customer-experience-2346/hosted-validated-0effbf59)
- [Failed local test, full console and isolated replay](https://github.com/Richarddavis47/dtos/tree/a67ceba9f9c4822eb968c0da3628036c2ace5ec1/.task-evidence/customer-experience-2346/local-timing-attempt-1-0effbf59)
- [Current PR and required checks](https://github.com/Richarddavis47/dtos/pull/435/checks)
