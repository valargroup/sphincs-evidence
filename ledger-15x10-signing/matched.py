import csv
import sys
from pathlib import Path
from statistics import median
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "host"))
import auth_cache as cache
import m_balanced as m
from combined_bench import PhaseTimer

def main():
    profile = cache.LAYOUT
    assert (profile.fors_trees, profile.fors_height, tuple(profile.retained_heights)) == (15, 10, (8,5,6,6))
    assert profile.signature_bytes == 8236
    m.install_and_wait()
    app = m.App(m.HidTransport())
    pk, top = m.top_cache(profile, 0)
    result, _ = app.send(0x24, p1=profile.profile_id, p2=2, data=bytes(4))
    assert result == pk
    timer = PhaseTimer(app)
    run = root / "b160-artifacts" / "matched-hardware"
    run.mkdir()
    times = []
    with cache.database(run / "cache.sqlite") as db, (run / "timings.csv").open("x") as out:
        for msg in range(130, 160):
            row = cache.sign(timer, pk, top, db, msg, search_mode=7)
            if not times:
                writer = csv.DictWriter(out, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            out.flush()
            times.append(row["sign_s"])
            print(f"verified {msg}: {times[-1]:.3f} s", flush=True)
    print(f"median {median(times):.3f} s, nearest-rank p90 {sorted(times)[26]:.3f} s", flush=True)
if __name__ == "__main__":
    main()
