#!/usr/bin/env python3
"""Verify archived redeem scripts that contain both of the busiest public keys."""
import argparse
import json
from pathlib import Path

from fetch import endpoint, rpc
from legacy_verify import last_push


def check_sample(port, anchor, keys):
    tx, = rpc(port, [(0, "getrawtransaction", [anchor["txid"], 1])])
    spend = tx["vin"][anchor["input"]]
    prev, = rpc(port, [(0, "getrawtransaction", [spend["txid"], 1])])
    funding = prev["vout"][spend["vout"]]
    redeem = bytes.fromhex(last_push(bytes.fromhex(spend["scriptSig"]["hex"])))

    threshold = redeem[0] - 0x50
    public_keys = set()
    offset = 1
    while offset + 34 <= len(redeem) and redeem[offset] == 33:
        public_keys.add(redeem[offset + 1:offset + 34].hex())
        offset += 34
    if not (threshold == 2 and len(public_keys) == 3
            and redeem[offset:offset + 2] in {b"\x53\xae", b"\x53\xaf"}
            and keys <= public_keys):
        raise ValueError(f"unexpected redeem script at block {anchor['height']}")
    return {
        **anchor, "threshold": threshold, "keys_in_script": len(public_keys),
        "spending_inputs_in_transaction": len(tx["vin"]),
        "previous_output": funding["scriptPubKey"].get("addresses", []),
        "previous_output_type": funding["scriptPubKey"]["type"],
        "previous_output_value_zec": funding["value"],
        "previous_transaction": spend["txid"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    lineage = json.loads((args.results / "highest-use-keys.json").read_text())
    keys = {item["public_key"] for item in lineage["keys"]}
    anchors = (lineage["first_shared_input"], lineage["last_shared_input"])
    with endpoint(args.host, 8232) as port:
        samples = [check_sample(port, anchor, keys) for anchor in anchors]
    output = json.dumps(samples, indent=2)
    (args.results / "funding-script-samples.json").write_text(output + "\n")
    print(output)


if __name__ == "__main__":
    main()
