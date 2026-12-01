"""Run six alternating pairs in fresh processes and save each verified measurement."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def sample(binary, elf, vectors, output):
    settings = {"RAYON_NUM_THREADS":"8", "TOKIO_WORKER_THREADS":"8", "SP1_WORKER_NUM_CORE_WORKERS":"1"}
    env = os.environ | settings
    with output.open("x", buffering=1) as log:
        for iteration in range(6):
            for base in ((8, 4) if iteration % 2 == 0 else (4, 8)):
                vector = vectors / f"{iteration}-{base}.bin"
                run = subprocess.run(["/usr/bin/time","-l",binary,elf,vector], env=env,
                                     text=True, capture_output=True, timeout=1800)
                if run.returncode:
                    raise RuntimeError(run.stderr[-6000:])
                row = json.loads(run.stdout.strip().splitlines()[-1])
                row.update(base=base, pair=iteration, pilot=iteration == 0,
                           vector_sha256=hashlib.sha256(vector.read_bytes()).hexdigest(),
                           elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(), settings=settings,
                           max_rss_bytes=int(next(line.split()[0] for line in run.stderr.splitlines()
                                                  if "maximum resident set size" in line)))
                log.write(json.dumps(row)+"\n")
                print(iteration, base, row["prove_s"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("binary","elf","vectors","output"):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    sample(args.binary, args.elf, args.vectors, args.output)
