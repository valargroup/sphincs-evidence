# Ledger hash alternatives

How do BLAKE2b, BLAKE3 and SHAKE256 compare with SHA-2 for signing on a physical Ledger Nano S Plus? Two separate experiments: BLAKE2b and BLAKE3 against a SHA-256-only control on a 24-byte pruned 15×10 prototype (2026-11-28), and SLH-DSA-SHAKE-128f against SLH-DSA-SHA2-128f (2026-11-09).

## Summary

| Hash | Profile | Setup | Signing | Source |
|---|---|---|---|---|
| SHA-256 only (control) | Fast-B 8/5/6/6, 24-byte nodes, 10,840 B | 19.0742 s | 24.4060 s | `blake/nano-s-plus-results.csv` |
| BLAKE2b | same | 29.5787 s | 32.4481 s | `blake/nano-s-plus-results.csv` |
| BLAKE3 | same | 20.3498 s | 23.1990 s | `blake/nano-s-plus-results.csv` |
| SHA-2 | SLH-DSA-SHA2-128f | 0.685 s | 16.656 s | `shake/nanosplus-20261109-001318-run1.csv` |
| SHAKE256 | SLH-DSA-SHAKE-128f | 3.168 s | 74.569 s | `shake/nanosplus-20261109-001352-run1.csv` |

The BLAKE rows are medians of three rounds per profile, computed by `summarize.py`. "Setup" is key setup (`setup_s`); "signing" is `sign_s`. The SLH-DSA rows are single signatures (`n=1`); "setup" there is key generation. All numbers are in `summary.txt`.

These match the ZIP draft: BLAKE2b 29.58 / 32.45 s, BLAKE3 20.35 / 23.20 s, control 19.07 / 24.41 s; SHAKE256 74.6 s versus 16.7 s for SHA-2 at 128f. Every signature verified (`verified` column; `signature_check,ok` lines).

Limits:

- BLAKE: three rounds per hash. Signing time includes the randomizer (FORS grinding) search, which varies per round; key setup is deterministic and steadier (`setup_s` varies by under 0.01 s within each hash). The BLAKE implementations are software Rust crates (`blake2`, vendored `blake3`), not hand-written assembly.
- SHAKE: one signature per scheme. The SHA2-128f and SHAKE-128f rows come from two consecutive runs of the same build on the same evening, not from one run.
- `blake/speculos-results.csv` is from the Speculos emulator, not the device. It is the correctness check before the device run; its times are emulated and are not used above.

## Files

- `blake/nano-s-plus-results.csv`: raw stdout of `host/m_balanced.py --transport hid --rounds 3 --profiles fast-b fast-b-blake2b fast-b-blake3`, as written.
- `blake/speculos-results.csv`: the same command against Speculos (emulated, one round).
- `shake/nanosplus-20261109-001318-run1.csv`, `shake/nanosplus-20261109-001352-run1.csv`: raw output of `host/pq_bench.py` via `device.sh nanosplus`. Times are in microseconds. The second file also contains an SLH-DSA-SHA2-192s signature (651.9 s), not used here.
- `summarize.py` / `summary.txt`: recomputes the table (`python3 summarize.py`).

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench, branch `roman/mac/codex/blake-device-build` (on the remote via `roman/mac/codex/b160-combined`) | `76f134c7a4db30162545990f2b2636b7adb60f44` (clean tree) | BLAKE comparison app ("PQ BLAKE Lite") and `host/m_balanced.py` |
| valargroup/ledger-pq-bench, branch [`roman/mac/claude/ledger-slh-streaming`](https://github.com/valargroup/ledger-pq-bench/tree/roman/mac/claude/ledger-slh-streaming) | `9487e72c3ad9161828b492cb3d728479eb54e61b` | SLH-DSA SHA2/SHAKE app and `host/pq_bench.py` |

Commit `76f134c` is on `valargroup/ledger-pq-bench` through branch `roman/mac/codex/b160-combined`. Commit `9487e72` is on the pushed branch above. The README at the next commit on that branch (`c1e3fab`) states that SHAKE-128f was measured with the `9487e72` build, which was the last one with the SHAKE parameter sets. The SHA2-128f row's build is inferred from timing (the run directly before the SHAKE run).

The SHAKE comparison was also posted to Slack as prose ([thread](https://zcashzcaloors.slack.com/archives/C0CCHTDDM27/p1795813178548659)); the raw numbers above come from the CSVs, not from that post.

## Rerun

BLAKE, from a checkout at `76f134c`:

```sh
./build.sh nanosplus
python3 -m ledgerblue.runScript --scp --apdu --elfFile target/nanosplus/release/ledger-pq-bench --fileName target/nanosplus/release/ledger-pq-bench.apdu
# open "PQ BLAKE Lite" on the device
python3 host/m_balanced.py --transport hid --rounds 3 --profiles fast-b fast-b-blake2b fast-b-blake3 > nano-s-plus-results.csv
```

SHAKE, from a checkout at `9487e72`:

```sh
./device.sh nanosplus 1 SLH-SHA2-128f
./device.sh nanosplus 1 SLH-SHAKE-128f
```
