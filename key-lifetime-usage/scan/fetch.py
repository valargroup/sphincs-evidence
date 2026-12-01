#!/usr/bin/env python3
"""Stream ordered, length-prefixed raw blocks from an archive JSON-RPC endpoint."""
import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from http.client import HTTPConnection
import json
import socket
import struct
import subprocess
import sys
import time


@contextmanager
def endpoint(destination, local_port):
    if destination is None:
        yield local_port
        return
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    command = [
        "ssh", "-NTC", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
        "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3",
        "-o", "ExitOnForwardFailure=yes",
        "-L", f"127.0.0.1:{port}:127.0.0.1:8232", destination,
    ]
    with subprocess.Popen(command, stdin=subprocess.DEVNULL) as tunnel:
        try:
            for _ in range(150):
                if tunnel.poll() is not None:
                    raise RuntimeError("SSH tunnel exited before opening")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                        break
                except ConnectionRefusedError:
                    time.sleep(0.1)
            else:
                raise RuntimeError("SSH tunnel did not open")
            yield port
        finally:
            if tunnel.poll() is None:
                tunnel.terminate()
                tunnel.wait(timeout=10)


def rpc(port, entries):
    connection = HTTPConnection("127.0.0.1", port, timeout=45)
    try:
        request = [
            {"jsonrpc": "2.0", "method": method, "id": height, "params": params}
            for height, method, params in entries
        ]
        connection.request("POST", "/", json.dumps(request), {"Content-Type": "application/json"})
        response = connection.getresponse()
        reply = json.loads(response.read())
        if response.status != 200 or not isinstance(reply, list):
            error = reply.get("error", {}) if isinstance(reply, dict) else {}
            if error.get("code") == -32011 and len(entries) > 1:
                midpoint = len(entries) // 2
                yield from rpc(port, entries[:midpoint])
                yield from rpc(port, entries[midpoint:])
                return
            raise RuntimeError(f"RPC batch {entries[0][0]}..{entries[-1][0]}, HTTP {response.status}: {error}")
        results = {entry["id"]: entry for entry in reply}
        if len(reply) != len(entries) or results.keys() != {entry[0] for entry in entries}:
            raise RuntimeError("Missing or duplicate JSON-RPC IDs")
        for height, _, _ in entries:
            entry = results[height]
            if entry.get("error") or entry.get("result") is None:
                raise RuntimeError(f"RPC failed for {height}: {entry.get('error')}")
            yield entry["result"]
    finally:
        connection.close()


class BlockBytes:
    """Bounds-checked cursor for the v4 and v5 wire formats."""

    def __init__(self, raw):
        self.raw = raw
        self.offset = 0

    def skip(self, count):
        self.offset += count
        if self.offset > len(self.raw):
            raise ValueError("short raw block")

    def take_int(self, count):
        first = self.offset
        self.skip(count)
        return int.from_bytes(self.raw[first:self.offset], "little")

    def length(self):
        tag = self.take_int(1)
        if tag < 253:
            return tag
        width = {253: 2, 254: 4, 255: 8}[tag]
        value = self.take_int(width)
        if value < {253: 253, 254: 65536, 255: 4294967296}[tag]:
            raise ValueError("noncanonical CompactSize")
        return value

    def transparent(self):
        inputs = self.length()
        if inputs > len(self.raw) // 41:
            raise ValueError("too many transparent inputs")
        for _ in range(inputs):
            self.skip(36)
            self.skip(self.length())
            self.skip(4)
        outputs = self.length()
        if outputs > len(self.raw) // 9:
            raise ValueError("too many transparent outputs")
        for _ in range(outputs):
            self.skip(8)
            self.skip(self.length())
        return inputs or outputs

    def sapling_v4(self):
        self.skip(8)
        spends = self.length()
        self.skip(spends * 384)
        outputs = self.length()
        self.skip(outputs * 948)
        joinsplits = self.length()
        if joinsplits:
            self.skip(joinsplits * 1698 + 96)
        if spends or outputs:
            self.skip(64)

    def sapling_v5(self):
        spends = self.length()
        self.skip(spends * 96)
        outputs = self.length()
        self.skip(outputs * 756)
        if spends or outputs:
            self.skip(8)
            if spends:
                self.skip(32 + spends * (192 + 64))
            self.skip(outputs * 192 + 64)

    def orchard_v5(self):
        actions = self.length()
        if actions:
            self.skip(actions * 820 + 1 + 8 + 32)
            self.skip(self.length())
            self.skip(actions * 64 + 64)


def compact_size(value):
    if value < 253:
        return struct.pack("<B", value)
    if value < 65536:
        return struct.pack("<BH", 253, value)
    return struct.pack("<BI", 254, value)


def compact_block(raw):
    """Drop whole, purely shielded transactions while retaining every spend and output.

    The original block header stays byte-for-byte intact. For unknown layouts,
    malformed data, and mixed upgrade blocks, transmit the canonical raw block.
    """
    cursor = BlockBytes(raw)
    try:
        cursor.skip(140)
        cursor.skip(cursor.length())
        header_end = cursor.offset
        total = cursor.length()
        if total <= 1 or total > len(raw) // 10:
            return None

        kept = []
        for index in range(total):
            start = cursor.offset
            version = cursor.take_int(4)
            group = cursor.take_int(4)
            if (version, group) == (0x80000004, 0x892F2085):
                keep = cursor.transparent()
                cursor.skip(8)
                cursor.sapling_v4()
            elif (version, group) == (0x80000005, 0x26A7270A):
                cursor.skip(12)
                keep = cursor.transparent()
                cursor.sapling_v5()
                cursor.orchard_v5()
            else:
                return None
            if keep or index == 0:
                kept.append(raw[start:cursor.offset])
        if cursor.offset != len(raw) or len(kept) == total:
            return None
        compact = struct.pack("<II", len(raw), total) + raw[:header_end]
        compact += compact_size(len(kept)) + b"".join(kept)
        return compact if len(compact) < len(raw) else None
    except ValueError:
        return None


def publisher_idle(unit):
    if not unit:
        return
    while True:
        state = subprocess.run(
            ["systemctl", "show", unit, "--property=ActiveState", "--value"],
            capture_output=True, text=True, check=True, timeout=5,
        ).stdout.strip()
        with open("/proc/pressure/io", encoding="utf-8") as proc:
            full_pressure = float(proc.read().split("full avg10=")[1].split()[0])
        if state in {"inactive", "failed"} and full_pressure < 5:
            return
        print(f"paused publisher={state} io_full_avg10={full_pressure}", file=sys.stderr)
        time.sleep(15)


def raw_batch(port, first, stop, compact):
    heights = range(first, stop)
    entries = [(height, "getblock", [str(height), 0]) for height in heights]
    encoded = []
    raw_bytes = 0
    transferred = 0
    for height, raw_hex in zip(heights, rpc(port, entries), strict=True):
        raw = bytes.fromhex(raw_hex)
        raw_bytes += len(raw)
        thin = None
        if compact and height >= 419200 and height % 4096 != 0:
            thin = compact_block(raw)
        if thin is None:
            encoded.extend((struct.pack("<II", height, len(raw)), raw))
            transferred += len(raw)
        else:
            encoded.extend((struct.pack("<II", height, len(thin) | 0x80000000), thin))
            transferred += len(thin)
    return encoded, raw_bytes, transferred


def stream(args, port, output):
    blocks = 0
    raw_bytes = 0
    wire_bytes = 0
    start = time.monotonic()
    next_health_check = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        for block_range in args.ranges:
            first, last = map(int, block_range.split(":"))
            if not 0 <= first <= last:
                raise ValueError(f"invalid range {block_range}")
            following = first
            batch_size = args.batch
            queued = deque()
            while following <= last or queued:
                while following <= last and len(queued) < args.jobs:
                    if time.monotonic() >= next_health_check:
                        publisher_idle(args.publisher_unit)
                        next_health_check = time.monotonic() + 5
                    stop = min(following + batch_size, last + 1)
                    fetched = workers.submit(raw_batch, port, following, stop, args.compact)
                    queued.append((following, stop, fetched))
                    following = stop
                lower, stop, pending = queued.popleft()
                frames, raw_size, wire_size = pending.result()
                for frame in frames:
                    output.write(frame)
                output.flush()
                count = stop - lower
                blocks += count
                raw_bytes += raw_size
                wire_bytes += wire_size
                average = raw_size // count
                batch_size = min(args.batch, max(1, (18 * 1024 * 1024) // max(1, average)))
                if blocks // 4096 != (blocks - count) // 4096:
                    seconds = time.monotonic() - start
                    print(f"height={stop - 1} blocks={blocks} bytes={raw_bytes} sent={wire_bytes} seconds={seconds:.2f}", file=sys.stderr)
    elapsed = time.monotonic() - start
    print(f"fetched blocks={blocks} bytes={raw_bytes} sent={wire_bytes} seconds={elapsed:.2f}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ssh")
    parser.add_argument("--output", type=argparse.FileType("wb"))
    parser.add_argument("--port", type=int, default=8232)
    parser.add_argument("--publisher-unit")
    parser.add_argument("--compact", action="store_true")
    parser.add_argument("--batch", type=int, default=32)
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=1)
    parser.add_argument("ranges", nargs="+", metavar="FIRST:LAST")
    args = parser.parse_args()
    if not 1 <= args.batch <= 64:
        parser.error("--batch must be between 1 and 64")
    output = args.output or sys.stdout.buffer
    with (output if args.output else nullcontext(output)), endpoint(args.ssh, args.port) as port:
        stream(args, port, output)


if __name__ == "__main__":
    main()
