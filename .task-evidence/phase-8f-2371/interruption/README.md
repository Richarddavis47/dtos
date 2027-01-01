# Incomplete browser evidence

The job hit its 45-minute limit after checkout consumed 24 minutes 26 seconds. The attempt has no passing result. Only the cancelled job was retried. The six completed siblings retain their original timings. Recover the original partial ZIP in this directory with the following commands.

```sh
sha256sum -c SHA256SUMS
cat browser.part* > browser-timeout.zip
sha256sum -c original.sha256
```
