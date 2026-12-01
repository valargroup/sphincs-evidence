#!/usr/bin/env python3
"""Collect public mining payout labels from Foundry's Zcash Info API."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "https://api.zcashinfo.com/api/v1/mining/pools"
ADDRESS = re.compile(r"t[13][123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz]{33}")
HEADINGS = ("address", "category", "entity", "source", "confidence")


def get(url):
    request = Request(url, headers={"User-Agent": "Zcash transparent signatures study"})
    with urlopen(request, timeout=15) as response:
        return json.load(response)


def recognized(pool_name):
    slug = re.sub(r"[^a-z0-9.]+", "-", pool_name.lower()).strip("-")
    for variant in dict.fromkeys((slug, slug.replace(".", ""), slug.replace("-", ""))):
        url = f"{BASE}/{variant}"
        try:
            candidate = get(url)["pool"]
        except HTTPError as error:
            if error.code == 404:
                continue
            raise
        if candidate["name"].casefold() == pool_name.casefold():
            return pool_name, url, candidate["known_addresses"]
    return pool_name, None, ()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.seed.open(newline="", encoding="utf-8") as source:
        rows = {tuple(row[key] for key in HEADINGS) for row in csv.DictReader(source)}
    names = [row["pool_name"] for row in get(f"{BASE}?interval=all")["pools"]
             if row["pool_name"]]
    missing = []
    counts = {}
    with ThreadPoolExecutor(max_workers=3) as workers:
        for name, url, addresses in workers.map(recognized, names):
            if not url:
                missing.append(name)
                continue
            count = 0
            for address in addresses:
                if not ADDRESS.fullmatch(address):
                    continue
                rows.add((address, "miner or mining pool", name, url, "medium"))
                count += 1
            counts[name] = count
    temporary = args.output.with_suffix(".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(HEADINGS)
        writer.writerows(sorted(rows))
    temporary.replace(args.output)
    print(json.dumps({"addresses": len(rows), "pools": counts, "unresolved_slugs": missing}))


if __name__ == "__main__":
    main()
