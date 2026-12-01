#!/usr/bin/env python3
"""Watch the owned scan, verify independent anchors, and generate final tables."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import time

from summarize import CUTOFF

ROOT = Path(__file__).resolve().parent


def status(job, helper):
    command = subprocess.run([helper, "--status", job], capture_output=True, text=True, timeout=10)
    for line in reversed(command.stdout.splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    raise RuntimeError(f"no state record for scan {job}: {command.stderr.strip()}")


def notify(message):
    helper = shutil.which("osascript")
    if helper:
        subprocess.run(
            [helper, "-e", f"display notification {json.dumps(message)} with title \"Zcash signature study\""],
            capture_output=True, timeout=15, check=False,
        )


def verify_anchors(path, anchors):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        with anchors.open(newline="") as stream:
            for anchor in csv.DictReader(stream, delimiter="\t"):
                height = int(anchor["height"])
                row = db.execute("SELECT hash FROM blocks WHERE height=?", (height,)).fetchone()
                if row is None or row[0][::-1].hex() != anchor["hash"]:
                    raise RuntimeError(f"independent block hash mismatch at height {height}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--bounded-run", default="bounded-run")
    args = parser.parse_args()

    previous = -1
    since = time.monotonic()
    reported_stall = False
    try:
        while True:
            state = status(args.job, args.bounded_run)
            if state["state"] == "passed":
                break
            if state["state"] != "running":
                raise RuntimeError(state["summary"])
            with sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True) as db:
                height = db.execute("SELECT max(height) FROM blocks").fetchone()[0]
            if height != previous:
                previous = height
                since = time.monotonic()
                reported_stall = False
            if not reported_stall and time.monotonic() - since >= 600:
                reported_stall = True
                message = f"The archive scan has paused at height {height:,} for ten minutes."
                print(message, flush=True)
                if args.notify:
                    notify(message)
            time.sleep(30)

        verify_anchors(args.db, ROOT / "verify-samples.tsv")
        subprocess.run([
            sys.executable, ROOT / "summarize.py", "--db", args.db, "--cutoff", str(CUTOFF),
            "--output", args.output, "--labels", ROOT / "published-labels.csv",
            "--protocol-recipients", ROOT / "protocol-recipients.txt",
        ], check=True)
        if args.notify:
            notify("Archive coverage verified and percentile and outlier tables are ready.")
    except (RuntimeError, sqlite3.Error, subprocess.SubprocessError) as error:
        print(f"Signature study stopped: {error}", file=sys.stderr)
        if args.notify:
            notify("The signature study stopped. See the scan and monitor logs.")
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
