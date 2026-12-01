"""Recompute the 15x10 pruned signing statistics from timings.csv.

Run from this directory: python3 summarize.py
"""
import csv
import hashlib
from pathlib import Path
from statistics import median

here = Path(__file__).resolve().parent
rows = list(csv.DictReader((here / "timings.csv").open()))
times = [float(r["sign_s"]) for r in rows]
ordered = sorted(times)

sizes = set()
for r in rows:
    sig = (here / "reference-signatures" / f"{r['message']}.sig").read_bytes()
    assert hashlib.sha256(sig).hexdigest() == r["sha256"], r["message"]
    sizes.add(len(sig))

published = {r["message"]: r["signing_seconds"]
             for r in csv.DictReader((here / "outline-attachment" / "ledger-nano-s-plus-signing-times.csv").open())}
same = published == {r["message"]: r["sign_s"] for r in rows}

print(f"signatures: {len(times)}, messages {rows[0]['message']}..{rows[-1]['message']}")
print(f"signature bytes (device signature hashes match references of size): {sorted(sizes)}")
print(f"median sign_s: {median(times):.4f}")
print(f"p90 sign_s (nearest rank, 27th of 30): {ordered[26]:.4f}")
print(f"signatures with sign_s <= 20: {sum(t <= 20 for t in times)} of {len(times)}")
print(f"min / max sign_s: {ordered[0]:.4f} / {ordered[-1]:.4f}")
print(f"lower-cache hits: {sum(int(r['hit0']) + int(r['hit1']) for r in rows)} of {2 * len(rows)}")
print(f"Outline attachment identical to timings.csv sign_s column: {same}")
