# The proposed 16×9 layout on the Ledger

How long does the proposed layout (16 FORS trees of height 9, layers 9, 6, 7, 7, Winternitz width 8, 8 grinding bits, 8,136-byte signatures) take to set up and sign on a physical Ledger Nano S Plus? One run on 2026-12-01, 30 messages.

## Summary

| Measure | Result | Source |
|---|--:|---|
| Key setup | 21.14 s | `setup-seconds.txt` |
| Signing, mean | 19.08 s | `timings.csv`, `sign_s` |
| Signing, median | 19.10 s | same |
| Signing, nearest-rank 90th percentile (27th of 30) | 19.68 s | same |
| Signature size | 8,136 B | `vectors/*.sig` |

Computed by `summarize.py` into `summary.txt`. The signing timer covers the device exchanges and the host's work through the last readback, before verification. The host verified every signature, starting from a fresh host-side cache (`cache.sqlite`, not committed).

These are the numbers the ZIP draft reports for the chosen layout (key setup 21.1 s, mean 19.08 s, median 19.10 s, p90 19.68 s).

## Files

- `timings.csv`, `setup-seconds.txt`: raw output of `matched.py`, as written (CRLF line endings). Columns: the two lower-tree indices with their cache hit flag and time, `sign_s`, `search_s` (randomizer grinding), and the SHA-256 of each signature.
- `vectors/`: the device's signatures for messages 130 to 139, their messages (`.msg`, 36 bytes: the first 32 bytes of `keystone pq signature benchmark message.` followed by the 4-byte big-endian number), the public key `pk.bin` and `SHA256SUMS`. `summarize.py` checks each against the run's logged SHA-256.
- `matched.py`: the run script (key setup, then 30 signatures, each verified on the host). The same run also measured a 6-grinding-bit variant, not used here.
- `build.sh`, `app.diff`: the build command and the uncommitted app changes on top of ledger-pq-bench `b20701a`.
- `pqm4/integer-thumb.s`: the SHA-512 compression assembly the build links, from pqm4.
- `summarize.py` / `summary.txt`: recomputes the table and checks the vectors.

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench, branch `roman/mac/codex/compare-9677-grinding` (on the remote via `roman/mac/codex/b160-combined`) | `b20701a62dffe5809e1857f342cae0e6ff1e1a93` plus `app.diff` | Ledger app and host scripts |
| TomWambsgans/hardware-wallet-benchmark | `75209fc22c2b5a41c0a56e78f772ea52dd55874d` | Thumb-2 SHA-256 compression, `ledger-app/src/crypto/sha256_thumb2.S` |
| pqm4 | copied file `pqm4/integer-thumb.s` | Thumb SHA-512 compression |

The reference implementation (valargroup/pq-transparent-hash-scheme `0c02ff2`, `docs/hardware-timings.csv` and `vectors/`) carries copies of the same timing log, with LF line endings, and of the same ten signatures.

## Limits

- One run of 30 signatures; the 90th percentile is a sample estimate, 0.3 s under the 20 s limit.
- The timed firmware is the benchmark build above. The firmware later extracted into the reference implementation reproduces message 130's signature byte for byte in the Speculos emulator, but has not been timed on a device.

## Rerun

From a ledger-pq-bench checkout at `b20701a` with `app.diff` applied and `pqm4/integer-thumb.s` at `b160-artifacts/pqm4/`, run `build.sh`, then `python3 b160-artifacts/matched.py` with the device unlocked.
