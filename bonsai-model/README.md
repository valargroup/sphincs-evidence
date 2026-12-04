# Bonsai model figures

Which figures in the Bonsai ZIP draft come from the model rather than a measurement, and how do they reproduce? All figures here are **modeled**, not measured. Every table is copied from `out.txt`.

## Model snapshot

`site/` is a copy of the explainer's model from valargroup/pq-transparent at the commit in `COMMIT` (`44c6835`), the source of bonsai.zakura.com. That repository is private, so the files are copied here unchanged:

- `site/model.js`: the chosen layout, its two signer profiles and the SLH-DSA verifier-work formula.
- `site/lab/pareto.js`: the timing, size, verifier-work and lifetime model, and the layout search's limits (`defaults`).
- `site/lab/security.js`, `site/lab/profiles.js`: FORS security averaged over signing randomness.
- `site/evidence.json`: the measured inputs the explainer quotes, such as the key-usage counts and leanSPHINCS's verifier work.

`figures.mjs` imports them and prints `out.txt`. [`../attacker-models`](../attacker-models/) uses the same snapshot.

## Lifetimes

The chosen layout: hypertree layers 16, 8 and 8; 18 FORS trees of height 10; 53 chains with digit sum 232; no grinding. A regular signer prunes 7 bits of the top layer and 1 of each lower layer, 9 in all.

| Profile | 160 bits of FORS security up to |
|---|---:|
| Regular | 2^21.48 (2,921,574 signatures) |
| High-volume | 2^28.78 (462,274,621 signatures) |

## Real keys

Signature counts come from [`../key-lifetime-usage`](../key-lifetime-usage/) (Zcash) and [`../ethereum-key-usage`](../ethereum-key-usage/) (Ethereum), as `site/evidence.json` quotes them.

| Key | Signatures | Regular bits | High-volume bits |
|---|---:|---:|---:|
| Zcash, median key | 1 | 212.0 | 212.0 |
| Zcash, 99th percentile | 321 | 201.1 | 203.7 |
| Zcash, 99.99th percentile | 9,280 | 191.0 | 198.5 |
| Zcash, busiest key in the last 12 months | 414,148 | 173.9 | 189.5 |
| Zcash, busiest unlabelled key, whole history | 467,719 | 173.2 | 189.2 |
| Zcash, busiest key ever (development fund) | 4,171,794 | 156.8 | 182.4 |
| Ethereum, busiest unlabelled sender, whole history | 2,539,805 | 161.2 | 184.1 |
| Ethereum, busiest sender in the last 12 months (OKX Hot Wallet 5) | 7,367,942 | 151.2 | 180.5 |
| Ethereum, Ethermine mining pool | 45,658,997 | 127.4 | 173.0 |

## Security against signature count

| Profile | Signatures | Bits |
|---|---:|---:|
| Regular | 2^21.5 | 159.9 |
| Regular | 2^24 | 141.6 |
| Regular | 2^26 | 121.0 |
| High-volume | 2^28.8 | 159.9 |
| High-volume | 2^30 | 153.8 |

The yearly forgery odds at these counts are in [`../attacker-models`](../attacker-models/).

## Ledger timing model

Constants fitted to device runs (see [`../fors-sizing`](../fors-sizing/) for the fit): 0.66 s per signature, 0.56 ms per FORS leaf, 42.2 ms per one-time key, 1.14 ms per randomizer try, and an assumed 0.1 ms per counter try.

| Quantity | Model |
|---|---:|
| Regular key setup, 2^9 top keys | 21.21 s |
| The whole 2^16-key top tree, if a Ledger built it | 45 min |
| Regular signing, 90th percentile | 24.79 s |
| Randomizer tries per signature | 512 on average, 0.58 s |
| Counter tries per layer | 1 in 4,141 meets the digit sum and the zero bit; 1.24 s over 3 layers |

The measured values are in [`../site-benchmarks/bonsai-7860`](../site-benchmarks/bonsai-7860/) and valargroup/bonsai `docs/measurements.md`.

## Verifier work

Counted in hash blocks, a SHA-512 block weighing 1.7 SHA-256 blocks. The SLH-DSA sets use FIPS 205's parameters (`fips205` and `slhVerifierBlocks` in `site/model.js`). leanSPHINCS's figure is the Keccak-f permutation count of its published 128-bit set, from `site/evidence.json`.

| Parameter set | Blocks | Relative |
|---|---:|---:|
| This proposal | 849 | 1.0× |
| leanSPHINCS | 515 | 0.6× |
| SHA2-128s | 2,339 | 2.8× |
| SHA2-192s | 3,388 | 4.0× |
| SHA2-128f | 6,554 | 7.7× |
| SHA2-192f | 9,570 | 11.3× |

## Limits

- The x86-64 constants (196 µs per one-time key on one core without SHA-NI, 62 µs with it, and a 3.9× speedup on 4 vCPUs) are in the model as measured, but their raw data was not found. The 4-vCPU key setup they predict (3.23 s) agrees with the measured 3.13 s in [`../site-benchmarks/bonsai-7860`](../site-benchmarks/bonsai-7860/).
- The width-16 verifier measurement in `site/evidence.json` (1.33–1.36×) has no raw data here either.
- The layout search itself (610,972,180 settings, filtered to 38,592) is not rerun here; it runs in the browser at [bonsai.zakura.com/lab](https://bonsai.zakura.com/lab/#search) from the same `site/lab/pareto.js`.

## Rerun

```sh
node figures.mjs > out.txt
```

Node 22 or later, under a second.
