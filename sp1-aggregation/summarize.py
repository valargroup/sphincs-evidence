"""Derive the SP1 aggregation figures from measurements/.

Usage: python3 summarize.py measurements
"""
import csv
import json
import os
import statistics
import sys

d = sys.argv[1]
load = lambda name: [json.loads(l) for l in open(os.path.join(d, name))]

print("== batches.jsonl: aggregate proof vs raw signatures")
print("base,count,signature_bytes_per_sig,raw_witness_bytes,batch_witness_bytes,bytes_saved,raw_minus_batch,prove_s,verify_ms")
for b in load("batches.jsonl"):
    per_sig = b["signature_bytes"] // b["count"]
    assert per_sig * b["count"] == b["signature_bytes"]
    diff = b["raw_witness_bytes"] - b["batch_witness_bytes"]
    assert diff == b["bytes_saved"]
    print(f'{b["base"]},{b["count"]},{per_sig},{b["raw_witness_bytes"]},{b["batch_witness_bytes"]},'
          f'{b["bytes_saved"]},{diff},{b["prove_s"]:.1f},{b["verify_s"]*1e3:.1f}')

print("== crossover: smallest measured count with bytes_saved > 0, and its measured neighbour below")
for base in (4, 8):
    rows = sorted((b for b in load("batches.jsonl") if b["base"] == base), key=lambda b: b["count"])
    first = min(b["count"] for b in rows if b["bytes_saved"] > 0)
    below = [b for b in rows if b["count"] == first - 1]
    print(f"base {base}: saves at {first}; at {first - 1} saved {below[0]['bytes_saved'] if below else 'not measured'}")

print("== counts.jsonl: compressions per verification (distinct values over vectors)")
for base in (4, 8):
    totals = set()
    for r in load("counts.jsonl"):
        if r["vector"].endswith(f"-{base}.bin"):
            c = r["counts"]
            totals.add((sum(v["SHA256"] for v in c.values()), sum(v["SHA512"] for v in c.values())))
    print(f"base {base}: (SHA-256, SHA-512) = {sorted(totals)}")

print("== pairs.jsonl: single-signature core proofs, pilot excluded")
pairs = [p for p in load("pairs.jsonl") if not p["pilot"]]
for base in (4, 8):
    t = [p["prove_s"] for p in pairs if p["base"] == base]
    print(f"base {base}: n={len(t)} median prove_s={statistics.median(t):.2f}")

print("== direct-90.csv: native verification of 90 signatures, ms")
with open(os.path.join(d, "direct-90.csv"), newline="") as f:
    rows = list(csv.DictReader(f))
for base in ("4", "8"):
    t = [int(r["nanoseconds"]) / 1e6 for r in rows if r["base"] == base]
    print(f"base {base}: n={len(t)} median={statistics.median(t):.1f}")
