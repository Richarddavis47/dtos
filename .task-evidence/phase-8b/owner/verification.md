# Recheck the handoff

Use the pinned source [32deaef](https://github.com/Richarddavis47/dtos/tree/32deaef1e1f80371f0b5681e5f6b248ee6e90642/phase-8b) with the same baseline as the report. The evidence commit has that source as its parent. Run these commands from a checkout of the evidence commit with the existing DTOS environment. Use a temporary output directory outside the checkout.

```sh
git rev-parse HEAD^
git diff --name-only 1e35cd76176bbe3781e00a741c2252ea4b6e4af5 HEAD
(cd .task-evidence/phase-8b/owner && sha256sum -c SHA256SUMS)
python phase-8b/build.py /tmp/8b-offline.html
cmp /tmp/8b-offline.html .task-evidence/phase-8b/owner/DTOS.html
python phase-8b/qa/accept.py /tmp/8b-offline-check
```

For private authenticated reproduction add --portraits to the QA command. Use --result-only to exercise only the column-spacing correction, deadline and restoration. The repository regression IDs and limits are in scoped.txt. Use the repository’s isolated validation runtime. The host's pressure refusal and the successful isolated rerun are separate evidence. Existing application regressions target unchanged application files. No live service is needed for this check.

The supplemental sizing.py reads the adjacent offline document using a browser test origin. Run a copy beside the HTML in a temporary folder to avoid updating evidence. The archive mapping retains historical paths as keys relative to the original design archive. In visual-acceptance.csv the previous shots originate in the 7G disposable acceptance workspace. Each input image is identified by hash and shown in the comparison sheet. The annotated comparisons reproduce the visible viewport. They do not include the entire raw 7G workspace.

The three ZIPs are independent. Each CHECKSUMS.txt is relative to that ZIP's root. SHA256SUMS in the evidence directory covers the files, including those ZIPs. The PDF is a separate download.
