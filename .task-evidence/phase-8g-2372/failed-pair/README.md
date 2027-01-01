# Initial account-label failure · PR 462

Preserved original hosted job archives for the rejected application source. Both archives belong to the former candidate only. The corrected application requires two separate green runs. Reassemble in an empty directory and verify both digests before inspecting the original logs.

```sh
sha256sum -c SHA256SUMS
cat independent-failed.zip.part* > independent-failed.zip
cat original-failed.zip.part* > original-failed.zip
sha256sum -c original.sha256
```
