"""Recompute the chosen layout's device timings and check the saved signatures against the run."""
import csv
import hashlib
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent

rows = list(csv.DictReader(open(HERE / "timings.csv", newline="")))
times = sorted(float(r["sign_s"]) for r in rows)
setup = float((HERE / "setup-seconds.txt").read_text())
print(f"signatures={len(rows)} setup={setup:.2f} s mean={statistics.mean(times):.2f} s "
      f"median={statistics.median(times):.2f} s nearest-rank p90={times[26]:.2f} s")

logged = {r["message"]: r["sha256"] for r in rows}
for path in sorted((HERE / "vectors").glob("*.sig")):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    status = "matches" if logged[path.stem] == digest else "DIFFERS"
    print(f"vectors/{path.name}: {path.stat().st_size} bytes, {status} the logged SHA-256")
