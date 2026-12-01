#!/usr/bin/env python3
"""Nominal FORS reuse security of one key, 15 trees of height 10, per raw digest trial.

Model, as described in the FORS Security note: a position used r times reveals, in each tree, r uniform
leaves (with repetition); a fresh digest at that position is covered when its leaf in every tree was
revealed before. P(one tree covered | r) = 1 - (1 - 2^-a)^r, so P(covered | r) = (1 - (1 - 2^-a)^r)^k.
r ~ Binomial(N, 2^-p) for N signatures spread uniformly over 2^p positions. A raw trial must also pass
the 8 grinding bits (both layouts) and, on the pruned Ledger layout, land in the kept 2^25 of 2^29
positions (4 more bits). Prints -log2 of the mean success probability per raw trial.
"""
import math

K, A, GRIND = 15, 10, 8


def mean_cover(n_sigs_log2, positions_log2):
    n, q = 2 ** n_sigs_log2, 2.0 ** -positions_log2
    total, log_pmf = 0.0, n * math.log1p(-q)          # log P(r = 0)
    for r in range(1, 200):
        log_pmf += math.log((n - r + 1) / r) + math.log(q) - math.log1p(-q)
        total += math.exp(log_pmf) * (1 - (1 - 2.0 ** -A) ** r) ** K
    return total


for name, sigs, positions, extra in (("pruned Ledger", 24, 25, 4), ("unpruned software", 28, 29, 0)):
    bits = -math.log2(mean_cover(sigs, positions)) + GRIND + extra
    print(f"{name:18s} 2^{sigs} signatures over 2^{positions} positions, mean load "
          f"{2.0 ** (sigs - positions):.2f}: {bits:.2f} bits")
