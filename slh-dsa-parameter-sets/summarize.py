"""Median, p90 and signature size per parameter set from the raw timing CSVs.

p90 is the nearest-rank percentile: the ceil(0.9 * n)-th smallest value,
the 27th of 30. This is the definition that reproduces the ZIP draft's table.
Usage: python3 summarize.py timings-192.csv timings-128.csv
"""
import csv
import math
import statistics
import sys

rows = []
for path in sys.argv[1:]:
    with open(path, newline="") as f:
        rows.extend(csv.DictReader(f))

by_profile = {}
for r in rows:
    by_profile.setdefault(r["profile"], []).append(r)

print("profile,samples,median_ms,p90_ms,signature_bytes")
for name in ["SLH-DSA-SHA2-192f", "SLH-DSA-SHA2-192s", "SLH-DSA-SHA2-128f", "SLH-DSA-SHA2-128s"]:
    rs = by_profile[name]
    ms = sorted(int(r["signing_ns"]) / 1e6 for r in rs)
    p90 = ms[math.ceil(0.9 * len(ms)) - 1]
    sizes = {r["signature_bytes"] for r in rs}
    assert len(sizes) == 1
    print(f"{name},{len(ms)},{statistics.median(ms):.2f},{p90:.2f},{sizes.pop()}")
print(f"total,{len(rows)}")
