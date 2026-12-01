"""Recompute the matched 18x9 width comparison from the committed raw files.

Run from this directory: python3 summarize.py
"""
import csv
import hashlib
from pathlib import Path
from statistics import median

here = Path(__file__).resolve().parent
published = list(csv.DictReader((here / "outline-attachment" / "balanced-8-ledger-matched-60-signatures.csv").open()))
size = {}
for width in ("b160", "b192"):
    rows = list(csv.DictReader((here / width / "combined.csv").open()))
    sizes = set()
    for r in rows:
        sig = (here / width / "reference-signatures" / f"{r['message']}.sig").read_bytes()
        assert hashlib.sha256(sig).hexdigest() == r["sha256"], (width, r["message"])
        sizes.add(len(sig))
    assert len(sizes) == 1
    size[width] = sizes.pop()
    times = sorted(float(r["sign_s"]) for r in rows)
    bits = width[1:]
    pub = {p["message"]: p for p in published if p["node_bits"] == bits}
    same = all(pub[r["message"]]["sign_s"] == r["sign_s"] and pub[r["message"]]["reference_sha256"] == r["sha256"]
               and int(pub[r["message"]]["signature_bytes"]) == size[width] for r in rows) and len(pub) == len(rows)
    print(f"{width}: {len(rows)} signatures of {size[width]} bytes, median {median(times):.4f} s, "
          f"p90 (27th of 30) {times[26]:.4f} s, under 20 s {sum(t < 20 for t in times)}/30, "
          f"Outline attachment matches: {same}")
diff = size["b192"] - size["b160"]
print(f"signature increase 160 -> 192 bits: {size['b160']} -> {size['b192']} = {diff} bytes ({diff / size['b192']:.1%} of the 192-bit size)")
