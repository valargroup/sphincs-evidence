"""Generate paired fixtures, measure one recursively compressed proof, and retain the byte accounting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from vectors import sign


def compact_size(length):
    if length < 253:
        return 1
    if length <= 65535:
        return 3
    if length <= 4294967295:
        return 5
    return 9


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("elf", type=Path)
    parser.add_argument("vectors", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("base", type=int, choices=(4, 8))
    parser.add_argument("count", type=int)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    args.vectors.mkdir(exist_ok=True, parents=True)
    for i in range(args.count):
        vector = args.vectors / f"{i}-{args.base}.bin"
        if not vector.exists():
            with tempfile.NamedTemporaryFile(dir=args.vectors, delete=False) as tmp:
                tmp.write(sign(i, args.base))
            os.replace(tmp.name, vector)
    settings = {"RAYON_NUM_THREADS": "8", "TOKIO_WORKER_THREADS": "8",
                "SP1_WORKER_NUM_CORE_WORKERS": "1", "SP1_WORKER_NUM_RECURSION_PROVER_WORKERS": "1",
                "SP1_WORKER_NUM_RECURSION_EXECUTOR_WORKERS": "1"}
    run = subprocess.run(["/usr/bin/time", "-l", args.binary.resolve(), args.elf, args.vectors,
                          str(args.base), str(args.count)], env=os.environ | settings,
                         text=True, capture_output=True, timeout=24*3600)
    if run.returncode:
        raise RuntimeError(run.stderr[-6000:])
    row = json.loads(run.stdout.strip().splitlines()[-1])
    row["settings"] = settings
    row["elf_sha256"] = hashlib.sha256(args.elf.read_bytes()).hexdigest()
    row["peak_rss_bytes"] = int(next(line.split()[0] for line in run.stderr.splitlines()
                                      if "maximum resident set size" in line))
    # Hypothetical witness encoding: one length prefix per signature or one per proof.
    # Public keys, messages, profile selection, ordering and count are supplied by the transaction.
    width = row["signature_bytes"] // args.count
    row["raw_witness_bytes"] = args.count * (width + compact_size(width))
    row["batch_witness_bytes"] = row["proof_bytes"] + compact_size(row["proof_bytes"])
    row["bytes_saved"] = row["raw_witness_bytes"] - row["batch_witness_bytes"]
    with args.output.open("a") as log:
        log.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
