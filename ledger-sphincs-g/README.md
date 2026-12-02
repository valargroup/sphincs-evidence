# SPHINCS-G on the Ledger

How fast is SPHINCS-G's online signing step on a hardware wallet, and what does refilling a prepared slot cost? Paired runs on a physical Ledger Nano S Plus on 2026-11-29, using Project Eleven's episode variant with 32 slots chosen and tracked by the device. The host searches for a randomizer that maps the message to an available slot.

## Summary

| Measurement | Median | Source column |
|---|--:|---|
| SPHINCS-G signing with a prepared slot, approval to signature | 0.940 s | `sign_s` |
| Refilling the slot | 21.806 s | `refill_s` |
| Signing plus refill | 22.793 s | `candidate_with_refill_s` |
| Optimized Balanced 8 signing (earlier 192-bit 18×9 profile, for reference) | 19.811 s | `balanced8_s` |
| Host randomizer search attempts | 415,930 | `attempts` |
| Signature size | 10,165 B | `bytes` |

Computed by `summarize.py` into `summary.txt` from `nano-s-plus-32-first-26.csv`. Every signature was verified on the host.

Parameters: 24-byte hash values (mixed SHA-256 and SHA-512), 2^30 positions in trees of heights 16, 7 and 7, a few-time key of 20 groups of 512 secrets, a 24-bit search with 32 slots.

Limits:

- 26 of the 30 planned pairs were recorded.
- No proof step. Project Eleven's design has the host prove the search was honest; that cost is not in these numbers.
- Signing from an empty pool was not measured.
- Full key generation (about 57 minutes) is extrapolated from the 12 on-device subtree samples in `nano-s-plus-top-sample.csv`, not timed.

## Files

- `nano-s-plus-32-first-26.csv`: paired runs, one row per message.
- `nano-s-plus-top-sample.csv`: 12 height-4 subtree timings used for the key-generation extrapolation.
- `summarize.py` / `summary.txt`: recomputes the medians.

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench, release `sphincs-g-nano-s-plus-bench-2026-11-29` | `5be791cf5a1f9c31f22e5daa859e5208d7de759c` | App, host search, the two CSVs (release assets, copied unchanged) |
| Project Eleven, [Benchmarking SPHINCS-like signatures on hardware wallets and MPC](https://research.projecteleven.com/articles/sphincs-g-benchmarks) | n/a | The scheme and its STARK timings |
| Project Eleven, [Raising SPHINCS-like lifetime budgets on constrained hardware](https://research.projecteleven.com/articles/raising-sphincs-lifetime-budgets) | n/a | The episode variant |
