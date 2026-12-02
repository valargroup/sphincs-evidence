"""Install the uniform SHA-256 app, time device signing and transfer, and check each signature."""
import csv
import hashlib
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from pq_bench import App, HidTransport

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "b160-artifacts"
APP = "PQ Lean160 U26"
CHECKER = ROOT / "host/lean192-check/target/aarch64-apple-darwin/release/lean192-check"


def wait_for_app(names, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            handle = HidTransport()
            try:
                data, status = handle.exchange(bytes.fromhex("b0010000"))
            finally:
                handle.transport.close()
            if status == 0x9000 and len(data) >= 2:
                name = data[2:2 + data[1]].decode("ascii")
                if name in names:
                    return name
        except (OSError, RuntimeError):
            pass
        time.sleep(2)
    raise TimeoutError(f"Waiting for {names} timed out")


def measure():
    print("Waiting for the unlocked dashboard or PQ Lean160 U26", flush=True)
    if wait_for_app(("BOLOS", APP), 600) == "BOLOS":
        elf = ART / "ledger-pq-bench"
        print("Approve PQ Lean160 U26 on the device", flush=True)
        subprocess.run([sys.executable, "-m", "ledgerblue.runScript", "--scp", "--elfFile",
                        str(elf), "--fileName", str(elf.with_suffix(".apdu"))], check=True, timeout=420)
        print("Open PQ Lean160 U26", flush=True)
        wait_for_app((APP,), 240)
    app = App(HidTransport())
    _, stack, _, _ = app.info()
    seed = bytes(range(32))
    result, elapsed = app.send(0x20, data=seed)
    pk = result[:40]
    key_stack, _, _ = struct.unpack(">III", result[40:])
    assert key_stack < stack
    run = ART / "uniform-26-sha256-160"
    run.mkdir()
    (run / "setup-seconds.txt").write_text(f"{elapsed/1e9:.9f}\n")
    print(f"Device setup {elapsed/1e9:.3f} s", flush=True)
    with (run / "timings.csv").open("x") as out, tempfile.TemporaryDirectory() as tmp:
        writer = csv.writer(out)
        writer.writerow(("message", "device_sign_s", "sign_and_read_s", "bytes", "sha256"))
        for index in range(130, 160):
            message = hashlib.sha256(b"keystone pq signature benchmark message."[:32] + index.to_bytes(4, "big")).digest()
            start = time.perf_counter()
            result, sign_ns = app.send(0x21, data=message)
            length, sign_stack, _, _ = struct.unpack(">HIII", result)
            assert length == 8388 and sign_stack < stack
            sig = bytearray()
            while len(sig) < length:
                chunk, _ = app.send(0x22, data=struct.pack(">H", len(sig)))
                assert chunk and len(sig) + len(chunk) <= length
                sig.extend(chunk)
            total = time.perf_counter() - start
            path = Path(tmp) / "signature"
            path.write_bytes(sig)
            subprocess.run([str(CHECKER), seed.hex(), message.hex(), pk.hex(), str(path)], check=True,
                           stdout=subprocess.DEVNULL)
            writer.writerow((index, sign_ns/1e9, total, length, hashlib.sha256(sig).hexdigest()))
            out.flush()
            print(f"Verified {index}: sign {sign_ns/1e9:.3f} s, including read {total:.3f} s", flush=True)


if __name__ == "__main__":
    measure()
