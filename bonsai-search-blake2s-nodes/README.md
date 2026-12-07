# Bonsai layout search with BLAKE2s tree nodes

After Bonsai moved its tree nodes from BLAKE2b to BLAKE2s, is the layout the Bonsai ZIP draft specifies the one its search ranks first at the ZIP's 15 s limits? It is not: the search ranks it eighth or ninth, and ranks a 7,492-byte layout first, 320 bytes smaller, which signs at the limit. The chosen layout is first only while a signature must finish within about 10.3 to 10.8 s. The ZIP keeps its layout and says why; this directory is the search behind that statement.

This repeats [bonsai-search-blake2](../bonsai-search-blake2/) for the faster signer. All figures here are **modeled**. The model is fitted to measurements of one layout on one device. Every table is copied from `out.txt` or one of the `out-limits-*.txt` files.

## Sources

- `site/lab/pareto.js`, `security.js`, `profiles.js`: the search and its timing, size, verifier-work and lifetime model, copied unchanged from valargroup/pq-transparent at the commit in `COMMIT` (`81a11d0`). That repository is private; it is the source of bonsai.zakura.com.
- `site/lab/pareto-h.js`: the same file with the verifier-work count changed to match the new signer. `pareto-h.diff` is the whole change: a tree node is counted as one narrow block instead of one wide block. The search's own file still counts nodes as wide.
- `input/`: the measurement on a Ledger Nano S Plus with BLAKE2s tree nodes, ten signatures and three key setups, copied from `docs/` of valargroup/bonsai at commit `55798ebb147b4293c4d7708e15b458645a407941`.
- `tries/`: replays the same ten signatures with the reference signer's `trace` feature at that commit and prints, for each, how many randomizer and counter tries it took and how many hash calls it made. It checks each signature against Bonsai's checked-in vector. Output: `tries.csv`.
- `calib.mjs`: joins the device times with the try counts and fits the costs.
- `rerun.mjs`: runs the search for each case below.

## How the costs were fitted

The measured run: key setup 9.561729 s (median of three); signing 8.380 s at the median and 9.4647 s at the 90th percentile of ten.

With its default costs, fitted to the SHA-2 signer of an earlier draft, the search puts the chosen layout at 21.206 s and 24.792 s. Three refits:

- **A, scale-only.** Every signing cost is multiplied by 0.3818 and setup by 0.4509, so that the model gives the two measured times for the chosen layout. The relative cost of the phases stays that of the SHA-2 fit.
- **B, per-phase.** The cost of a one-time key comes from the setup time (512 keys). The costs of a randomizer try and a counter try come from a least-squares fit of the ten signing times on the replayed try counts: 0.5876 ± 0.0055 ms and 0.06652 ± 0.00039 ms, intercept 7.2922 ± 0.0068 s, residual 9.3 ms. Half the setup time is the 256 one-time keys a signature builds in the lower layers, which leaves 2.5113 s of the intercept for the 18,432 FORS leaves and the fixed cost together. B gives nearly all of it to FORS.
- **C, a check on B.** As B, but with the fixed cost of A (0.252 s) and the rest to FORS.

| Cost | Search default | A scale-only | B per-phase | C |
|---|---:|---:|---:|---:|
| Fixed, s per signature | 0.66 | 0.25197 | 0.038802 | 0.25197 |
| FORS leaf, ms | 0.56 | 0.21379 | 0.13414 | 0.12258 |
| One-time key, ms | 42.2 | 16.111 | 19.028 | 19.028 |
| Randomizer try, ms | 1.14 | 0.43521 | 0.58758 | 0.58758 |
| Counter try, ms | 0.1 | 0.038177 | 0.066521 | 0.066521 |
| Chosen setting, modelled setup | 21.206 s | 9.562 s | 9.562 s | 9.562 s |
| Chosen setting, modelled signing at the 90th percentile | 24.792 s | 9.465 s | 9.450 s | 9.450 s |

The server costs and the wide-hash weight of 1.7 are the search defaults in every case.

## Verifier work

With tree nodes counted as narrow blocks the model gives the chosen setting 650 narrow and 30 wide blocks, 701.0 weighted at 1.7. With the search's own count it is 438 and 242, 849.4 weighted. The reference verifier's trace at the commit above counts 435 chain steps and FORS leaves, 212 tree nodes, 30 wide blocks for the FORS roots and chain ends, 3 digit hashes and one message digest, which is 654 BLAKE2s and 33 BLAKE2b compressions once the public seed's block and the second block of each digit hash and of the digest are counted.

## Results

610,972,180 settings are searched in every case. "Patched" is the count with tree nodes narrow.

| Case | Settings passing | Layouts passing | Frontier layouts | Frontier, bytes | Chosen layout, rank at 2:1 |
|---|---:|---:|---:|---|---:|
| Search defaults (30 s, 25 s), either count | 38,592 | 291 | 23 | 7,792 to 8,496 | 1 |
| A, 15 s and 15 s, patched | 284,779 | 1,643 | 66 | 7,492 to 8,496 | 8 |
| B, 15 s and 15 s, patched | 277,836 | 1,819 | 74 | 7,492 to 8,496 | 9 |
| C, 15 s and 15 s, patched | 292,635 | 1,913 | 72 | 7,492 to 8,496 | 10 |
| A, 15 s and 15 s, search's own count | 284,779 | 1,643 | 65 | 7,492 to 8,496 | 9 |
| B, 15 s and 15 s, search's own count | 277,836 | 1,819 | 72 | 7,492 to 8,496 | 11 |
| C, 15 s and 15 s, search's own count | 292,635 | 1,913 | 73 | 7,492 to 8,496 | 12 |

The top of the 2:1 ranking at 15 s with the patched count. Each layout is taken at its passing setting with the least verifier work. Bytes, verifier work and cost are against the chosen setting as the ZIP specifies it (7,812 bytes, no grinding, digit sum 232, 701.0 weighted hash blocks). `q` is the lower-layer pruning, `g` the grinding bits, `s` the digit sum. Every layout shown has 53 chains.

A, scale-only:

| Layout | Bytes | Setting | Hash blocks | Signing, 90th percentile | Regular, 160 bits at | High-volume, 160 bits at | Bytes | Verifier work | 2:1 cost |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 16,9,9 15×11 q1,2 | 7,492 | g0 s234 | 679.0 | 14.98 s | 2^21.12 | 2^28.34 | -4.10% | -3.14% | -5.67% |
| 16,8,9 17×10 q0,2 | 7,612 | g1 s240 | 667.0 | 14.67 s | 2^21.26 | 2^28.11 | -2.56% | -4.85% | -4.99% |
| 16,8,9 17×10 q0,1 | 7,612 | g1 s238 | 673.0 | 14.96 s | 2^22.05 | 2^28.11 | -2.56% | -3.99% | -4.56% |
| 16,7,8 16×11 q0,1 | 7,672 | g1 s239 | 673.0 | 14.74 s | 2^21.68 | 2^28.09 | -1.79% | -3.99% | -3.79% |
| 16,9,9 19×9 q1,1 | 7,692 | g1 s239 | 675.7 | 14.38 s | 2^21.53 | 2^28.39 | -1.54% | -3.61% | -3.34% |
| 16,8,8 18×10 q1,1 (the chosen layout, 8th) | 7,812 | g0 s242 | 671.0 | 14.25 s | 2^21.48 | 2^28.78 | +0.00% | -4.28% | -2.14% |

B, per-phase:

| Layout | Bytes | Setting | Hash blocks | Signing, 90th percentile | Regular, 160 bits at | High-volume, 160 bits at | Bytes | Verifier work | 2:1 cost |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 16,9,9 15×11 q1,2 | 7,492 | g0 s234 | 679.0 | 14.79 s | 2^21.12 | 2^28.34 | -4.10% | -3.14% | -5.67% |
| 16,8,8 14×12 q1,1 | 7,492 | g1 s230 | 691.0 | 14.95 s | 2^21.27 | 2^28.08 | -4.10% | -1.43% | -4.81% |
| 16,8,9 17×10 q0,2 | 7,612 | g1 s237 | 676.0 | 14.54 s | 2^21.26 | 2^28.11 | -2.56% | -3.57% | -4.34% |
| 16,9,9 15×11 q1,1 | 7,492 | g0 s226 | 703.0 | 14.98 s | 2^21.88 | 2^28.34 | -4.10% | +0.29% | -3.95% |
| 16,8,9 17×10 q0,1 | 7,612 | g1 s234 | 685.0 | 14.70 s | 2^22.05 | 2^28.11 | -2.56% | -2.28% | -3.70% |
| 16,8,8 18×10 q1,1 (the chosen layout, 9th) | 7,812 | g0 s239 | 680.0 | 13.30 s | 2^21.48 | 2^28.78 | +0.00% | -3.00% | -1.50% |

The 7,492-byte layout passes with 0.02 s (A) or 0.21 s (B) to spare under the signing limit. Its regular signer prunes 10 bits, so it makes 1,024 randomizer tries per signature on average against the chosen layout's 512, and it builds 384 one-time keys in the lower layers for each signature against 256.

The 7,612-byte layout that the earlier repeat ranked first (16,8,9 17×10 q0,2 at g1 s231) is modelled at 11.65 s (A) or 12.17 s (B) with these costs.

### Signing limit

`out-limits-9.5-15-0.5.txt` moves the signing limit from 9.5 s to 15 s in steps of 0.5 s, with the setup limit at 15 s and the patched count. Each cell is the chosen layout's rank at 2:1, then the size of the layout ranked first.

| Signing limit, s | 9.5 | 10.0 | 10.5 | 11.0 | 11.5 | 12.0 | 12.5 | 13.0 | 13.5 | 14.0 | 14.5 | 15.0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A, rank | 1 | 1 | 1 | 2 | 4 | 4 | 5 | 6 | 6 | 7 | 8 | 8 |
| A, first | 7,812 | 7,812 | 7,812 | 7,792 | 7,612 | 7,612 | 7,612 | 7,612 | 7,612 | 7,612 | 7,492 | 7,492 |
| B, rank | 1 | 1 | 2 | 2 | 4 | 4 | 4 | 7 | 6 | 6 | 7 | 9 |
| B, first | 7,812 | 7,812 | 7,672 | 7,672 | 7,672 | 7,612 | 7,612 | 7,612 | 7,492 | 7,492 | 7,492 | 7,492 |

`out-limits-9.6-12.4-0.1.txt` repeats this in steps of 0.1 s. The largest limit with the chosen layout first is 10.8 s (A), 10.3 s (B) or 10.1 s (C). Under A it is second at 10.6 s, behind the 7,792-byte layout, and first again at 10.7 and 10.8 s.

### Digit sum

At 15 s the chosen layout's best passing digit sum on the frontier is 242 under A (signing at 14.25 s, 4.28% less verifier work than 232) and 239 under B (13.30 s, 3.00% less).

## Limits

- The timing model is fitted to one layout. Nothing here tests how well it predicts another, so a margin of 0.02 to 0.21 s under a limit is inside the model's error.
- Solving the setup time and the intercept for a cost per narrow hash call and a cost per BLAKE2b block, with a tree node priced as a chain step, gives 44.73 µs and -37.20 µs. A negative cost is not physical, so the split between hash calls is not reliable. The search does not use it: the costs it uses are pinned by the setup time, the regression and the 2.5113 s left for FORS and the fixed cost together. B and C split that remainder differently (a fixed cost of 0.04 s or 0.25 s) and rank the same layout first.
- A now misprices the phases: it puts a one-time key at 16.1 ms where the setup time alone gives 19.0 ms. B is the better fit; A is kept because the earlier repeat used both.
- Not remeasured for BLAKE2: the wide-hash weight (1.7, set for SHA-512 against SHA-256), the server costs (196 µs per one-time key, from the SHA-2 signer), and the ratio of the 90th percentile to the mean number of tries.
- The ten measured signatures took more tries than expected: 561 randomizer tries against 512 on average, and 13,600 counter tries against 12,423. B puts the 90th percentile at 9.450 s against the measured 9.465 s.

## Rerun

Node 22 or later and a Rust toolchain. `tries` needs a checkout of valargroup/bonsai at the commit above for its vectors.

```sh
(cd tries && cargo run --release -q -- /path/to/bonsai/vectors > ../tries.csv)
node rerun.mjs                              # about 10 min, writes out.txt
node rerun.mjs limits 9.5 15 0.5 patched    # about 15 min, writes out-limits-9.5-15-0.5.txt
node rerun.mjs limits 9.6 12.4 0.1 patched  # about 13 min, writes out-limits-9.6-12.4-0.1.txt
```

The timing columns of `tries.csv` (those ending in `_ns`) are laptop times and change from run to run; nothing here uses them. The run times printed in the section headings of the output files change too.
