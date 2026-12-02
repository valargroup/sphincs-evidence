import csv
import sys
from pathlib import Path
from statistics import median
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "host"))
import auth_cache as cache
import m_balanced as m
from combined_bench import PhaseTimer

def measure(app, name, profile):
    cache.LAYOUT = profile
    assert (profile.fors_trees, profile.fors_height) == (16, 9)
    assert profile.signature_bytes == 8136 and (profile.profile_id, profile.grind_bits) in ((19, 8), (17, 6))
    assert profile.heights == profile.retained_heights == (9, 6, 7, 7)
    pk, top = m.top_cache(profile, 0)
    result, setup_ns = app.send(0x24, p1=profile.profile_id, p2=2, data=bytes(4))
    assert result == pk
    timer = PhaseTimer(app)
    run = root / "b160-artifacts" / name
    run.mkdir()
    setup_s = setup_ns / 1e9
    (run / 'setup-seconds.txt').write_text(f'{setup_s:.9f}\n')
    print(f'Verified device key setup {setup_s:.3f} s', flush=True)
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
    from dataclasses import replace
    baseline = m.LAYOUTS["design-b160"]
    profile = replace(baseline, profile_id=19, heights=(9, 6, 7, 7), fors_trees=16, fors_height=9, retained=None)
    m.install_and_wait()
    app = m.App(m.HidTransport())
    for variant in (profile, replace(profile, profile_id=17, grind_bits=6)):
        name = f"native-9677-g{variant.grind_bits}"
        print(f"Starting {name}", flush=True)
        measure(app, name, variant)
