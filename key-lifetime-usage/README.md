# Key lifetime usage

How many signatures does one Zcash transparent public key make over its life? A full Mainnet scan from genesis through height 3,615,768 (block `0000000000cc551ca853dc8117dfc2d1ccfbe7c861f3ca8d2edd15c47d54f1cc`, 2026-11-27T02:13:20Z), run 2026-11-27.

## Summary

Public keys, unweighted nearest-rank percentiles among keys with at least one confirmed signature (`results/percentiles.csv`, `results/report.md`):

| Window | Keys | P50 | P90 | P99 | Maximum |
|---|---:|---:|---:|---:|---:|
| Observed lifetime | 9,306,377 | 1 | 4 | 321 | 4,171,794 |
| Trailing 12 months | 767,999 | 1 | 3 | 62 | 414,148 |
| Lifetime, keys first seen a year before the cutoff | 8,575,655 | 1 | 5 | 345 | 4,171,794 |

Busiest keys (`results/outliers_public_key_top3.csv`, `results/highest-use-keys.json`):

| Rank | Signatures | Who | Evidence |
|---:|---:|---|---|
| 1 | 4,171,794 | ZIP 214 development fund streams (2-of-3 multisig) | 4,170,017 signatures spent outputs at the three ZIP 214 recipient addresses |
| 2 | 4,161,808 | Same multisig, second key | Signed 4,137,787 inputs together with rank 1 |
| 3 | 864,078 | ViaBTC (published pool attribution, medium confidence) | Single P2PKH address `t1at7nVNsv6taLRrNRvnQdtfLNRDfsGc3Ak` |

So the maximum excluding the two development-fund keys is 864,078 (rank 3). The same 864,078 is the maximum per P2PKH address.

The busiest key with no published label is rank 4, at 467,719 signatures (`results/outliers_public_key_labels.csv`). Ranks 1 to 3 are attributed to the development fund and a mining pool, so 467,719 is the most any unlabelled Zcash key has signed.

Limits:

- Counts are distinct confirmed signatures: (public key, signing digest, low-s signature). Off-chain signing and future use are unobservable. Repeated observations of one signature were zero in every row.
- The 414,148 trailing-12-month maximum is not attributed to a named key in these files; the outlier ranking is by lifetime count.
- Entity names come from published address labels (`source` column); they are evidence of association, not proof.

## Ethereum

Measured separately in [ethereum-key-usage](../ethereum-key-usage/), over every Mainnet transaction to 2026-11-30. The ZIP draft's earlier figure, Ethermine at 45,653,603 transactions by May 2025 from a routescan `eth_getTransactionCount` query linked in an earlier internal ZIP draft, is consistent with that scan's 45,658,997 for the same key, counted to a later date.

## Sources

The study ran from a local working directory that is not under version control. `scan/SHA256SUMS.txt` pins every source file, input and output by SHA-256.

| Source | Commit | Used for |
|---|---|---|
| Scanner (`scan/`, Rust + Python) | unversioned; `scan/SHA256SUMS.txt` | Block fetch, script replay, aggregation, tables |
| [zakura-core/zakura](https://github.com/zakura-core/zakura) | `eb42fe72b516a715df39bd480cb658fefa1ae912` | `zakura-chain` (block parsing), path dependency in `scan/Cargo.toml` |
| `zakura-zcash-script` | crates.io `=0.0.1` | Script interpreter |
| Address labels | [ZIP 214](https://zips.z.cash/zip-0214), [zcashinfo pool API](https://api.zcashinfo.com/api/v1/mining/pools/viabtc) | Development-fund and ViaBTC attribution |

## Files

- `results/report.md`, `results/percentiles.csv`, `results/coverage.json`: the summarizer's output, unchanged. `coverage.json` records 164,118,526 transparent inputs, all resolved and replayed.
- `results/highest-use-keys.json`, `results/funding-script-samples.json`: evidence for the two development-fund keys.
- `results/outliers_public_key_top3.csv`: the header and first three rows of the 25-row ranked `outliers_public_key.csv`. The full ranking and the inferred-wallet ranking hold further public keys and addresses and are not copied; their hashes are in `scan/SHA256SUMS.txt`.
- `results/outliers_public_key_labels.csv`: every row of that 25-row ranking with only its rank, signature count and label columns (`category`, `entity`, `confidence`, `source`), so the keys and addresses stay out. Cut from the file whose SHA-256 `scan/SHA256SUMS.txt` pins (`de88da21…`).
- `scan/`: the scanner source, scripts and its own README with rerun steps. Not copied: the 36 GB scan database, the 2.6 GB aggregation database, and the address label CSVs (hashes pinned).

## Rerun

Follow `scan/README.md`: build the scanner against the pinned zakura checkout, scan an archive node to height 3,615,768 with `run_scan.py`, then `summarize.py` and `inspect_top_keys.py`. The full scan takes hours and needs an archive node; it was not rerun for this directory.
