# Original failed validation pair for PR 461

The two GitHub ZIPs are preserved byte for byte in the order shown in failed-pair.json. These are the results of a previous source. Neither run is admissible as a successful result. Verify every part first. Use a fresh download directory, join in order and verify the two originals after decompression.

```sh
sha256sum -c SHA256SUMS
cat failed-pair.zst.part* | zstd --long=28 -dc > pair.bin
head -c 104413945 pair.bin > original-d4f6.zip
tail -c 104682983 pair.bin > independent-d4f6.zip
sha256sum -c original.sha256
```

The first archive is exactly 104413945 bytes and the second exactly 104682983 bytes. Release evidence is retained separately. This is a lossless backup of original execution evidence under the prior-attempts requirement.
