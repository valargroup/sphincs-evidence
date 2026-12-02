"""Recompute the 160-bit leanSPHINCS table from the raw device runs."""
import csv
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent

for run in ("sha256", "sha256-fors"):
    rows = list(csv.DictReader(open(HERE / run / "timings.csv")))
    total = sorted(float(r["sign_and_read_s"]) for r in rows)
    device = sorted(float(r["device_sign_s"]) for r in rows)
    sizes = {r["bytes"] for r in rows}
    setup = float((HERE / run / "setup-seconds.txt").read_text())
    # Nearest-rank 90th percentile, as in the proposal's own measurement: the 27th of 30.
    p90 = total[-(-9 * len(total) // 10) - 1]
    print(f"{run}: n={len(rows)} bytes={','.join(sizes)} setup={setup:.1f} s "
          f"sign+read median={statistics.median(total):.2f} s nearest-rank p90={p90:.2f} s "
          f"device-only median={statistics.median(device):.2f} s")
