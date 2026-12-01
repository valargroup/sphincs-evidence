# Ledger 18×9 width comparison

With the FORS forest held at 18 trees of height 9, how much larger and slower is a 192-bit (24-byte) tree value than a 160-bit (20-byte) one on a physical Ledger Nano S Plus? Measured 2026-11-29.

## Summary

| Measurement | 192-bit | 160-bit | Source |
|---|---|---|---|
| Signature size | 11,200 bytes | 8,536 bytes | `summary.txt` |
| Median signing time | 20.3776 s | 16.8125 s | `summary.txt` |
| p90 signing time (27th of 30) | 26.8794 s | 28.1640 s | `summary.txt` |
| Signatures under 20 s | 13 / 30 | 23 / 30 | `summary.txt` |

The size difference is 2,664 bytes (11,200 minus 8,536), which matches the ZIP draft. The signature sizes are those of the reference files whose SHA-256 equals each device signature's hash in `combined.csv`; the host also compared every device signature byte for byte with its reference during the run (`host/combined_bench.py`, `verified_row`).

The 60-row CSV attached to the 18×9 write-up (`outline-attachment/balanced-8-ledger-matched-60-signatures.csv`) agrees with `b160/combined.csv` and `b192/combined.csv` on every `sign_s`, hash and size; `summarize.py` checks this.

Limits:

- One device, one deterministic test key per width, messages 130 to 159. The same message gives a different randomizer search at each width, so the p90 ordering is sample-sensitive.
- This is the 18×9 forest, not the proposed 15×10 one (see `../ledger-15x10-signing/`).

## Profiles

Both: FORS 18 × 9, hypertree heights 11, 6, 6, 6 pruned to 8, 5, 6, 6 (2^25 positions), base-8 Winternitz chains, four 4-byte counters, mixed SHA-2, built with features `mixed-only,thumb2-f,fixed-sha512`. 192-bit: 64 chains per layer, digit-sum target 269. 160-bit: 54 chains per layer, target 229.

## Files

- `b160/`, `b192/`: raw output of `host/combined_bench.py --refs <reference dir> --out <dir>` on the device, as written.
  - `combined.csv`: the 30 timed signatures (`sign_s` end to end; `search_s`, `fors_s`, `upper_path_s`, `lower_fills_s` phases; `sha256` of the device signature).
  - `trees.csv`: tree-engine check on messages 130, 142 and 151 with an in-memory cache (not used in the summary).
  - `randomizer.csv`: isolated randomizer cost per attempt (not used in the summary).
  - `hardware.log` (160-bit) and `matched.log` (192-bit): console output of the runs. The 192-bit `hardware.log` is omitted because it also holds an unrelated failed install attempt with local paths; its signing lines are identical to `matched.log`.
  - `reference-signatures/`: the reference signature for each message from the original signer at that width.
- `outline-attachment/balanced-8-ledger-matched-60-signatures.csv`: the CSV attached to the [Balanced 8 Profile: 192 bit vs 160 bit](https://valargroup.getoutline.com/doc/balanced-8-profile-192-bit-vs-160-bit-VwLakaAB5B) write-up, downloaded unchanged.
- `summarize.py` / `summary.txt`: recomputes the table (`python3 summarize.py`).

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench, branch `roman/mac/codex/b160-combined` | `b20701a62dffe5809e1857f342cae0e6ff1e1a93` (clean tree) | 160-bit app and host scripts |
| valargroup/ledger-pq-bench, branch `roman/mac/codex/b192-combined` | `45a8a4c227cb3e9a76c1601ad080369e62304b04` (clean tree) | 192-bit app and host scripts |
| valargroup/ledger-pq-bench, branch `roman/mac/codex/b160-thumb2` (on the remote via `roman/mac/codex/b160-combined`) | `fed60f55a735451a50c97715aeecab50b44ac886` | 160-bit reference signatures |
| [TomWambsgans/hardware-wallet-benchmark](https://github.com/TomWambsgans/hardware-wallet-benchmark) | `75209fc` | `sha256_thumb2.S` (`B160_SHA256_ASM`) |
| [mupq/pqm4](https://github.com/mupq/pqm4) | `0dd10ee` | integer SHA-512 compressor (`B160_SHA512_ASM`), identical to `../ledger-15x10-signing/build-inputs/integer-thumb.s` |

All three commits are on `valargroup/ledger-pq-bench` (branches `roman/mac/codex/b160-combined` and `roman/mac/codex/b192-combined`, pushed 2026-12-01).

## Rerun

At each commit, build as in `../ledger-15x10-signing/` (same features and build inputs), install, open the app, then:

```sh
python3 host/combined_bench.py --refs <reference-signatures dir> --out <new dir>
```
