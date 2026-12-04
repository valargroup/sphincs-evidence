# Benchmarks published on the Bonsai site

The raw runs behind the parameter-set comparison in the Bonsai ZIP draft ("Custom Parameters") and its high-volume server figures. bonsai.zakura.com serves the first three as zip files and the fourth as a CSV; they are copied here unpacked and unchanged, so the ZIP can cite them at a fixed commit. Their source is valargroup/pq-transparent `site/` at `44c6835`.

| Directory or file | Served at | What it measured |
|---|---|---|
| `bonsai-7860/` | `/7860-benchmark.zip` | The proposal's signer on a Ledger Nano S Plus (fresh regular setup, then 30 signatures over USB) and on 4 x86-64 vCPUs without SHA-NI (three fresh high-volume builds, 90 signatures), with the earlier 8,100-byte profile as an interleaved control. `results.json` summarizes the CSVs. |
| `x86-slh-dsa/` | `/slh-x86-benchmark.zip` | The four SHA-2 SLH-DSA sets on the same x86-64 host, 30 signatures in each of three runs, with the proposal's high-volume signer rerun as a control. See its README. |
| `x86-lean-sha256/` | `/lean-sha256-x86-benchmark.zip` | leanSPHINCS's published 128-bit set with SHA-256 in place of Keccak-256, on the same host, with the same control. See its README. |
| `ledger-lean-sha256.csv` | `/lean-sha256-ledger.csv` | The same leanSPHINCS port on a Ledger Nano S Plus: one key, 10 signatures, each matching the host reference. |

The `bonsai-7860` runs used a signer whose signatures also carried a 48-byte hash of the message and public key, since removed from the scheme, so the signatures measured were 7,860 bytes rather than 7,812. valargroup/bonsai `docs/measurements.md` describes the run and what changed since.

## The ZIP's comparison table

Every p90 is by nearest rank. "Ledger" includes the USB transfer.

| Row | Ledger signing | Server signing | Source |
|---|---:|---:|---|
| This proposal | 23.96 s p90 | 142.7 ms p90 (regular and high-volume share the server row) | `bonsai-7860/results.json` |
| leanSPHINCS, SHA-256 | 75.99 s p90 (`sign_and_read_s`) | 508.6 ms p90 | `ledger-lean-sha256.csv`, `x86-lean-sha256/` |
| SHA2-128s | 332.4 s, one signature | 973.8 ms p90 | [`../ledger-slh-dsa-sha2`](../ledger-slh-dsa-sha2/), `x86-slh-dsa/summary.json` |
| SHA2-192s | 651.9 s, one signature | 1,734.5 ms p90 | [`../ledger-hash-alternatives`](../ledger-hash-alternatives/) `summary.txt`, `x86-slh-dsa/summary.json` |
| SHA2-128f | 16.7 s, one signature | 46.9 ms p90 | [`../ledger-hash-alternatives`](../ledger-hash-alternatives/), `x86-slh-dsa/summary.json` |
| SHA2-192f | 29.6 s, one signature | 76.5 ms p90 | [`../ledger-slh-dsa-sha2`](../ledger-slh-dsa-sha2/), `x86-slh-dsa/summary.json` |

The table's verifier-work column is modeled; see [`../bonsai-model`](../bonsai-model/).

## Limits

- **The mobile column has no raw data here.** The iPhone 16e figures (2026-12-03) are the summary in `site/evidence.json` (`mobile`), as [`../bonsai-model/site/evidence.json`](../bonsai-model/site/evidence.json) holds it: p90 signing of 26.83 ms (regular), 44.29 ms (high-volume), 161.09 ms (leanSPHINCS), 98.22 ms (SHA2-128s), 165.97 ms (SHA2-192s), 3.94 ms (SHA2-128f) and 7.23 ms (SHA2-192f). The per-signature output of the benchmark app was not found.
- The leanSPHINCS Ledger run is 10 signatures, so its p90 is the 9th of 10.
- The SLH-DSA Ledger figures are one signature each.
