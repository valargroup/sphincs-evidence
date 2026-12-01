#!/usr/bin/env python3
"""Check one confirmed Sprout spend with zcashd's offline C++ script interpreter."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time

from fetch import endpoint, rpc


def last_push(script):
    index = 0
    data = b""
    while index < len(script):
        opcode = script[index]
        index += 1
        if opcode <= 75:
            length = opcode
        elif opcode in (0x4C, 0x4D, 0x4E):
            size = {0x4C: 1, 0x4D: 2, 0x4E: 4}[opcode]
            length = int.from_bytes(script[index:index + size], "little")
            index += size
        else:
            raise ValueError("fixture scriptSig contains a non-push opcode")
        data = script[index:index + length]
        if len(data) != length:
            raise ValueError("fixture scriptSig is truncated")
        index += length
    return data.hex()


def archive_fixture(host, transaction_id):
    with endpoint(host, 8232) as port:
        raw, decoded = rpc(port, [
            (0, "getrawtransaction", [transaction_id, 0]),
            (1, "getrawtransaction", [transaction_id, 1]),
        ])
        if decoded["version"] not in (1, 2):
            raise ValueError("the oracle fixture must use the Sprout signing format")
        entries = [(i, "getrawtransaction", [vin["txid"], 1]) for i, vin in enumerate(decoded["vin"])]
        previous = []
        for vin, prev in zip(decoded["vin"], rpc(port, entries), strict=True):
            output = prev["vout"][vin["vout"]]
            script = output["scriptPubKey"]["hex"]
            details = {
                "txid": vin["txid"], "vout": vin["vout"],
                "scriptPubKey": script, "amount": output["value"],
            }
            if len(script) == 46 and script.startswith("a914") and script.endswith("87"):
                details["redeemScript"] = last_push(bytes.fromhex(vin["scriptSig"]["hex"]))
            previous.append(details)
        return raw, previous


def oracle(daemon, cli, transaction, previous):
    with socket.socket() as port_probe:
        port_probe.bind(("127.0.0.1", 0))
        port = port_probe.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="zcash-study-legacy-") as directory:
        (Path(directory) / "zcash.conf").touch()
        common = ["-regtest", f"-datadir={directory}", f"-rpcport={port}"]
        daemon_command = [str(daemon), *common, "-connect=127.0.0.1:1", "-listen=0", "-listenonion=0",
                          "-dnsseed=0", "-discover=0", "-server=1", "-disablewallet=1",
                          "-allowdeprecated=signrawtransaction", "-printtoconsole"]
        with (Path(directory) / "daemon.log").open("wb") as log, subprocess.Popen(
            daemon_command, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        ) as node:
            def call(*args):
                return subprocess.run([str(cli), *common, *args], text=True,
                                      capture_output=True, timeout=8, check=False)
            try:
                for _ in range(80):
                    state = call("getblockcount")
                    if state.returncode == 0:
                        break
                    if node.poll() is not None:
                        raise RuntimeError("offline zcashd exited: " + (Path(directory) / "daemon.log").read_text()[-900:])
                    time.sleep(0.25)
                else:
                    raise RuntimeError("offline zcashd RPC startup timed out")
                result = call("signrawtransaction", transaction, json.dumps(previous),
                              "[]", "ALL", "00000000")
                if result.returncode:
                    raise RuntimeError(result.stderr.strip())
                return json.loads(result.stdout)
            finally:
                if node.poll() is None:
                    call("stop")
                    try:
                        node.wait(timeout=12)
                    except subprocess.TimeoutExpired:
                        node.terminate()
                        node.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--zcashd", required=True, type=Path)
    parser.add_argument("--zcash-cli", required=True, type=Path)
    parser.add_argument("txid")
    args = parser.parse_args()
    raw, previous = archive_fixture(args.host, args.txid)
    result = oracle(args.zcashd, args.zcash_cli, raw, previous)
    print(json.dumps({"txid": args.txid, "complete": result["complete"],
                      "matches_original_bytes": result["hex"] == raw, "inputs": len(previous),
                      "p2sh_inputs": sum("redeemScript" in item for item in previous),
                      "errors": result.get("errors", [])}))
    if not result["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
