# Bonsai layout search with BLAKE2 costs

Is the layout the Bonsai ZIP draft specifies still the one its search ranks first, once the hardware-wallet limits are the ZIP's 15 s and the Ledger costs are those of the BLAKE2 signer? It is not: the search then ranks a 7,612-byte layout first, 200 bytes smaller, which signs at the limit. The ZIP keeps its layout and says why; this directory is the search behind that statement.

All figures here are **modeled**. The model is fitted to measurements of one layout on one device. Every table is copied from `out.txt`, `out-limits.txt` or `out-weights.txt`.

## Sources

- `site/lab/`: the search and its timing, size, verifier-work and lifetime model, copied unchanged from valargroup/pq-transparent at the commit in `COMMIT` (`81a11d0`). That repository is private; it is the source of bonsai.zakura.com, where the same search runs in the browser.
- `input/`: the BLAKE2 measurement on a Ledger Nano S Plus, ten signatures and three key setups, copied from `docs/` of valargroup/bonsai at commit `a0d7ec57a30cb14848a924ff50327aeedf23703f`.
- `tries/`: replays the same ten signatures with the reference signer's `trace` feature and prints, for each, how many randomizer and counter tries it took and how many hash calls it made. It checks each signature against Bonsai's checked-in vector. Output: `tries.csv`.
- `calib.mjs`: joins the device times with the try counts and fits the costs.
- `rerun.mjs`: runs the search for each case below.

## How the costs were fitted

The measured run: key setup 9.597578 s (median of three), signing 12.123146 s at the 90th percentile of ten.

The search was first run with its own defaults: limits of 30 s for setup and 25 s for signing, and Ledger costs fitted to the SHA-2 signer of an earlier draft. Those costs put the chosen layout at 21.206 s and 24.792 s. Two refits to the BLAKE2 run:

- **Scale-only.** Every signing cost is multiplied by 0.4890 and setup by 0.4526, so that the model gives the two measured times for the chosen layout. The relative cost of the phases stays that of the SHA-2 fit.
- **Per-phase.** The cost of a one-time key comes from the setup time (512 keys). The costs of a randomizer try and a counter try come from a least-squares fit of the ten signing times on the replayed try counts: 0.5909 ± 0.0025 ms and 0.06652 ± 0.00020 ms, intercept 10.193 ± 0.003 s, residual 4.5 ms. The cost of a FORS leaf and the fixed cost come from solving two equations, the setup time and that intercept, against the reference signer's hash counts, which gives 39.19 µs per short hash call and 212.64 µs per wide hash block.

| Cost | Search default | Scale-only | Per-phase |
|---|---:|---:|---:|
| Fixed, s per signature | 0.66 | 0.32274 | 0.034213 |
| FORS leaf, ms | 0.56 | 0.27384 | 0.29081 |
| One-time key, ms | 42.2 | 20.636 | 19.099 |
| Randomizer try, ms | 1.14 | 0.55746 | 0.59095 |
| Counter try, ms | 0.1 | 0.0489 | 0.066516 |

The server costs and the wide-hash weight of 1.7 are the search defaults in every case.

## Results

| | Search defaults (30 s, 25 s) | Scale-only, 15 s and 15 s | Per-phase, 15 s and 15 s |
|---|---:|---:|---:|
| Settings searched | 610,972,180 | 610,972,180 | 610,972,180 |
| Settings passing | 38,592 | 102,703 | 108,847 |
| Layouts passing | 291 | 721 | 768 |
| Frontier layouts | 23 | 43 | 46 |
| Frontier, bytes | 7,792 to 8,496 | 7,612 to 8,496 | 7,612 to 8,496 |
| Chosen layout, rank at 2:1 | 1 | 4 | 4 |
| Chosen setting, modelled setup | 21.206 s | 9.598 s | 9.598 s |
| Chosen setting, modelled signing at the 90th percentile | 24.792 s | 12.123 s | 12.355 s |

With the default costs and only the limits changed to 15 s, no setting passes.

The top of the 2:1 ranking at 15 s. Each layout is taken at its passing setting with the least verifier work. Bytes, verifier work and cost are against the chosen setting as the ZIP specifies it (7,812 bytes, no grinding, digit sum 232, 849.4 weighted hash blocks). `q` is the lower-layer pruning, `g` the grinding bits, `s` the digit sum.

Scale-only:

| Layout | Bytes | Setting | Hash blocks | Signing, 90th percentile | Regular, 160 bits at | Bytes | Verifier work | 2:1 cost |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| 16,8,9 17×10 q0,2 | 7,612 | g1 s231 | 836.1 | 14.92 s | 2^21.26 | -2.56% | -1.57% | -3.34% |
| 16,7,8 18×10 q0,1 | 7,792 | g2 s238 | 829.7 | 14.92 s | 2^21.64 | -0.26% | -2.32% | -1.42% |
| 16,9,9 19×9 q1,1 | 7,692 | g0 s228 | 852.2 | 14.41 s | 2^21.32 | -1.54% | +0.33% | -1.37% |
| 16,8,8 18×10 q1,1 (the chosen layout) | 7,812 | g0 s239 | 828.4 | 14.96 s | 2^21.48 | +0.00% | -2.47% | -1.24% |

Per-phase:

| Layout | Bytes | Setting | Hash blocks | Signing, 90th percentile | Regular, 160 bits at | Bytes | Verifier work | 2:1 cost |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| 16,8,9 17×10 q0,2 | 7,612 | g1 s231 | 836.1 | 14.93 s | 2^21.26 | -2.56% | -1.57% | -3.34% |
| 16,9,9 19×9 q1,1 | 7,692 | g0 s233 | 837.2 | 14.90 s | 2^21.32 | -1.54% | -1.44% | -2.25% |
| 16,7,8 18×10 q0,1 | 7,792 | g2 s236 | 835.7 | 14.57 s | 2^21.64 | -0.26% | -1.61% | -1.06% |
| 16,8,8 18×10 q1,1 (the chosen layout) | 7,812 | g0 s237 | 834.4 | 14.50 s | 2^21.48 | +0.00% | -1.77% | -0.88% |

The 7,612-byte layout in full, from `out-limits.txt`: it passes with 0.08 s (scale-only) or 0.07 s (per-phase) to spare under the signing limit, a regular key reaches 160 bits at 2^21.26 signatures and a high-volume key at 2^28.11, and a regular signer makes 1,024 randomizer tries per signature on average. The chosen layout: 2.88 s or 2.65 s to spare, 2^21.48 and 2^28.78, 512 tries.

### Rate and weight

With the default limits the chosen layout is first at any rate up to 6.116:1, where the 7,792-byte layout overtakes it. At 15 s it is first only below 0.363:1 (scale-only) or 0.080:1 (per-phase), and at every rate from 1:1 to 10:1 the 7,612-byte layout is first.

`out-weights.txt` repeats the ranking with the wide-hash weight from 1.0 to 2.5. With the default limits the chosen layout is first at 2:1 for every weight. At 15 s it is third or fourth for every weight, with either fit.

### Signing limit

`out-limits.txt` moves the signing limit from 12.25 s to 15 s in steps of 0.25 s, with the setup limit at 15 s. The chosen layout's rank at 2:1:

| Signing limit, s | 12.25 | 12.50 | 12.75 | 13.00 | 13.25 | 13.50 | 13.75 | 14.00 | 14.25 | 14.50 | 14.75 | 15.00 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Scale-only | 1 | 1 | 1 | 2 | 1 | 1 | 1 | 2 | 3 | 4 | 4 | 4 |
| Per-phase | 1 | 1 | 1 | 1 | 2 | 2 | 3 | 3 | 4 | 3 | 4 | 4 |

Where it is second at 13.00 to 13.50 s, the 7,792-byte layout is ahead by less than 0.005%.

## Limits

- The timing model is fitted to one layout. Nothing here tests how well it predicts another, so a margin of 0.08 s under a limit is inside the model's error.
- In the per-phase fit, the fixed cost and the FORS leaf cost come from two equations in two unknowns. There is no spare measurement to check them, and the transfer time over USB is folded into the hash costs.
- Not remeasured for BLAKE2: the wide-hash weight (1.7, set for SHA-512 against SHA-256), the server costs (196 µs per one-time key, from the SHA-2 signer), and the ratio of the 90th percentile to the mean number of tries.
- The measured 12.123 s is the ninth of ten signatures. Those ten averaged 11,598 counter tries against an expected 12,423; the per-phase fit puts the 90th percentile at 12.355 s.
- The model counts 849.4 weighted hash blocks for a verification: 438 short and 242 wide at 1.7. The reference verifier's trace counts 435 short hash calls, 3 digit hashes, 242 wide blocks and one message digest.

## Rerun

Node 22 or later and a Rust toolchain. `tries` needs a checkout of valargroup/bonsai at the commit above for its vectors.

```sh
(cd tries && cargo run --release -q -- /path/to/bonsai/vectors > ../tries.csv)
node rerun.mjs            # about 30 s, writes out.txt
node rerun.mjs limits     # about 4 min, writes out-limits.txt
node rerun.mjs weights    # about 6 min, writes out-weights.txt
```

The timing columns of `tries.csv` (those ending in `_ns`) are laptop times and change from run to run; nothing here uses them.
