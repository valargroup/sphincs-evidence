# leanSPHINCS at 160 bits on the Ledger

How does leanSPHINCS compare with the proposed layout when both use 160-bit (20-byte) hash values? Two runs on a physical Ledger Nano S Plus on 2026-12-01: leanSPHINCS's layered 2^26 configuration (WOTS forest as the few-time signature), and the same hypertree with FORS in its place.

## Summary

| Profile | Signature | Key setup | Signing + USB read, median | Signing + USB read, p90 | Source |
|---|--:|--:|--:|--:|---|
| leanSPHINCS, WOTS forest, 7 coordinates | 8,388 B | 34.3 s | 18.46 s | 20.57 s | `sha256/` |
| Same hypertree, FORS 23 trees of height 9 | 9,908 B | 33.9 s | 16.17 s | 18.89 s | `sha256-fors/` |

30 signatures per profile (messages 130 to 159), computed by `summarize.py` into `summary.txt`. The p90 is nearest-rank (the 27th of 30 sorted times), the same method as the proposal's own 19.68 s. Every signature was checked on the host against an independently computed key and signature (`host/lean192-check`), and the device's signature matched it byte for byte.

Common to both runs:

- Hash values `n = 20` bytes, SHA-256 with the Thumb-2 compression backend.
- Hypertree of total height 24 in three layers of heights 10, 7 and 7 (`Config::uniform(HashFn::Sha256, 26)`), WOTS+C with 64 chains of length 4 and target sum 128.
- The key builds the top layer at setup and leaves out its bottom 4 levels (`RECOMPUTE_LEVELS = 4`); each signature regenerates them.
- No randomizer grinding.

Limits:

- leanSPHINCS publishes only 128-bit parameter sets. The 20-byte width here is our adaptation, not an upstream configuration.
- "2^26" is leanSPHINCS's own lifetime label for this configuration (forest coordinates chosen by its coverage model). It is not the 99.9th-percentile FORS security criterion the ZIP uses, and the FORS variant's 23×9 forest was not sized against either model. The rows compare cost, not an identical security level.
- BLAKE2s runs of both profiles were also taken that evening; they are left out because the ZIP uses SHA-2.

## Files

- `sha256/timings.csv`, `sha256/setup-seconds.txt`: raw output of `uniform26_run.py`, WOTS forest.
- `sha256-fors/timings.csv`, `sha256-fors/setup-seconds.txt`: the same for the FORS variant.
- `uniform26_run.py`: the host script (installs the app, times signing and readback, verifies each signature).
- `sha256.diff`, `sha256-fors.diff`: the uncommitted app changes against ledger-pq-bench `d42e8e9` (switch to the vendored 160-bit crate and the uniform 2^26 config).
- `sphincs-sha256.patch`, `sphincs-sha256-fors.patch`, `sha256-crate.patch`: the vendored `sphincs` and `sha256` crates, as diffs against sphincs.art `eb56e97`. The FORS patch adds `uniform_fors.rs`.
- `summarize.py` / `summary.txt`: recomputes the table.

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench | `d42e8e96aa6cf5d3465972bea6d6997562f88f31` plus `sha256.diff` / `sha256-fors.diff` | Ledger app and host checker |
| valargroup/sphincs.art, branch `roman/mac/codex/ledger-lean192-port` | `eb56e97dc4e29445f294b2c7b2f96d1be7a6741e` plus the patches above | leanSPHINCS implementation (adapted from leanVM `crates/lean_sphincs`) |
| leanEthereum/leanVM | `e92bc9308e08a8aeca361c4b10c29153d168264f` | leanSPHINCS specification, `doc/lean_sphincs/main.tex` |

The runs were also posted to Slack as an image ([thread](https://zcashzcaloors.slack.com/archives/C0CCHTDDM27/p1796105259538079)); the numbers above come from the CSVs.

## Rerun

From a ledger-pq-bench checkout at `d42e8e9`, apply the matching `.diff`, place the patched sphincs.art crates under `vendor/uniform/crates/`, then:

```sh
./build.sh nanosplus
(cd host/lean192-check && cargo build --release)
python3 host/uniform26_run.py   # writes b160-artifacts/uniform-26-sha256-160/
```
