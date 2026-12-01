# SP1 signature aggregation

At what batch size does one SP1 proof that a batch of signatures verifies take fewer bytes than the signatures themselves? Measured 2026-11-29 on an Apple Silicon Mac (the Slack summary names it as the M4). The signature is an experimental 192-bit mixed SHA-2 profile (Ledger "Fast B" FORS 18×9, retained heights 8/5/6/6), with base-8 or base-4 Winternitz chains. It is not the 160-bit 15×10 profile the ZIP proposes. This is the "separate SP1 experiment" in the ZIP draft's "What would it cost to prove signature verification?" section.

## Summary

Copied from `summary.txt`, which `summarize.py` prints from `measurements/`.

| Base | Signature | Batch | Raw signatures, framed | Proof, framed | Bytes saved |
|---|---:|---:|---:|---:|---:|
| 8 | 11,200 B | 113 | 1,265,939 | 1,272,606 | -6,667 |
| 8 | 11,200 B | **114** | 1,277,142 | 1,272,606 | **4,536** |
| 8 | 11,200 B | 90 | 1,008,270 | 1,272,606 | -264,336 |
| 4 | 14,272 B | 89 | 1,270,475 | 1,272,606 | -2,131 |
| 4 | 14,272 B | **90** | 1,284,750 | 1,272,606 | **12,144** |

- Base 8 first saved bytes at 114 signatures, base 4 at 90. Both neighbours below were measured and lost bytes.
- "Framed" charges a CompactSize length prefix per raw signature (11,203 bytes per base-8 authorization) and one for the whole serialized proof. `bytes_saved` in `batches.jsonl` is raw minus proof, both framed; the script checks that.
- The compressed proof was 1,272,601 bytes unframed at every batch size measured (2, 89, 90, 113, 114).
- SP1 accelerated SHA-256 and ran SHA-512 in software: every core-proof record in `pairs.jsonl` shows `SHA_COMPRESS` and `SHA_EXTEND` syscalls equal to the SHA-256 count below, and the guest uses RustCrypto `sha2` for SHA-512 on RV64.

Supporting figures, same files:

| | Base 4 | Base 8 | Source |
|---|---:|---:|---|
| Compressions per verification (SHA-256, SHA-512) | 603, 276 | 743, 252 | `counts.jsonl`, 6 vectors per base, all equal |
| Median single-signature core proof, 5 measured pairs | 36.88 s | 36.46 s | `pairs.jsonl`, pilot pair excluded |
| Compressed proof check at 90 signatures (one observation) | 39.0 ms | 37.3 ms | `batches.jsonl` |
| Native verification of 90 signatures, median of 15 | 10.6 ms | 11.9 ms | `direct-90.csv` |

Limits:

- One observation per batch size. Proving times (40 to 52 minutes at the crossover sizes) come from a workstation, not an isolated host.
- The byte accounting is a proposal: it assumes the key, message, count and order are derivable from transaction data and the guest verification key is pinned by protocol. Extra on-chain data for the aggregate would move the crossover up.
- Nothing here measures the proposed 8,236-byte 160-bit signature.

## Sources

| Source | Commit | Used for |
|---|---|---|
| [valargroup/ledger-pq-bench](https://github.com/valargroup/ledger-pq-bench), branch `roman/mac/codex/risc0-signature-batches` | `7bacf75` | Guest, host, scripts and `stark/measurements/` |
| SP1 / cargo-prove | 6.10.0 | Prover, default core FRI settings, KoalaBear |
| RustCrypto `sha2` | 0.10.9 (`e48b656`) | Guest hashing |

Commit `7bacf75` is on branch `roman/mac/codex/risc0-signature-batches` of valargroup/ledger-pq-bench (pushed 2026-12-01). `source/` is a copy of that commit's `stark/` directory (`git archive 7bacf75 stark`), minus `measurements/`, which is `measurements/` here, byte for byte. The guest builds on the Ledger benchmark's parameters at `e7c8f97` in the same repository, which `source/` does not include. `source/README.md` describes the method and rerun commands.

## Files

- `measurements/batches.jsonl`: one line per aggregate proof (base, count, proof and witness sizes, proving and verification time, peak RSS, thread settings).
- `measurements/pairs.jsonl`: single-signature SP1 core proofs, one pilot pair and five measured pairs.
- `measurements/counts.jsonl`: SHA-256 and SHA-512 compressions per verification, from an independent Python verifier using OpenSSL single-block transforms.
- `measurements/direct-90.csv`: native verification time of the same 90 signatures, 15 warm passes per base.
- `summarize.py`, `summary.txt`: every number above.

## Prover throughput assumptions (not measured)

The ZIP's modeled prover times are assumptions, not measurements from this experiment or any named prover, field or machine.

| Primitive | Assumed rate | Source |
|---|---:|---|
| Keccak-f permutation | 500,000 per second | `HOST_RATE` in `scripts/scheme.py` of [valargroup/sphincs.art](https://github.com/valargroup/sphincs.art) `main` at `dc44711` (line 571), introduced in `2d919c8` |
| SHA-256 compression | 750,000 per second | same line |
| BLAKE2s compression | 1,000,000 per second | same line |
| SHA-512 compression | 2.5 times the cost of one SHA-256 compression | Working assumption agreed in Slack, no measurement |

The code comment on that line calls them hashes per second a STARK prover proves; no prover, field or hardware is named. Discussion: [throughput assumptions](https://zcashzcaloors.slack.com/archives/C0CCHTDDM27/p1793198898869819), [SHA-512 estimate](https://zcashzcaloors.slack.com/archives/C0CCHTDDM27/p1795998292433499), [SP1 batch results](https://zcashzcaloors.slack.com/archives/C0CCHTDDM27/p1795993283301089).
