# FORS reuse model

How much classical security does FORS reuse leave for one key with 15 trees of height 10, at the proposed lifetimes? All figures here are **modeled**, not measured.

## Summary

| Signer layout | Usable positions | Signatures per key | Nominal bits (mean per raw trial) | 99% lower floor | Source |
|---|---:|---:|---:|---:|---|
| Pruned Ledger | 2^25 | 2^24 | 137.78 | 136.07 | `design-b-fors-security.txt` |
| Unpruned software | 2^29 | 2^28 | 133.78 | 133.10 | `design-b-fors-security.txt` |
| Pruned Ledger, recomputed here | 2^25 | 2^24 | 137.78 | not recomputed | `nominal_output.txt` |
| Unpruned software, recomputed here | 2^29 | 2^28 | 133.78 | not recomputed | `nominal_output.txt` |

The nominal column reproduces exactly from `nominal.py`. The 99% floors (136.07, 133.10) are the model author's reported results; the script that produced them was not found, so they are copied, not rerun.

## The model

A digest picks a signing position and one leaf in each of the 15 trees. A position used r times has revealed r uniform leaves per tree, so a fresh digest there is covered with probability (1 - (1023/1024)^r)^15. Averaging over r ~ Binomial(N, 1/positions) gives the mean cover probability per accepted digest. A raw trial also has to pass 8 grinding bits on both layouts, and on the pruned Ledger layout land in the kept 2^25 of 2^29 positions (4 more bits). Mean load is 0.5 signatures per position on both layouts.

The 99% floor needs the spread of that cover probability across signing histories (some keys reuse positions more often), which `nominal.py` does not compute.

## Files

- `nominal.py`, `nominal_output.txt`: the nominal recomputation and its output as printed (Python 3 standard library, under a second).
- `design-b-fors-security.txt`: the FORS security table and FORS parameters copied from the model author's Design B post. [Slack](https://zcashzcaloors.slack.com/archives/C0CCHTDDM27/p1795834998191409)
- The earlier high-use targets (99.99% of keys at 128 bits for 2^30 signatures, 140 bits for 2^28) are stated as targets, with no data, in [Slack](https://zcashzcaloors.slack.com/archives/C0CCHTDDM27/p1795822646704189).
- Prose summary: [FORS Security](https://valargroup.getoutline.com/doc/fors-security-odR4xXI7Pw).

## Rerun

```sh
python3 nominal.py
```
