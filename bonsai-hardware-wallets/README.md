# Bonsai on hardware wallets

How long does the current Bonsai signer take to set up a regular key and sign on hardware wallets? Measured 2026-12-04 on a Ledger Nano S Plus, a Ledger Flex and a Keystone 3 (ForgeBox).

## Summary

| Measurement | Ledger Nano S Plus | Ledger Flex | Keystone 3 (ForgeBox) |
|---|---|---|---|
| Key setup | 11.102 s | 11.385 s | 3.336 s |
| Median signing | 11.847 s | 12.118 s | 3.557 s |
| p90 signing (nearest rank, 27th of 30) | 13.080 s | 13.357 s | None, one message |
| Fastest / slowest signature | 11.061 / 14.347 s | 11.334 / 14.634 s | |
| Verify | Not timed | Not timed | 19.52 ms |
| Signatures | 30, messages 130 to 159 | 30, messages 130 to 159 | One message, three runs |
| Timer covers | USB exchanges and host work through the last response | Same as the Nano S Plus | The device's own work, without QR transfer or screens |

Every value is copied from `summary.txt`. The Keystone figures are medians of the three runs.

The Ledger and Keystone figures time different things. The Ledger runner times each signature from request to last USB response, host work included. The Keystone bench times only the signer on the device, so a real signing flow there also pays for QR transfer and the review screens.

The runner verified each of the 60 Ledger signatures outside the timer before writing its row. On both Ledgers the first ten match the checked-in vectors byte for byte, and the Flex's 30 signatures are byte for byte the Nano S Plus's. Every Keystone run printed `PQCHECK ... pk=ok sig=ok`, meaning its public key and signature match the reference signer's for the bench seeds. `summarize.py` repeats the hash comparisons and reads the Keystone checks, and it stops if any of them fails.

The Keystone message needed 793 randomizer tries and 14,063 counter tries. Bonsai's parameters give expected averages of about 512 and 3 × 4,141, a modeled figure ([Bonsai measurements](https://github.com/valargroup/bonsai/blob/7b9046eb156ed2ccf072e8a010540f5512d42953/docs/measurements.md#why-this-layout)), so this message needs more search than a typical one.

## Profile

Bonsai (ZPQ-SHA2-160) with a regular key: 7,812-byte signatures and 40-byte public keys. The hypertree has layers 16, 8 and 8 from the top. The top tree is pruned to 2^9 leaves and each lower tree loses one level. FORS has 18 trees of height 10, and the one-time signatures have 53 chains with digit sum 232.

## Files

- `ledger-nano-s-plus.csv` and `ledger-flex.csv`: the raw output of `host/measure_ledger.py`, as written. `setup_s` is the fresh key setup, repeated on every row. `sign_s` is request to last USB response. `signature_sha256` is the hash of the signature the device returned.
- `vectors-SHA256SUMS`: Bonsai's `vectors/SHA256SUMS` at the commit below, unchanged.
- `keystone-pq-lines.txt`: the bench's `PQ` lines for runs 52 to 60, as `strings` finds them in the device's system log export, with each line's leading log record byte dropped. The export itself isn't committed because it's a full device log. Its SHA-256 is `55fb80fb5bb34dedad7f918029cd3b42dba1541d56d90f83185c69ae0ee306f7`.
- `summarize.py` and `summary.txt`: recompute the table from the files above (`python3 summarize.py`).

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/bonsai, branch `adam/ledger-lean-signer` | `7b9046eb156ed2ccf072e8a010540f5512d42953` | The Ledger signer app and `host/measure_ledger.py` |
| valargroup/bonsai, branch `adam/keystone-sha512-asm` | `db950b52933c726dc52ad6c4ae324eba922e8c7d` | The Keystone signer, with features `sign`, `trace` and `sha512-m4-asm` |
| valargroup/keystone3-firmware, branch `adam/pq-bonsai-bench` | `66a7519688705af6ff8fa066d5c20333e35f7fc0` | The Keystone firmware and its PQ bench (`rust/apps/pq_bench`, described in `docs/PQ_BENCH.md`) |

The Flex ran OS 1.6.1 with an app built against Ledger's C SDK release v26.6.5, hash `24df0550e274097f279097caf31a42aaa3b948950b3e25f23c7838c8dc0efb27`. The Nano S Plus ran OS 1.7.0 with an app built in the image `ledger/build.sh` pins, hash `63b81177e38d2d8779054533ec7921b01f44e7faa669acd10f1e4b0569d1d64a`. Both measured apps were built from `ad4076999b687d65e062b167621ff4e68efd49fd`, a local commit that was never pushed. The commit above carries the same signer, and building it gives the same two hashes.

The ForgeBox is Keystone 3 hardware: an MH1903 Cortex-M4 at 204 MHz that runs code from QSPI flash through a 32 KB cache. It ran a debug image with SHA-256 `03b8d50a0c3ed143a10ecd9ec7026bc01f1f153aa6a60bf9f1374ae5b7184284`. That image was built from `9394426` with the Bonsai pin moved to `db950b5`, a change committed right after the run as the firmware commit above, plus two build-only patches. `NeedUpdateBoot` returns false, and `tools/check_mpu_sandbox_elf.py` gains `from __future__ import annotations` for the builder image's Python 3.8. Neither touches the bench or Bonsai.

## Rerun

Ledger, from a Bonsai checkout at `7b9046e`, one device at a time. `--device` only names the device in the CSV, so connect just the one being measured. For the Nano S Plus:

```sh
./ledger/build.sh
python3 -m ledgerblue.runScript --scp --fileName ledger/target/nanosplus/release/zpq-fixture.apdu --elfFile ledger/target/nanosplus/release/zpq-fixture
python3 host/measure_ledger.py --usb ledger-nano-s-plus.csv
```

For the Flex:

```sh
LEDGER_SDK_TAG=v26.6.5 ./ledger/build.sh flex
python3 -m ledgerblue.runScript --scp --fileName ledger/target/flex/release/zpq-fixture.apdu --elfFile ledger/target/flex/release/zpq-fixture
python3 host/measure_ledger.py --usb --device Flex ledger-flex.csv
```

After `runScript`, approve the unsafe manager on the device, open the app and turn auto-lock off before measuring. The runner starts with an empty companion cache, sets up one key and signs messages 130 through 159 with that cache kept.

Keystone, from keystone3-firmware at `66a7519`: build and flash a debug image. Open Settings → About → PQ Bench and set the stack on-chip, the heap to PSRAM and the priority high. Run each hash row once, then `bonsai regular` three times. Export the system log. The export keeps earlier sessions too, so keep only the lines from the last `SHA-256 block` run on:

```sh
strings -a LOG | grep -o 'PQ[A-Z]* .*' | awk '/^PQRUN schemes=SHA-256 block/ {start = NR} {line[NR] = $0} END {for (i = start; i <= NR; i++) print line[i]}'
```

On the export named under Files, this prints `keystone-pq-lines.txt` byte for byte.

## Limits

- One device of each model and one key on each.
- The Ledger runs sign 30 messages in order. A p90 from 30 samples has limited tail precision.
- The Keystone runs repeat one message, so they give no spread across messages. The three runs agree within 0.31 ms.
- The Keystone bench builds Bonsai with `trace`, which counts every F, T, digit hash and message digest and reads the clock at each phase. It doesn't count the randomizer's HMAC, though the timings include it. Production builds of the firmware don't include the bench.
- Ledger's SDK builds the Nano S Plus, Flex and Stax for the same ST33K1M5 secure element ([`target/stax/include/bolos_target.h`](https://github.com/LedgerHQ/ledger-secure-sdk/blob/76e987b25b48b3642e79f3ddc0c65aded41c8ad2/target/stax/include/bolos_target.h)). The Stax wasn't measured. The Nano X has an older ST33 chip and wasn't measured either.
