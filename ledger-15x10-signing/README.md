# Ledger 15×10 pruned signing

How long does the proposed 160-bit profile (15 FORS trees of height 10, pruned hypertree) take to sign on a physical Ledger Nano S Plus, and how large is the signature? Measured 2026-11-30.

## Summary

| Measurement | Value | Source |
|---|---|---|
| Signature size | 8,236 bytes | `summary.txt` (every device signature's SHA-256 matches a reference file of that size) |
| Signatures timed | 30 (messages 130 to 159) | `timings.csv` |
| Median signing time | 20.6199 s | `summary.txt` |
| p90 signing time (nearest rank, 27th of 30) | 27.9321 s | `summary.txt` |
| Signatures at or under 20 s | 12 of 30 | `summary.txt` |
| Fastest / slowest | 16.1813 / 65.8290 s | `summary.txt` |
| Lower-layer cache hits | 0 of 60 | `summary.txt` |

The ZIP draft's 8,236 bytes, 20.62 s median, 27.93 s p90 and 12 of 30 under 20 s all match these files. The CSV attached to the ZIP draft (`outline-attachment/ledger-nano-s-plus-signing-times.csv`) is the `message` and `sign_s` columns of `timings.csv`, value for value; `summarize.py` checks this.

Limits:

- One device, one key, 30 messages in order. The slowest signatures (40.7 s and 65.8 s) are the ones whose randomizer search ran longest (`search_s` column); the tail is sensitive to the sample.
- Every lower-layer cache lookup missed (the cache started empty), so each signature paid for both lower subtree builds. A warm companion cache would be faster.

## Profile

160-bit (20-byte) tree values, 15 FORS trees of height 10, four hypertree layers of nominal heights 11, 6, 6, 6 pruned to retained heights 8, 5, 6, 6 (2^25 usable positions), base-8 Winternitz chains with a digit-sum target of 229, mixed SHA-2 (SHA-256 and SHA-512). `matched.py` asserts the layout (15 trees, height 10, retained heights 8/5/6/6) and the 8,236-byte size before it runs. With the patch below, the eight digest bits after the 150 FORS index bits are reserved, so the hypertree address starts at bit 158.

## Files

- `timings.csv`: raw per-signature output of `matched.py`, as written. `sign_s` is the end-to-end signing time measured on the host (request to last USB response); `search_s` the randomizer search; `tree0`/`tree1`, `hit0`/`hit1`, `cache_s0`/`cache_s1` the two lower-layer cache lookups; `sha256` the hash of the signature the device streamed.
- `reference-signatures/`: the 30 reference signatures from the original (unoptimized) signer under the Speculos emulator, one per message. Each device signature is byte-identical (same SHA-256).
- `outline-attachment/ledger-nano-s-plus-signing-times.csv`: the CSV attached to the ZIP draft, downloaded unchanged.
- `matched.py`: the run script.
- `source.patch`: uncommitted changes in the app checkout at run time, on top of the commit below (app name, 15×10 layout selection, the reserved-bit address offset, the cache tag string).
- `build-inputs/integer-thumb.s`: the pqm4 integer SHA-512 compressor passed to the build as `B160_SHA512_ASM`. It was not committed in the app repository.
- `summarize.py` / `summary.txt`: recomputes the table from the files above (`python3 summarize.py`).

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench, branch `roman/mac/codex/pruned-b160-matched` (on the remote via `roman/mac/codex/b160-combined`) | `b20701a62dffe5809e1857f342cae0e6ff1e1a93` plus `source.patch` | Ledger app and host scripts (`host/auth_cache.py`, `host/m_balanced.py`, `host/combined_bench.py`) |
| [TomWambsgans/hardware-wallet-benchmark](https://github.com/TomWambsgans/hardware-wallet-benchmark) | `75209fc` | `ledger-app/src/crypto/sha256_thumb2.S`, passed as `B160_SHA256_ASM` |
| [mupq/pqm4](https://github.com/mupq/pqm4) | `0dd10ee` (per the 18×9 write-up) | `build-inputs/integer-thumb.s` |

Commit `b20701a` is on `valargroup/ledger-pq-bench` through branch `roman/mac/codex/b160-combined` (pushed 2026-12-01).

## Rerun

From a ledger-pq-bench checkout at `b20701a` with `source.patch` applied and `matched.py` copied to `b160-artifacts/`:

```sh
docker run --rm -v "$PWD":/app -w /app \
  -v <hardware-wallet-benchmark checkout at 75209fc>:/lean:ro \
  -e B160_SHA512_ASM=/app/b160-artifacts/pqm4/integer-thumb.s \
  -e B160_SHA256_ASM=/lean/ledger-app/src/crypto/sha256_thumb2.S \
  ghcr.io/ledgerhq/ledger-app-builder/ledger-app-dev-tools:latest \
  bash -c 'cargo ledger build nanosplus -- --ignore-rust-version --features mixed-only,thumb2-f,fixed-sha512'
python3 b160-artifacts/matched.py   # installs the app, waits for it to open, signs messages 130 to 159
```

The original build used the `:latest` dev-tools image without recording its digest.
