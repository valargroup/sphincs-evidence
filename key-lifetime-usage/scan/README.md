# Historical transparent signatures in Zcash

The study is pinned to Mainnet block 3,615,768, independently verified as
`0000000000cc551ca853dc8117dfc2d1ccfbe7c861f3ca8d2edd15c47d54f1cc` at 02:13:20 UTC
on November 27, 2026. The target dataset starts at genesis. The archive node
serves each block with `getblock(height, 0)`.

## Reproduce the scan

Use a Rust toolchain compatible with the supplied lockfile, system SQLite 3.35
or newer, Python 3.10 or newer, and an archive RPC reachable from your machine.
The adjacent Zakura checkout was pinned at
`eb42fe72b516a715df39bd480cb658fefa1ae912` for this study. Build from this directory.

```sh
cargo fmt --check
cargo test --locked --release
cargo build --locked --release
target/release/zcash-transparent-signature-study protocol-recipients 3615768 > protocol-recipients.txt
```

For an archive that serves RPC on loopback only, run this after verifying SSH
reachability. Set `archive_host` to the authorized SSH destination.

```sh
RAYON_NUM_THREADS=4 python3 run_scan.py \
  --host "$archive_host" --publisher-guard --compact --jobs 2 \
  --binary target/release/zcash-transparent-signature-study \
  --db study.sqlite --last 3615768
```

For a scratch archive reachable on local loopback, use `--port` with the local
RPC port. The SSH route makes batches on the archive host and transports raw
binary blocks. The publisher guard pauses new batch reads while the publisher
is active or measurable host I/O pressure exceeds its threshold. The scanner
records each block hash and verifies the linkage to its predecessor. A restart
reads the last committed height and continues with its successor.

With `--compact`, blocks in known Sapling and NU5 wire formats omit complete
transactions that have no transparent inputs or outputs. The original header,
total transaction count, and bytes of every retained transaction are preserved.
Unrecognized layouts and periodic anchor heights travel in full. Run
`check_compaction.py` against raw archive fixtures to compare the complete
transparent transaction bytes and header hashes before and after compaction.

## Reproduce the tables

```sh
python3 summarize.py --db study.sqlite --output results \
  --labels published-labels.csv --protocol-recipients protocol-recipients.txt
```

`monitor_scan.py` can check the independent block hashes in `verify-samples.tsv`
and run this command when an owned `bounded-run` scan passes. It can issue a
desktop notification on completion, failure, or a prolonged pause. The final
summarizer requires the independently verified cutoff and full spend replay
coverage. For a prefix smoke test use a separate output directory and an explicit
`--cutoff` with `--partial`.

The table's address count and member address fields refer to P2PKH addresses.
The following steps reproduce the separate evidence for the two busiest keys,
including the earlier payment scripts they spent and the ZIP 214 attribution.

```sh
python3 inspect_top_keys.py --study study.sqlite --aggregation results/aggregation.sqlite \
  --output results/highest-use-keys.json
python3 verify_funding_samples.py --host "$archive_host" results
python3 refine_funding_attribution.py results
```

## Definitions

- Each input resolves to a previously created transparent output. The scanner
  replays the spending and funding scripts with the spend height's signature
  rules and records successful ECDSA signature checks. Failed candidate-key
  checks in multisig contribute zero signatures. Repeated identical successful
  checks within an input contribute one observation.
- A distinct signature is the combination of a normalized secp256k1 public
  point, the signing digest, and the canonical low-s ECDSA signature. Separate
  confirmed input observations of that combination are reported as repeats.
  The chain measures confirmed signatures through the cutoff. Signing attempts,
  off-chain signatures, and future key use are unobservable.
- The three populations are public keys, standard single-key transparent
  addresses, and wallet estimates based on addresses spent together. Shared
  script spends contribute to public-key results. Address and wallet statistics
  use P2PKH inputs. A co-spend cluster can join several participants or split one
  operator across multiple clusters.
- All percentiles are unweighted nearest ranks among members with at least one
  signature in the reported window. The mature cohort uses lifetime counts for
  members first observed signing at least a year before the cutoff. Trailing
  results count signatures observed in that year.
- Names require a sourced public address label or repeated consistent evidence
  from coinbase tags and directly spent reward outputs. Protocol subsidy
  recipients are excluded from miner rewards. Pool tags and cluster membership
  are evidence of association. Conflicting or unsupported names remain unknown.

The outputs are `report.md`, `percentiles.csv`, `outliers_public_key.csv`,
`outliers_inferred_wallet.csv`, and `coverage.json`.

## Verification evidence

- The first 16,384 consecutive blocks produced 1,409,510 transparent inputs.
  All previous outputs resolved and every spend script replayed.
- Raw block hashes from genesis and five additional heights matched Blockchair.
  The current anchors and their provenance are in `verify-samples.tsv`.
- A confirmed Sprout P2SH spend at height 22,741 was verified byte-for-byte by an
  isolated local zcashd C++ script interpreter. The study's instrumented
  interpreter recorded two matching signers for that input. The external
  reference check can be repeated using `legacy_verify.py`.
- The cutoff block replayed one v5 single-signature spend and one v6
  two-signature spend using archive-sourced previous transactions.
- The compaction check compared 9,425 archived blocks with their compact
  representations. Their retained transactions, headers, and original sizes and
  transaction counts matched. The targeted historical fixtures saved 92% of
  transmitted bytes. The sparsely sampled newer range saved less.
- Four synthetic tests check ordinary spends, multisig, repeated signatures,
  both public-key encodings, and ordering across parallel verification.

[Zcash protocol specification](https://zips.z.cash/protocol/protocol.pdf)
· [Address clustering research](https://www.usenix.org/conference/usenixsecurity18/presentation/kappos)
· [Mining pool attribution](https://zcashinfo.com/learn/pool-attribution/)
