"""Fit the Ledger signing-time model to 18 device runs.

Each row of calibration.csv is one layout measured on a Ledger Nano S Plus:
FORS trees and height, the number of lower-layer one-time keys a signature
rebuilds, the mean number of grinding tries (2^g), and the median signing time.
The fit is ordinary least squares on

    time = fixed + per_leaf * trees * 2^height + per_key * lower_keys + per_try * tries

Python 3 standard library only: python3 fit.py
"""

import csv
from pathlib import Path

rows = list(csv.DictReader(open(Path(__file__).with_name("calibration.csv"))))
X = [[1.0, int(r["trees"]) * 2 ** int(r["height"]), int(r["lower_keys"]), int(r["grind_tries"])] for r in rows]
y = [float(r["median_sign_s"]) for r in rows]

# Normal equations, solved by Gaussian elimination.
n = len(X[0])
A = [[sum(x[i] * x[j] for x in X) for j in range(n)] + [sum(x[i] * t for x, t in zip(X, y))] for i in range(n)]
for c in range(n):
    p = max(range(c, n), key=lambda r: abs(A[r][c]))
    A[c], A[p] = A[p], A[c]
    for r in range(n):
        if r != c:
            f = A[r][c] / A[c][c]
            A[r] = [a - f * b for a, b in zip(A[r], A[c])]
coef = [A[i][n] / A[i][i] for i in range(n)]

fixed, leaf, key, tries = coef
print(f"fixed {fixed:.2f} s, per FORS leaf {leaf * 1e3:.3f} ms, "
      f"per lower-layer one-time key {key * 1e3:.1f} ms, per grinding try {tries * 1e3:.2f} ms")
resid = [sum(c * v for c, v in zip(coef, x)) - t for x, t in zip(X, y)]
print(f"runs {len(rows)}, largest residual {max(abs(r) for r in resid):.2f} s")
