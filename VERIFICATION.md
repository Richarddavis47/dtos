# GitHub evidence retrieval

The exact initial evidence commit is **fc04c231e726b6b4086f83f44bcf00aa3cb31fa1** with tree **37ae32ad67c11ec329a22d9578f538d023acf8f1**. This follow-up records its independent retrieval and adds the Phase 7B implementation candidate observed during verification. The branch tip carries the latest documentation. All files inside phase-8a/ and original-package/ remain byte-identical to that archive.

| Check | Verified result |
|---|---|
| GitHub publication | Created refs/heads/docs/phase-8a-preservation by an explicit push to that ref. Independent history contains the original inputs, audit, evidence and follow-up documentation. |
| Fresh remote retrieval | Shallow single-branch clone from GitHub returned fc04c231e726b6b4086f83f44bcf00aa3cb31fa1 and the expected tree. Git readback used a new checkout and no credential helper. |
| File verification | Root manifest included all 559 payload files at the archive commit. Both nested manifests independently passed. The run found 2,012 valid local link occurrences, 13 byte-identical original PNGs and 461 baseline PNGs with their indexed dimensions. |
| PDF verification | The exact commit's raw download matched the local PDF byte for byte. SHA-256 cfccdfcb5f09c828bcf9d1613a702d6f2f79af583835b22312537c9cb3b81df2. Nine pages, 2,598,787 bytes, 16 image links and nine bookmarks. |
| Evidence classification | All 936 and 1,052 original field/state rows reproduced exactly in old columns. Verified 54 narrow claims across 41 fields. |
| Application baseline | The archive contains no application or workflow paths. Original application instructions remain in the application repository. Main stayed at 1e1a1862e0d35551df16eccabd0028a27df8325f. Phase 7B's own feature and validation refs advanced during readback and were inspected by object ID. |

## GitHub entry points

- [Archive branch and latest reference index](https://github.com/Richarddavis47/dtos/tree/docs/phase-8a-preservation)
- [Exact archived investigation](https://github.com/Richarddavis47/dtos/blob/fc04c231e726b6b4086f83f44bcf00aa3cb31fa1/phase-8a/REPORT.md)
- [Full-resolution design reference index](https://github.com/Richarddavis47/dtos/blob/fc04c231e726b6b4086f83f44bcf00aa3cb31fa1/phase-8a/docs/design/phase-8a/README.md)
- [Reconciled preservation inventory](https://github.com/Richarddavis47/dtos/blob/fc04c231e726b6b4086f83f44bcf00aa3cb31fa1/phase-8a.1/preservation-inventory.csv)
- [Owner PDF download](https://raw.githubusercontent.com/Richarddavis47/dtos/fc04c231e726b6b4086f83f44bcf00aa3cb31fa1/output/pdf/DTOS-Phase-8A-Owner-Review.pdf)
- [Outstanding decisions](phase-8a.1/DECISIONS.md)
- [Independent Scout handoff and prompt](phase-8a.1/SCOUT-PROMPT.txt)
- [Current manifest](SHA256SUMS) and [assessment](phase-8a.1/ASSESSMENT.md)

For a pinned recovery of the initial archive, fetch the archive commit by ID or download its GitHub source ZIP and run the manifest check from its extracted root. The branch recovery in the [index](README.md) includes this readback receipt and the supplemental 7B findings.
