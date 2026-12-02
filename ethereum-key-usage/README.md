# Ethereum key lifetime usage

How many signatures does one Ethereum sending key make over its life? The Ethereum counterpart of [key-lifetime-usage](../key-lifetime-usage/), measured from every Mainnet transaction from genesis through 2026-11-30 (block 26,531,541). Run 2026-12-02.

An externally owned account is one secp256k1 key, and every transaction it sends carries one signature from it. So the signatures a key has made are the transactions it has sent, failed ones included.

## Summary

Unweighted nearest-rank percentiles over sending keys (`results/percentiles.csv`):

| Window | Keys | P50 | P90 | P99 | P99.9 | P99.99 | Maximum |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lifetime, to 2026-11-30 | 328,400,637 | 2 | 9 | 99 | 691 | 4,746 | 45,658,997 |
| Trailing 12 months, 2025-12-01 to 2026-11-30 | 93,518,191 | 1 | 6 | 78 | 385 | 3,784 | 7,367,942 |

Keys at or above a signature budget (same file):

| Window | 2^10 | 2^16 | 2^20 | 2^26 |
|---|---:|---:|---:|---:|
| Lifetime | 201,808 | 2,595 | 158 | 0 |
| Trailing 12 months | 29,609 | 655 | 25 | 0 |

No key has reached 2^26 signatures.

Busiest keys (`results/top_senders_cited.csv`):

| Ranking | Rank | Signatures | Who (Blockscout labels) |
|---|---:|---:|---|
| Lifetime | 1 | 45,658,997 | Ethermine (mining pool) |
| Lifetime | 2 | 18,915,339 | Binance 14 (exchange hot wallet) |
| Lifetime | 3 | 18,032,898 | Crypto.com 2 (exchange hot wallet) |
| Lifetime | 18 | 6,629,712 | jaredfromsubway.eth (MEV bot): busiest that is not an exchange, custodian, miner or fund |
| Lifetime | 46 | 2,539,805 | No label: busiest unlabelled key |
| Trailing 12 months | 1 | 7,367,942 | OKX Hot Wallet 5 (exchange) |
| Trailing 12 months | 2 | 4,398,873 | Binance 14 (exchange hot wallet) |
| Trailing 12 months | 3 | 2,857,969 | Binance 15 (exchange hot wallet) |
| Trailing 12 months | 7 | 2,012,618 | Titan Builder (MEV block builder): busiest that is not an exchange, custodian, miner or fund |
| Trailing 12 months | 16 | 1,516,783 | No label: busiest unlabelled key |

Among keys still active in the trailing year, every key above rank 46 by lifetime count, and above rank 16 by trailing-year count, carries a label. The busiest keys outside exchanges, custodians, miners and funds are MEV builders and bots, bridge solvers and relayers; the unlabelled ones sign thousands of times a day and are automated services too, not individual users. P99.99 is a better guide to the heaviest individual users.

## Method

- **Lifetime, from nonces.** A transaction's nonce is the number of transactions its sender had sent before it. So the number of transactions with nonce k equals the number of keys that signed at least k + 1 times, and the whole lifetime distribution follows from a histogram of the nonce column alone. Percentiles are nearest-rank on that distribution.
- **Trailing 12 months, exact.** Transactions in the window are grouped by sender and counted.
- **Busiest keys.** For keys active in the window, the lifetime count is their highest nonce plus one, which is exact. For keys that have stopped sending, the highest nonce seen on the 15th of every month before the window is a lower bound; a key with millions of signatures sends on most days, so it appears in those samples.
- **Labels.** The 100 busiest keys of each ranking were looked up in the Blockscout metadata service on 2026-12-02. A label is evidence of association, not proof, and a missing label does not mean an individual.

## Limits

- **Coverage is complete.** The blocks table has every block from 1 to 26,531,541 once, and its per-block transaction counts add up to 3,880,964,817, exactly the number of transactions read (`results/coverage.json`). Block 0 holds no transactions.
- **Delegation nonces.** Since the Pectra upgrade (May 2025) a key can sign an authorization to delegate its account, and each authorization uses up one of its nonces without a transaction of its own. Those nonces are missing from the histogram, so a few keys are counted one step lower than their true count; the histogram rises instead of falling at 20,443 places, against 328,400,637 keys. In the trailing window 773,035 keys (0.8%) have such gaps, 2,633,632 missing nonces in all. Authorizations are signatures too, so for those keys the nonce is the better count.
- **Other signatures are not counted.** Signatures that never reach the chain as a transaction (off-chain messages, permits, smart-account user operations signed by a key that is not the sender) are invisible here. As with the Zcash scan, future use is unobservable.
- **One key per sender.** An Ethereum address belongs to exactly one key, so keys and sending addresses are the same population. Zcash counts differ here: one Zcash key can sign for several addresses.

## Sources

| Source | Version | Used for |
|---|---|---|
| [AWS Public Blockchain Data](https://registry.opendata.aws/aws-public-blockchain/), `s3://aws-public-blockchain/v1.0/eth/` | Object listings as read on 2026-12-02: `scan/transactions_keys.txt`, `scan/blocks_keys.txt` | Transactions (`from_address`, `nonce`, `transaction_type`) and blocks (`number`, `transaction_count`) |
| [Blockscout metadata service](https://metadata.services.blockscout.com/api/v1/metadata) | Queried 2026-12-02 | Address labels for the busiest keys |
| `scan/eth_usage.py` | `scan/SHA256SUMS.txt` | Listing, download, aggregation, labels |
| Python 3.12.3, DuckDB 2.0.1, pyarrow 26.0.1 | | Runtime |

## Files

- `results/percentiles.csv`, `results/coverage.json`: the script's output, unchanged.
- `results/top_senders_cited.csv`: the header and the rows cited above, from the script's 300-row `top_senders.csv` (top 100 of each ranking). The full ranking holds further addresses and is not copied; its hash is in `scan/SHA256SUMS.txt`, with the run log's.
- `scan/eth_usage.py`: the script. `scan/transactions_keys.txt` and `scan/blocks_keys.txt`: every dataset object and its size, as listed for the run.

## Rerun

On a machine with fast access to AWS us-east-2 (the run used an 8 vCPU, 32 GB DigitalOcean droplet in nyc3; the whole run took about 15 minutes and 27 GB of disk):

```bash
uv venv --python 3.12 venv
uv pip install --python venv duckdb==2.0.1 pyarrow==26.0.1
venv/bin/python scan/eth_usage.py work all --workers 48
```

`all` lists the dataset, downloads only the needed columns to `work/`, and aggregates into `work/results/`. The dataset keeps growing, so a fresh listing adds later days; the end date is fixed in the script (`END`), and the listings in `scan/` record the exact objects of this run. No sign-in is needed.
