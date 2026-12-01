# SLH-DSA parameter sets on a laptop

How long do the four standard SLH-DSA SHA-2 parameter sets take to sign on a general-purpose CPU, and how large are their signatures? Measured 2026-11-30 on an Apple M4 Max (Mac16,6). This is the table in the ZIP draft's "Why custom parameters for the signature scheme?" section.

## Summary

Copied from `summary.txt`, which `summarize.py` prints from the two raw CSVs.

| Parameter set | Signatures | Median signing | p90 signing | Signature |
|---|---:|---:|---:|---:|
| SHA2-192f | 30 | 21.93 ms | 22.15 ms | 35,664 bytes |
| SHA2-192s | 30 | 492.00 ms | 494.50 ms | 16,224 bytes |
| SHA2-128f | 30 | 13.41 ms | 13.60 ms | 17,088 bytes |
| SHA2-128s | 30 | 276.51 ms | 281.23 ms | 7,856 bytes |

The ZIP's "120 signatures" is the total over four parameter sets, 30 each, from two separate runs (192f with 192s, then 128f with 128s).

Limits:

- p90 is the nearest-rank percentile, the 27th of 30 sorted values. Linear interpolation gives values 0.01 ms higher for three of the four sets (22.15, 494.51, 13.61, 281.24); the ZIP's numbers match nearest rank.
- Laptop numbers: not isolated, one key per parameter set, single-threaded. The timer covers signing only, not key generation or verification.
- The rustc version and the exact build command were not recorded. The run was an optimized (`--release`) build.

## Source

| Source | Commit | Used for |
|---|---|---|
| [valargroup/signatures](https://github.com/valargroup/signatures) (fork of RustCrypto/signatures), branch `roman/mac/claude/slh-dsa-0.0.3-seed-cache` | `8a3d495` | `slh-dsa` 0.0.3 with PK.Seed state caching and signing into a caller-provided buffer |

The bench crate in `bench/` was written for this measurement and never committed elsewhere. `bench/Cargo.lock` is the lockfile of the run. The `path` dependency in `bench/Cargo.toml` has been rewritten from the original local checkout path to `../../src/signatures/slh-dsa`; nothing else was changed.

## Method

`bench/src/main.rs` (192 sets) and `bench/src/bin/bench128.rs` (128 sets) are identical apart from the parameter sets and seed widths:

- One key per set from fixed public test seeds (`slh_keygen_internal` with seeds of all 1s, 2s and 3s). These keys authorize nothing.
- 31 messages of 32 bytes, the message index big-endian in the first four bytes. Message 0 is a warm-up and is not printed.
- The two sets alternate order per message, so neither always runs first.
- Each signature is verified after the timer stops, and the run panics on a failure. All 120 printed signatures verified.

## Files

- `timings-192.csv`: SHA2-192f and SHA2-192s, as printed by `main.rs`.
- `timings-128.csv`: SHA2-128f and SHA2-128s, as printed by `bench128`.
- `summarize.py`, `summary.txt`: median, p90 and size per set.

## Rerun

From the root of this repository (`src/` is not committed):

```sh
git clone -b roman/mac/claude/slh-dsa-0.0.3-seed-cache https://github.com/valargroup/signatures src/signatures
git -C src/signatures checkout 8a3d495
cd slh-dsa-parameter-sets/bench
cargo run --release --locked --bin m4-slh-timing > ../timings-192.csv
cargo run --release --locked --bin bench128 > ../timings-128.csv
cd .. && python3 summarize.py timings-192.csv timings-128.csv
```
