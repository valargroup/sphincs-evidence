#!/usr/bin/env python3
"""Check whether the two highest-use keys signed the same confirmed inputs."""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
import json
from pathlib import Path
import sqlite3


def connect(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def inspect(study, aggregation):
    with connect(aggregation) as results:
        ranking = results.execute(
            "SELECT entity,lifetime FROM public_key_counts ORDER BY lifetime DESC, entity LIMIT 2"
        ).fetchall()
    keys = dict(ranking)
    roles = defaultdict(Counter)
    previous_addresses = defaultdict(Counter)
    shared_inputs = 0
    representative = None
    newest = None
    with connect(study) as source:
        observations = source.execute("""
            SELECT height, tx, input, key, funding_address
            FROM signatures WHERE key IN (?,?) ORDER BY rowid
        """, tuple(keys))
        for (height, tx, index), rows in groupby(observations, key=lambda row: row[:3]):
            signers = set()
            for _, _, _, key, address in rows:
                signers.add(key)
                roles[key][address[:2] if address else "bare or custom script"] += 1
                if address:
                    previous_addresses[key][address] += 1
            if len(signers) == 2:
                shared_inputs += 1
                anchor = {"height": height, "txid": tx[::-1].hex(), "input": index}
                representative = representative or anchor
                newest = anchor
    summaries = []
    for key, total in ranking:
        if sum(roles[key].values()) != total:
            raise RuntimeError("top-key coverage did not match the distinct-signature ranking")
        summaries.append({
            "public_key": key.hex(), "distinct_signatures": total, "previous_output_types": roles[key],
            "previous_output_addresses": len(previous_addresses[key]),
            "top_previous_output_addresses": previous_addresses[key].most_common(5),
        })
    return {"keys": summaries, "inputs_signed_by_both": shared_inputs,
            "first_shared_input": representative, "last_shared_input": newest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True, type=Path)
    parser.add_argument("--aggregation", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = inspect(args.study, args.aggregation)
    text = json.dumps(report, indent=2)
    args.output.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
