# FORS sizing and the layout search

How the proposal's FORS (16 trees of height 9, 8 grinding bits) and its hypertree were chosen: a timing model fitted to Ledger runs, a screen of every layout in the search space against the three limits, and the FORS shapes that fit the signing time left over. Timings are **modeled** from the fitted constants; security is **modeled** with the parameter study's FORS formula.

## The limits

1. At least 132 bits of FORS security after one key signs 2^26 messages, for 99.9% of signing histories.
2. Key setup under 40 s on a Ledger Nano S Plus.
3. 90% of signatures within 20 s on the same device.

## Summary

Signing rebuilds every leaf of the FORS instance the message selects, and nothing can be cached because each signature lands on a different instance. So FORS time grows with trees × 2^height. With the chosen hypertree (layers 9, 6, 7, 7), the 20 s budget leaves about 5.8 s for FORS and grinding:

20 s − 0.66 s fixed − 320 lower-layer one-time keys × 42.2 ms (13.5 s) = 5.8 s

FORS shapes that reach 132 bits on that hypertree, smallest first (from `search_output.txt`):

| FORS bytes | Shape | Grinding bits | Leaves | FORS + grinding at p90 | Signing p90 | Fits 20 s |
|---:|---|---:|---:|---:|---:|---|
| 2,880 | 12×11 | 10 | 24,576 | 16.4 s | 30.6 s | No |
| 3,080 | 14×10 | 7 | 14,336 | 8.4 s | 22.5 s | No |
| 3,120 | 13×11 | 1 | 26,624 | 14.9 s | 29.1 s | No |
| **3,200** | **16×9** | **8** | **8,192** | **5.3 s** | **19.4 s** | **Yes** |

16×9 is the smallest FORS that fits. The device measured the chosen layout at 19.68 s at the 90th percentile over 30 signatures ([measurements](https://github.com/valargroup/pq-transparent-hash-scheme/blob/0c02ff2/docs/measurements.md)), against the 19.4 s predicted.

## Layout search

The search covers Winternitz widths 4, 8 and 16; 3 to 5 layers; top heights 6 to 10; lower heights 3 to 9 (as unordered sets, since order changes nothing); and 10 to 31 FORS trees of height 7 to 11. Each layout gets the fewest grinding bits, at most 12, that reach 132 bits.

| Step | Layouts |
|---|---:|
| Enumerated | 531,300 |
| Set up in under 40 s | 460,460 |
| Reach 132 bits with at most 12 grinding bits | 276,542 |
| Sign within 20 s at the 90th percentile | 38,703 |

Smallest survivor at each width:

| Width | Size | Layers | FORS | Grinding | Bits | Setup | Signing p90 |
|---:|---:|---|---|---:|---:|---:|---:|
| 4 | 9,492 B | 10, 7, 7 | 19×10 | 6 | 132.7 | 32.6 s | 19.9 s |
| 8 | 8,136 B | 9, 6, 7, 7 | 16×9 | 8 | 132.4 | 21.6 s | 19.4 s |
| 16 | 7,276 B | 9, 5, 6, 6 | 16×10 | 8 | 132.5 | 30.2 s | 19.9 s |

Width 16 is ruled out by the proposal's 2:1 bandwidth-to-verifier rate, not by these limits. The next width-8 survivors are 8,196 B (15×10, layers 9, 6, 6, 6, 9 grinding bits, 132.7 bits, 18.7 s) and 8,316 B (17×9, layers 9, 6, 6, 7, 7 grinding bits).

## Timing model

`fit.py` fits four constants to the median signing time of 18 Ledger Nano S Plus runs in `calibration.csv`:

| Constant | Value |
|---|---:|
| Fixed per signature | 0.66 s |
| Per FORS leaf | 0.560 ms |
| Per lower-layer one-time key, width 8 | 42.2 ms |
| Per grinding try | 1.14 ms |

The 18 medians are copied from the fit script used during the study; each row's own device run (commit and timings file) was not traced, so `calibration.csv` records layouts and medians only. Per-run timing files for most measured layouts are in [valargroup/pq-transparent](https://github.com/valargroup/pq-transparent) `catalog/runs` at `3c4469f`. The largest residual is 0.64 s. Key setup is the top layer's one-time keys at the same per-key cost. Width 16 uses 59 ms per one-time key, measured separately. Width 4 was never measured; `search.mjs` uses 31.8 ms, a linear extrapolation from widths 8 and 16 by hash-chain steps. Any value under 39 ms gives the same setup step, and no width-4 layout comes close to the smallest sizes. The 90th percentile of grinding tries is taken as 2.3 times the mean.

## Differences from the draft ZIP

The draft's search summary was produced with an earlier copy of the security model whose script was not kept. Rerun with the parameter study's model, the first two steps match exactly and the rest differ:

- 214,580 layouts reaching 132 bits in the draft, 276,542 here; 35,660 meeting all limits in the draft, 38,703 here.
- The draft's smallest width-16 survivor is 7,376 B; here it is 7,276 B.
- The draft says the next width-8 layout is 180 B larger; here it is 60 B larger (8,196 B). That layout was measured on the device with 6 grinding bits (about 17.4 s), not with the 9 it needs.

The chosen layout is the smallest width-8 survivor in both.

## Files

- `search.mjs`, `search_output.txt`: the layout search, the chosen-hypertree FORS table, and their output (Node 18 or later, standard library only, a few seconds). The security function is copied from the parameter study, [valargroup/pq-transparent](https://github.com/valargroup/pq-transparent) `site/lab/security.js` at `3c4469f`.
- `fit.py`, `fit_output.txt`, `calibration.csv`: the timing fit, its output, and the 18 runs (Python 3 standard library).

## Rerun

```sh
node search.mjs
python3 fit.py
```
