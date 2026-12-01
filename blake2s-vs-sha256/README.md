# BLAKE2s vs SHA-256

Is BLAKE2s faster than our optimized Thumb-2 SHA-256 for signing on a Ledger Nano S Plus, and how do the two compare for verification? Measured 2026-12-01.

## Summary

| Where | Comparison | BLAKE2s / SHA-256 | Source |
|---|---|---|---|
| Nano S Plus, on device | One compression, both hand-written Thumb-2 assembly | **0.72** (29.7 vs 41.2 µs) | `ledger-device/` |
| Nano S Plus, on device | Key generation, same 1,425,408 compressions | **0.72** (43.1 vs 59.9 s) | `ledger-device/` |
| QEMU Cortex-M33 | One compression, both hand-written assembly | 0.69 (instructions) | `qemu-thumb2/thumb_counts.txt` |
| QEMU Cortex-M33 | One compression, both compiled from the in-repo Rust (O3) | 0.89 | `qemu-thumb2/thumb_counts.txt` |
| QEMU Cortex-M33 | Assembly SHA-256 vs compiled Rust BLAKE2s, 83-byte hash (O3) | 1.09 | `qemu-thumb2/thumb_counts.txt` |
| QEMU, projected | One 192-bit leanSphincs signature (layered, height 24, forest), assembly | 0.84 | `qemu-thumb2/results_projection.txt` |
| x86-64, no SHA-NI | 128-bit leanSphincs sign and verify | 0.75 | `x86-droplet/sphincs_summary.txt` |
| Apple M4 Max, SHA instructions | One compression, `sha2` default backend vs in-repo BLAKE2s | about 3.1 (SHA-256 faster) | `mac/mac_native.txt` |

Limits:

- The on-device runs use the upstream app's own scheme (16-byte values, one compression per hash), not our proposed 160-bit 15×10 profile. They measure the hash functions.
- The 0.84 per signature is a projection: compression counts from the `hash-counts` feature multiplied by QEMU instruction counts. The 192-bit family has no BLAKE2s backend, so no 192-bit BLAKE2s signature was run. About 42% of that signature is SHA-512, which the comparison does not change.
- QEMU instruction counts stand in for cycles. RustCrypto's fully unrolled `sha2` (7.3 KB) and `blake2` (4.4 KB) compression functions exceed the device's roughly 2 KB instruction cache, so their low instruction counts overstate their device speed. Both assembly routines and the in-repo SHA-256 fit (`qemu-thumb2/codesize-*.txt`).
- On-device signing times (5.63 vs 8.94 s mean) are not a like-for-like ratio: the number of compressions per signature varies per message (175K to 236K). Per compression they agree with the 0.72.

## Sources

| Source | Commit | Used for |
|---|---|---|
| [TomWambsgans/hardware-wallet-benchmark](https://github.com/TomWambsgans/hardware-wallet-benchmark) | `75209fc` | Ledger app; `ledger-app/src/crypto/sha256_thumb2.S` (our optimized "thumb2" SHA-256) and `blake2s_thumb2.S` |
| [valargroup/sphincs.art](https://github.com/valargroup/sphincs.art), branch `roman/mac/codex/bench-thumb2-sha256` | `b42b165` | In-repo `sha256` and `blake2s` crates, leanSphincs benches and hash counts |
| Opt-levels of our Ledger app (valargroup/ledger-pq-bench, branch `roman/mac/codex/lean192-layered-bench`) | `d42e8e96` | `sha2`, `pq-crypto`, `sphincs` at O3; the rest at `z` |

## 1. Ledger Nano S Plus, on device (`ledger-device/`)

Device: Nano S Plus, target `0x33100004`, firmware 1.7.0.

The upstream app was built unchanged except for two things:

- **SDK.** Upstream pins SDK API level 26 (firmware 1.6.x), which this firmware rejects. Built instead with `ghcr.io/ledgerhq/ledger-app-builder/ledger-app-dev-tools@sha256:e31031ea60f4037b1750d6d34e326a58ebb1c5718b606959998996fe2af69e0e`, bundled SDK `v27.1.3`.
- **App name** `PQ Bench H` instead of `PQ Bench`, so the install did not replace another app of that name. `pqbench-app-name.patch` is the matching change to the host script.

Every public key matched its test vector, and every signature either matched its vector or verified against the reference implementation.

| | BLAKE2s | SHA-256 | Ratio |
|---|---|---|---|
| One compression (4,000 timed) | 29.7 µs (33,663/s) | 41.2 µs (24,288/s) | 0.72 |
| One-block hash / WOTS chain step | 29.5 / 29.5 µs | 42.0 / 41.8 µs | 0.70 |
| Key generation (1,425,408 compressions each) | 43.1 s | 59.9 s | 0.72 |
| Signing, mean of 5 (counts differ per message) | 5.63 s | 8.94 s | |

The upstream README reports 32.6K/s and 23.6K/s on firmware 1.6.x. These runs give 33.7K/s and 24.3K/s.

Rerun, from a hardware-wallet-benchmark checkout at `75209fc` with `host/requirements.txt` installed in `.venv`:

```sh
rm -rf ledger-app/glyphs && mkdir ledger-app/glyphs
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD:/work" -w /work/ledger-app \
  -e BOLOS_SDK=/opt/nanosplus-secure-sdk -e TARGET=nanos2 \
  ghcr.io/ledgerhq/ledger-app-builder/ledger-app-dev-tools@sha256:e31031ea60f4037b1750d6d34e326a58ebb1c5718b606959998996fe2af69e0e \
  bash -c "make clean && make -j APPNAME='\"PQ Bench H\"'"
(cd ledger-app/build/nanos2/bin && ../../../../.venv/bin/python -m ledgerblue.runScript --scp --fileName app.apdu --elfFile app.elf)
# open "PQ Bench H" on the device, apply pqbench-app-name.patch to host/pqbench.py, then:
.venv/bin/python host/pqbench.py --hash blake2s --sigs 3 --out nanosp-blake2s.json
.venv/bin/python host/pqbench.py --hash sha256 --sigs 3 --out nanosp-sha256.json
```

## 2. Thumb-2 under QEMU (`qemu-thumb2/`)

Target `thumbv8m.main-none-eabi`, bare metal on `qemu-system-arm -M mps2-an505` (Cortex-M33), QEMU 9.2.0 built from source with its `libinsn` and `libmem` plugins, rustc 1.100.1. A count is (instructions at N=1000 minus at N=0) / 1000, so the harness's own loop adds 4 to 6 instructions. All six implementations passed 194/194 test vectors under QEMU before counting.

- `thumb_counts.txt` / `.json`: instructions and memory accesses per compression and per 64/83/91-byte hash, at opt-levels 3, s and z.
- `results_projection.txt`: per-signature and per-verify projections from the `hash-counts` compression counts.
- `codesize-*.txt`: code size of each compression function.

## 3. x86-64 droplet (`x86-droplet/`)

DigitalOcean `c-4` (dedicated), Intel Xeon Platinum 8280, no `sha_ni`, Ubuntu 24.04.5. Every run pinned with `taskset -c 2`, nothing else running.

- `native_results.txt`: ns per compression and per hash, `sha2` default backend (software here) and forced soft.
- `sphincs_results.jsonl` / `sphincs_summary.txt`: leanSphincs `configurations` bench, 128-bit BLAKE2s and SHA-256, 192-bit SHA2, layered, height 24, forest.

## 4. Apple M4 Max (`mac/`)

Laptop numbers: not isolated, noisier. `mac_native.txt` has the same microbenchmark with `sha2`'s default backend (hardware SHA-256 instructions) and forced soft.

## Harness (`harness/`)

The scripts assume this layout on the host:

```
/root/src/sphincs.art                  # valargroup/sphincs.art @ b42b165
/root/src/hardware-wallet-benchmark    # @ 75209fc
/root/src/qemu-9.2.0                   # built with plugins, installed to /opt/qemu
/root/bench                            # this harness/ directory
```

```sh
./build_thumb.sh                                     # bin/thumb-O{3,s,z}.elf
./qrun.sh bin/thumb-O3.elf 0 0 0                     # test vectors under QEMU
python3 count_thumb.py && python3 project.py thumb_counts.json
./run_native.sh                                      # x86 microbenchmark
./run_sphincs.sh && python3 sphincs_summary.py /root/logs/sphincs.log
```

On the Mac, `native/` builds and runs the same way: `cargo build --release && ./target/release/native-bench <sphincs.art>/crates`, with `RUSTFLAGS='--cfg sha2_backend="soft"'` for the soft build (the `path` dependencies in `native/Cargo.toml` point at `../../src/sphincs.art`).
