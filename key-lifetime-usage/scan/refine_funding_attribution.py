#!/usr/bin/env python3
"""Attach the audited ZIP 214 funding-stream attribution to the ranked results."""
import argparse
import csv
import json
from pathlib import Path

ZIP = "https://zips.z.cash/zip-0214"
FUNDING_STREAMS = {
    "t3XyYW8yBFRuMnfvm5KLGFbEVz25kckZXym": "Major Grants",
    "t3dvVE3SQEi7kqNzwrfNePxZ1d4hUyztBA1": "Zcash Foundation",
    "t3cFfPt1Bcvgez9ZbMBFWeZsskxTkPzGCow": "Financial Privacy Fund / Zcash Community Grants",
}


def refine(directory):
    evidence_path = directory / "highest-use-keys.json"
    evidence = json.loads(evidence_path.read_text())
    key_evidence = {entry["public_key"]: entry for entry in evidence["keys"]}
    samples = json.loads((directory / "funding-script-samples.json").read_text())
    checked_funding_sample = any(
        sample["threshold"] == 2 and sample["keys_in_script"] == 3
        and set(sample["previous_output"]) & FUNDING_STREAMS.keys()
        for sample in samples
    )
    if not checked_funding_sample:
        raise ValueError("no verified 2-of-3 sample uses a published funding-stream address")

    path = directory / "outliers_public_key.csv"
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    for field in ("previous_output_address_count", "top_previous_output_addresses"):
        if field not in fields:
            fields.append(field)

    refinements = []
    for row in rows:
        entry = key_evidence.get(row["public_key_or_wallet_representative"])
        if entry is None:
            continue
        by_address = [
            {"address": address, "program": FUNDING_STREAMS[address], "signatures": count}
            for address, count in entry["top_previous_output_addresses"]
            if address in FUNDING_STREAMS
        ]
        explained = sum(item["signatures"] for item in by_address)
        if len(by_address) != 3 or explained * 100 < 99 * entry["distinct_signatures"]:
            raise ValueError("the funding-stream addresses do not explain the reported tail")
        if row["category"] != "other identified entity":
            raise ValueError("the audited classification would change the report category totals")
        entry["funding_streams"] = by_address
        entry["signatures_at_the_three_funding_addresses"] = explained
        row.update(
            entity="ZIP 214 development fund streams",
            confidence="high",
            evidence=(
                f"{explained:,} signatures spent outputs at three ZIP 214 recipient addresses. "
                f"Both keys signed {evidence['inputs_signed_by_both']:,} inputs together. "
                "Verified an on-chain 2-of-3 redeem script at a funding-stream spend."
            ),
            source=ZIP,
            previous_output_address_count=entry["previous_output_addresses"],
            top_previous_output_addresses=" ".join(address for address, _ in entry["top_previous_output_addresses"]),
        )
        refinements.append(entry)

    if len(refinements) != 2:
        raise ValueError("expected exactly two audited key rows")
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)
    evidence["funding_stream_source"] = ZIP
    evidence_path.write_text(json.dumps(evidence, indent=2) + "\n")

    path = directory / "report.md"
    headline = "\n## Why the two busiest keys stand out\n"
    report = path.read_text().split(headline, 1)[0].rstrip()
    first, second = refinements
    path.write_text(report + "\n" + headline + "\n"
        f"The two keys with {first['distinct_signatures']:,} and {second['distinct_signatures']:,} signatures "
        f"signed {evidence['inputs_signed_by_both']:,} inputs together. More than 99.95% of each key's signatures "
        "spent outputs at three recipient addresses designated for Major Grants, the Zcash Foundation, "
        "and the Financial Privacy Fund / Zcash Community Grants. "
        f"[ZIP 214 recipient addresses]({ZIP})\n\n"
        "A chain sample verifies the keys in a 2-of-3 redeem script. "
        "[Signature and address counts](highest-use-keys.json) · [Redeem script samples](funding-script-samples.json)\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    refine(args.results)


if __name__ == "__main__":
    main()
