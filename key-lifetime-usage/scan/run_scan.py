#!/usr/bin/env python3
"""Stream from Zakura over SSH and resume the local database at its last commit."""
import argparse
from pathlib import Path
import shlex
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def ssh_reader(host, first, last, pause_for_publisher, compact=False, jobs=1):
    remote = ["python3", "-u", "-", "--batch", "32", "--jobs", str(jobs)]
    if pause_for_publisher:
        remote += ["--publisher-unit", "zakura-release-state.service"]
    if compact:
        remote.append("--compact")
    remote.append(f"{first}:{last}")
    return [
        "ssh", "-TC", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
        "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3",
        host, shlex.join(remote),
    ]


def checkpoint(path):
    if not path.exists():
        return -1
    with sqlite3.connect(path) as db:
        row = db.execute("SELECT max(height) FROM blocks").fetchone()
        return -1 if row[0] is None else row[0]


def scan(args, first, last):
    if args.host:
        command = ssh_reader(args.host, first, last, args.publisher_guard, args.compact, args.jobs)
        source = (ROOT / "fetch.py").open("rb")
    else:
        command = [
            sys.executable, str(ROOT / "fetch.py"), "--port", str(args.port), "--jobs", str(args.jobs),
            f"{first}:{last}",
        ]
        if args.compact:
            command.append("--compact")
        source = open("/dev/null", "rb")

    with source, subprocess.Popen(command, stdin=source, stdout=subprocess.PIPE) as fetcher:
        try:
            result = subprocess.run([str(args.binary), "scan", str(args.db)], stdin=fetcher.stdout)
        finally:
            fetcher.stdout.close()
            if fetcher.poll() is None and sys.exc_info()[0] is not None:
                fetcher.terminate()
        fetch_status = fetcher.wait(timeout=60)
        if result.returncode != 0 or fetch_status != 0:
            raise SystemExit(f"archive scan stopped: fetch status {fetch_status}, scanner {result.returncode}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host")
    parser.add_argument("--port", type=int, default=8232)
    parser.add_argument("--publisher-guard", action="store_true")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=1)
    parser.add_argument("--connection-blocks", type=int, default=32768)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--last", type=int, required=True)
    args = parser.parse_args()
    if args.connection_blocks < 1:
        parser.error("--connection-blocks must be positive")
    committed = checkpoint(args.db)
    while committed < args.last:
        segment_end = min(committed + args.connection_blocks, args.last)
        scan(args, committed + 1, segment_end)
        committed = checkpoint(args.db)
        if committed != segment_end:
            raise SystemExit(f"database height {committed} did not reach segment end {segment_end}")
    if committed != args.last:
        raise SystemExit("database is already beyond the requested cutoff")


if __name__ == "__main__":
    main()
