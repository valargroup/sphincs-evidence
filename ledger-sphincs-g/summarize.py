"""Recompute the SPHINCS-G medians from the paired Nano S Plus runs."""
import csv
import statistics
from pathlib import Path

rows = list(csv.DictReader(open(Path(__file__).resolve().parent / "nano-s-plus-32-first-26.csv")))
print(f"pairs={len(rows)} bytes={','.join({r['bytes'] for r in rows})}")
for column in ("balanced8_s", "sign_s", "refill_s", "candidate_with_refill_s", "attempts"):
    values = [float(r[column]) for r in rows]
    print(f"{column}: median={statistics.median(values):.3f}")
