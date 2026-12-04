"""Recompute the hardware wallet table from the raw device output.

Run from this directory: python3 summarize.py
"""
import csv
import re
from pathlib import Path
from statistics import median

here = Path(__file__).resolve().parent
vectors = {}
for line in (here / "vectors-SHA256SUMS").read_text().splitlines():
    digest, name = line.split()
    vectors[int(name.removesuffix(".sig"))] = digest

signatures = {}
for name, file in (("Ledger Nano S Plus", "ledger-nano-s-plus.csv"), ("Ledger Flex", "ledger-flex.csv")):
    rows = list(csv.DictReader((here / file).open()))
    # The nearest-rank p90 below is the 27th of exactly these 30 signatures.
    assert [int(r["message"]) for r in rows] == list(range(130, 160)), f"{file} needs messages 130 to 159, once each"
    times = sorted(float(r["sign_s"]) for r in rows)
    setups = {r["setup_s"] for r in rows}
    assert len(setups) == 1, file
    matched = [m for m in vectors if any(int(r["message"]) == m and r["signature_sha256"] == vectors[m] for r in rows)]
    signatures[name] = [(r["message"], r["signature_sha256"]) for r in rows]
    print(f"{name}: {len(rows)} signatures, messages {rows[0]['message']}..{rows[-1]['message']}")
    print(f"  key setup: {float(setups.pop()):.3f} s")
    print(f"  median sign_s: {median(times):.3f} s")
    print(f"  p90 sign_s (nearest rank, 27th of 30): {times[26]:.3f} s")
    print(f"  min / max sign_s: {times[0]:.3f} / {times[-1]:.3f} s")
    print(f"  signatures matching the vectors byte for byte: {len(matched)} of {len(vectors)}")
    assert len(matched) == len(vectors), f"{file}: a signature differs from the vectors"
same = signatures["Ledger Nano S Plus"] == signatures["Ledger Flex"]
print(f"Flex signatures identical to the Nano S Plus's: {same}")
assert same, "The Flex's signatures differ from the Nano S Plus's"

field = lambda line, key: int(re.search(rf"\b{key}=(\d+)", line).group(1))
lines = (here / "keystone-pq-lines.txt").read_text().splitlines()
results = [l for l in lines if l.startswith("PQRESULT bonsai regular ")]
checks = [l for l in lines if l.startswith("PQCHECK bonsai-regular ")]
traces = [l for l in lines if l.startswith("PQTRACE bonsai-regular sign ")]
assert len(checks) == len(traces) == len(results) and all("pk=ok sig=ok" in l for l in checks), \
    "Each Keystone run needs one signing trace and one passing check"
print(f"Keystone 3 (ForgeBox): {len(results)} runs of one fixed message")
print(f"  key setup (median): {median(field(l, 'keygen_us') for l in results) / 1e6:.3f} s")
print(f"  signing (median): {median(field(l, 'sign_us') for l in results) / 1e6:.3f} s")
print(f"  verify (median): {median(field(l, 'verify_us') for l in results) / 1e3:.2f} ms")
spread = max(max(v) - min(v) for v in ([field(l, k) for l in results] for k in ("keygen_us", "sign_us", "verify_us")))
print(f"  largest spread across the runs: {spread / 1e3:.2f} ms")
print(f"  signature / public key bytes: {sorted({field(l, 'sig') for l in results})} / {sorted({field(l, 'pk') for l in results})}")
print(f"  runs matching the reference key and signature: {sum('pk=ok sig=ok' in l for l in checks)} of {len(results)}")
tries = {(field(l, "rand_tries"), field(l, "w0_tries"), field(l, "w1_tries"), field(l, "w2_tries")) for l in traces}
assert len(tries) == 1, "The Keystone runs disagree on their tries"
rand, *counters = tries.pop()
print(f"  the message's randomizer tries: {rand}, counter tries per layer: {counters} ({sum(counters):,} in all)")
