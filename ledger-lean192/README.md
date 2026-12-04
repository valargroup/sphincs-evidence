# leanSPHINCS at 192 bits on the Ledger

How long does leanSPHINCS take to sign on a physical Ledger Nano S Plus when adapted to 192-bit (24-byte) hash values? Measured 2026-11-29. This is the "median 51.70 s with 13,908-byte signatures" in the Bonsai ZIP draft's comparison with leanSPHINCS.

## Summary

Copied from `h26-thumb2-1.log`, the run's own output.

| Measurement | Value |
|---|---:|
| Signature | 13,908 bytes |
| Key setup | 51.86 s |
| Signing, median of 3 | 51.70 s |
| Signing, fastest / slowest | 44.45 / 54.83 s |
| USB read of the signature | 521–538 ms, not included in signing |

Every signature verified against the device's public key and matched the host's.

## Limits

- Three signatures, one key, one device. There is no p90.
- The log names the configuration only as `h26` with the Thumb-2 SHA-256 backend. The ZIP draft describes it as leanSPHINCS's fastest 192-bit layout that clears a 2^28 lifetime; the log itself does not record the lifetime criterion.
- The run script read the app from a local checkout that no longer exists. The closest pinned source is valargroup/ledger-pq-bench, branch `roman/mac/codex/lean192-layered-bench`, commit `d42e8e96a` ("Benchmark the optimized layered lean192 signer on Ledger"), pushed about 80 minutes after the log was written. ledger-pq-bench is private.

## Files

- `h26-thumb2-1.log`: the console output of the run, as written.
