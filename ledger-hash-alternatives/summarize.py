"""Recompute the hash-alternative numbers from the committed raw files.

Run from this directory: python3 summarize.py
"""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

here = Path(__file__).resolve().parent

groups = defaultdict(list)
for r in csv.DictReader((here / "blake" / "nano-s-plus-results.csv").open()):
    groups[r["profile"]].append(r)
print("BLAKE comparison, Nano S Plus, median of rounds:")
for name, rows in groups.items():
    print(f"  {name}: rounds {len(rows)}, {rows[0]['signature_bytes']} bytes, "
          f"setup {median(float(r['setup_s']) for r in rows):.4f} s, "
          f"sign {median(float(r['sign_s']) for r in rows):.4f} s, "
          f"all verified {all(r['verified'] == 'yes' for r in rows)}")

print("SLH-DSA 128f, Nano S Plus, one signature each:")
for f in sorted((here / "shake").glob("*.csv")):
    for line in f.read_text().splitlines():
        p = line.split(",")
        if len(p) > 8 and p[1].startswith("SLH-") and p[2].isdigit():
            print(f"  {f.name}: {p[1]} n={p[2]} keygen {int(p[3]) / 1e6:.3f} s, sign {int(p[6]) / 1e6:.3f} s")
