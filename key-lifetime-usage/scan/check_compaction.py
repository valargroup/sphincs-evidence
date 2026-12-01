#!/usr/bin/env python3
"""Compare a compact stream with full blocks using the native consensus decoder."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

from fetch import compact_block


def compact_fixture(source, target):
    before = 0
    after = 0
    blocks = 0
    reduced = 0
    with source.open("rb") as raw, target.open("wb") as output:
        while header := raw.read(8):
            height, size = struct.unpack("<II", header)
            data = raw.read(size)
            if len(data) != size:
                raise ValueError(f"truncated fixture at {height}")
            compaction = compact_block(data)
            if compaction is None:
                output.write(header)
                output.write(data)
                after += size
            else:
                output.write(struct.pack("<II", height, len(compaction) | 0x80000000))
                output.write(compaction)
                after += len(compaction)
                reduced += 1
            before += size
            blocks += 1
    return blocks, reduced, before, after


def inspect(scanner, filename, target):
    with filename.open("rb") as stream, target.open("wb") as output:
        subprocess.run([str(scanner), "inspect"], stdin=stream, stdout=output,
                       check=True, timeout=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("fixtures", nargs="+", type=Path)
    args = parser.parse_args()
    for fixture in args.fixtures:
        with tempfile.TemporaryDirectory(prefix="zcash-study-compact-") as directory:
            path = Path(directory)
            compacted = path / "compact.blocks"
            blocks, reduced, original, reduced_bytes = compact_fixture(fixture, compacted)
            inspect(args.binary, fixture, path / "original.tsv")
            inspect(args.binary, compacted, path / "compacted.tsv")
            if (path / "original.tsv").read_bytes() != (path / "compacted.tsv").read_bytes():
                raise SystemExit(f"transparent transaction bytes changed in {fixture}")
            if reduced == 0:
                raise SystemExit(f"no blocks compacted in {fixture}")
            print(f"{fixture}: matched {blocks} blocks; compacted {reduced}; "
                  f"{original:,} original bytes; {reduced_bytes:,} transferred bytes")


if __name__ == "__main__":
    main()
