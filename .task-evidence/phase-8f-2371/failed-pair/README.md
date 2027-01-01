# Original failed validation pair for PR 461

The two GitHub ZIPs are preserved byte for byte in the order shown in failed-pair.json. These are the results of a previous source. Neither run is admissible as a successful result. Verify every part first. Use a fresh download directory, join in order and verify the two originals after decompression.

```sh
sha256sum -c SHA256SUMS
cat failed-pair.zst.part* | zstd --long=28 -dc > pair.bin
head -c 104223897 pair.bin > original-first.zip
tail -c 104236693 pair.bin > independent-first.zip
sha256sum -c original.sha256
```

The first archive is exactly 104223897 bytes and the second exactly 104236693 bytes. Release evidence is retained separately. This is a lossless backup of original execution evidence under the prior-attempts requirement.
