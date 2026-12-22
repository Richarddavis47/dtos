# DTOS Phase 8A design reference and evidence

This archive preserves the original Phase 8A investigation and the Phase 8A.1 reconciliation. The application baseline is **v1.22.145, build 2360**, commit **1e1a1862e0d35551df16eccabd0028a27df8325f**. The numbered compact mockups are the owner's preferred design direction. Use the written corrections and source contracts when interpreting them.

## Find a reference

| What you need | Where to open it |
|---|---|
| Full Phase 8A investigation | [Report](phase-8a/REPORT.md) · [Evidence method](phase-8a/METHOD.md) · [Fixture and acceptance plan](phase-8a/CHECKS.md) |
| Design standards, corrections and all 13 full-resolution mockups | [Design index](phase-8a/docs/design/phase-8a/README.md) · [Screen specifications](phase-8a/docs/design/phase-8a/SCREENS.md) · [Owner corrections](phase-8a/docs/design/phase-8a/archive/README.md) |
| Page-by-page transformation plan | [48 page and fragment plans](phase-8a/docs/design/phase-8a/PAGES.md) · [13 design decisions](phase-8a/docs/design/phase-8a/DECISIONS.md) |
| Evidence and preservation | [Reconciled 936 field rows](phase-8a.1/preservation-inventory.csv) · [Reconciled 1,052 state rows](phase-8a.1/state-coverage.csv) · [54 verified claims](phase-8a.1/verified-claims.csv) · [Counting and limits](phase-8a.1/RECONCILIATION.md) |
| Owner review | [Downloadable PDF](output/pdf/DTOS-Phase-8A-Owner-Review.pdf) · [Original visual comparisons](phase-8a/OWNER.html) · [Baseline gallery](phase-8a/GALLERY.html) · [461 PNGs](phase-8a/before) |
| Pending decisions | [Outstanding decisions](phase-8a.1/DECISIONS.md) · [Player comparison](phase-8a.1/PLAYER-COMPARISON.md) · [Custom Rankings](phase-8a.1/CUSTOM-RANKINGS.md) |
| Intelligence dependencies and integration | [7B and later releases](phase-8a.1/INTELLIGENCE-DEPENDENCIES.md) · [Integration plan](phase-8a.1/INTEGRATION.md) · [Review-only AGENTS patch](phase-8a/AGENTS.patch) |
| Independent review | [Copy-and-paste Scout prompt](phase-8a.1/SCOUT-PROMPT.txt) · [Original Scout handoff](phase-8a/SCOUT.md) |
| Scope and initial instructions | [Final assessment](phase-8a.1/ASSESSMENT.md) · [GitHub retrieval receipt](VERIFICATION.md) · [Original package](original-package/START-HERE.md) · [Checksums](SHA256SUMS) |

## Recover the entire archive

Clone only the dedicated documentation branch. The application repository and this archive have separate histories.

```bash
git clone --depth 1 --single-branch --branch docs/phase-8a-preservation https://github.com/Richarddavis47/dtos.git dtos-design-evidence
cd dtos-design-evidence
git rev-parse HEAD
sha256sum --quiet -c SHA256SUMS
(cd phase-8a && sha256sum --quiet -c SHA256SUMS)
(cd original-package && sha256sum --quiet -c SHA256SUMS)
```

From the fresh checkout, open the gallery HTML and owner HTML with a local browser. They use relative image paths. The PDF opens directly and embeds its representative pairs. The unscaled originals and complete baseline set are separate PNGs. On GitHub, use Download raw file for the PDF. The root checksum manifest lists the archive paths relative to this index. The two original manifests verify the preserved investigation and original input independently.

The original package and Phase 8A directory retain their contents as received, including the earlier proposal and recorded evidence gaps. The Phase 8A.1 directory records the follow-up decisions and clarifications. Confirm any future application checkout is on the intended source before applying a proposal.
