# Historical Zcash transparent signatures

Observed 3,615,769 consecutive Mainnet blocks ending at height 3,615,768 on 2026-11-27T02:13:20+00:00. Resolved 164,118,526 transparent inputs and replayed 164,118,526 spend scripts.

| Population | Window | Members | p50 | p90 | p99 | Maximum |
|---|---|---:|---:|---:|---:|---:|
| Public key | Observed lifetime | 9,306,377 | 1 | 4 | 321 | 4,171,794 |
| Public key | Trailing 12 months | 767,999 | 1 | 3 | 62 | 414,148 |
| Public key | Lifetime, mature members | 8,575,655 | 1 | 5 | 345 | 4,171,794 |
| Address | Observed lifetime | 8,461,100 | 1 | 5 | 342 | 864,078 |
| Address | Trailing 12 months | 727,601 | 1 | 3 | 58 | 163,550 |
| Address | Lifetime, mature members | 7,769,578 | 1 | 6 | 367 | 864,078 |
| Inferred wallet | Observed lifetime | 4,147,338 | 1 | 3 | 140 | 31,412,658 |
| Inferred wallet | Trailing 12 months | 419,064 | 1 | 4 | 68 | 163,550 |
| Inferred wallet | Lifetime, mature members | 3,745,227 | 1 | 3 | 153 | 31,412,658 |

The budget exceedance counts and repeat counts are in [percentiles.csv](percentiles.csv).

## Outliers

- Public key top 25 contained 1 exchange, 9 miner or mining pool, 2 other identified entity, 13 unknown. [Ranked CSV](outliers_public_key.csv)
- Inferred wallet top 25 contained 5 miner or mining pool, 20 unknown. [Ranked CSV](outliers_inferred_wallet.csv)

Wallet estimates group single-key addresses spent together and can combine several participants or split one operator. Signatures are counted only when observed in confirmed transparent spends. Off-chain signing and future key use are unobservable.

## Why the two busiest keys stand out

The two keys with 4,171,794 and 4,161,808 signatures signed 4,137,787 inputs together. More than 99.95% of each key's signatures spent outputs at three recipient addresses designated for Major Grants, the Zcash Foundation, and the Financial Privacy Fund / Zcash Community Grants. [ZIP 214 recipient addresses](https://zips.z.cash/zip-0214)

A chain sample verifies the keys in a 2-of-3 redeem script. [Signature and address counts](highest-use-keys.json) · [Redeem script samples](funding-script-samples.json)
