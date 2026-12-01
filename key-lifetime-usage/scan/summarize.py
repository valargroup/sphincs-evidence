#!/usr/bin/env python3
"""Summarize a verified archive scan and emit reproducible ranked evidence."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from itertools import groupby
import json
from pathlib import Path
import sqlite3

CUTOFF = 3615768
CUTOFF_HASH = "0000000000cc551ca853dc8117dfc2d1ccfbe7c861f3ca8d2edd15c47d54f1cc"
POOL_SOURCE = "https://zcashinfo.com/learn/pool-attribution/"
PROTOCOL_SOURCE = "https://zips.z.cash/protocol/protocol.pdf"
POOL_TAGS = {
    b"/viabtc/": "ViaBTC",
    b"antpool": "AntPool",
    b"2miners.com": "2Miners",
    b"poolin": "Poolin",
    b"/flypool/": "Flypool",
    b"mining-dutch": "Mining-Dutch",
}
BUDGETS = (10, 16, 20, 40)


def instant(value):
    return datetime.fromtimestamp(value, timezone.utc)


def last_year(value):
    date = instant(value)
    try:
        return int(date.replace(year=date.year - 1).timestamp())
    except ValueError:
        return int(date.replace(year=date.year - 1, day=28).timestamp())


def write_csv(path, headings, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output)
        writer.writerow(headings)
        writer.writerows(rows)


def coverage(db, cutoff, require_complete):
    block = db.execute(
        "SELECT hash,time FROM raw.blocks WHERE height=?", (cutoff,)
    ).fetchone()
    if block is None:
        raise ValueError(f"the scan has not reached the requested cutoff {cutoff}")
    hash_bytes, timestamp = block
    block_hash = hash_bytes[::-1].hex()
    if cutoff == CUTOFF and block_hash != CUTOFF_HASH:
        raise ValueError("the cutoff has a different hash from the independently verified block")
    n, minimum, maximum, size, txs, inputs, resolved, replayed, zero = db.execute(
        """SELECT count(*), min(height), max(height), sum(bytes), sum(transactions),
                  sum(inputs), sum(resolved), sum(replayed), sum(no_signature)
           FROM raw.blocks WHERE height <= ?""", (cutoff,)
    ).fetchone()
    if (minimum, maximum, n) != (0, cutoff, cutoff + 1) or inputs != resolved:
        raise ValueError("block coverage has a gap or some inputs are missing their previous outputs")
    if require_complete and inputs != replayed:
        raise ValueError(f"{inputs - replayed:,} spend scripts still require replay")
    compaction_table = db.execute(
        "SELECT 1 FROM raw.sqlite_master WHERE name='compact_blocks'"
    ).fetchone()
    dropped, bytes_saved = (0, 0)
    if compaction_table:
        dropped, bytes_saved = db.execute(
            """SELECT coalesce(sum(b.transactions - c.retained_transactions), 0),
                      coalesce(sum(b.bytes - c.wire_bytes), 0)
               FROM raw.compact_blocks c JOIN raw.blocks b USING(height)
               WHERE c.height <= ?""", (cutoff,)
        ).fetchone()
    return {
        "fully_shielded_transactions_omitted_during_transport": dropped,
        "raw_block_bytes_saved_during_transport": bytes_saved,
        "cutoff_height": cutoff, "cutoff_hash": block_hash, "cutoff_utc": instant(timestamp).isoformat(),
        "blocks": n, "raw_bytes": size, "transactions": txs, "transparent_inputs": inputs,
        "inputs_resolved": resolved, "inputs_replayed": replayed, "inputs_with_no_signature": zero,
        "inputs_unreplayed": inputs - replayed, "full_study": cutoff == CUTOFF and inputs == replayed,
    }, timestamp


def cluster_wallets(db, cutoff):
    parent = {}
    size = {}
    representative = {}

    def root(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    spends = db.execute(
        """SELECT height, tx, address FROM raw.signatures
           WHERE height <= ? AND address IS NOT NULL ORDER BY rowid""", (cutoff,)
    )
    for _, rows in groupby(spends, key=lambda row: row[:2]):
        addresses = {row[2] for row in rows}
        for address in addresses:
            if address not in parent:
                parent[address] = address
                size[address] = 1
                representative[address] = address
        anchor, *remaining = addresses
        for address in remaining:
            left, right = root(anchor), root(address)
            if left == right:
                continue
            if size[left] < size[right]:
                left, right = right, left
            parent[right] = left
            size[left] += size[right]
            representative[left] = min(representative[left], representative[right])

    db.executescript("""
        DROP TABLE IF EXISTS wallets;
        CREATE TABLE wallets(address TEXT PRIMARY KEY, wallet TEXT NOT NULL) WITHOUT ROWID;
    """)
    db.executemany(
        "INSERT INTO wallets VALUES (?,?)",
        ((address, representative[root(address)]) for address in parent),
    )
    db.execute("CREATE INDEX wallet_members ON wallets(wallet)")
    db.commit()


def counts(db, cutoff, start, end):
    units = {
        "public_key": ("s.key", "", ""),
        "address": ("s.address", "", "AND s.address IS NOT NULL"),
        "inferred_wallet": ("w.wallet", "JOIN wallets w ON w.address=s.address", ""),
    }
    for unit, (column, join, where) in units.items():
        print(f"aggregating {unit}", flush=True)
        db.execute(f"DROP TABLE IF EXISTS {unit}_counts")
        db.execute(f"""
            CREATE TABLE {unit}_counts AS
            WITH occurrences AS (
                SELECT {column} AS entity, min(b.time) AS first_time, max(b.time) AS last_time,
                    min(s.height) AS first_height, max(s.height) AS last_height,
                    count(*) AS observations, sum(b.time BETWEEN ? AND ?) AS recent_observations
                FROM raw.signatures s JOIN raw.blocks b USING(height) {join}
                WHERE s.height <= ? {where}
                GROUP BY {column}, s.key, s.signature
            )
            SELECT entity, min(first_time) AS first_time, max(last_time) AS last_time,
                min(first_height) AS first_height, max(last_height) AS last_height,
                count(*) AS lifetime, sum(recent_observations > 0) AS recent,
                sum(observations) AS observations, sum(recent_observations) AS recent_observations
            FROM occurrences GROUP BY entity
        """, (start, end, cutoff))
        db.commit()


def percentile_rows(db, maturity):
    windows = (
        ("lifetime", "lifetime", "observations", "", ()),
        ("trailing_12_months", "recent", "recent_observations", "WHERE recent > 0", ()),
        ("mature_lifetime", "lifetime", "observations", "WHERE first_time <= ?", (maturity,)),
    )
    for unit in ("public_key", "address", "inferred_wallet"):
        for window, column, obs, where, args in windows:
            counted = 0
            values = []
            for distinct, occurrences in db.execute(
                f"SELECT {column}, {obs} FROM {unit}_counts {where} ORDER BY {column}", args
            ):
                counted += occurrences
                values.append(distinct)
            n = len(values)
            ranks = [values[(n * p + 99) // 100 - 1] if n else None for p in (50, 90, 99)]
            total = sum(values)
            yield [unit, window, n, *ranks, values[-1] if n else None, total, counted,
                   counted - total, *(sum(value >= 1 << power for value in values) for power in BUDGETS)]


def published_labels(path):
    if path is None:
        return {}
    with path.open(newline="", encoding="utf-8") as stream:
        labels = defaultdict(list)
        for row in csv.DictReader(stream):
            confidence = row["confidence"]
            if confidence not in {"high", "medium"}:
                raise ValueError(f"invalid published label confidence: {confidence}")
            labels[row["address"]].append((row["category"], row["entity"], row["source"], confidence))
        return labels


def attributed(rewards, protocol_outputs, direct_labels, indirect_labels, weak_labels):
    direct_labels = set(direct_labels)
    indirect_labels = set(indirect_labels)
    if len({pair[:2] for pair in direct_labels | indirect_labels}) > 1:
        return "unknown", "", "", "conflicting sourced labels", ""
    if direct_labels:
        category, label, source, confidence = min(direct_labels, key=lambda label: label[3] != "high")
        if category != "miner or mining pool" and len(rewards) >= 5:
            return "unknown", "", "", "sourced label conflicts with direct miner-reward spends", source
        return category, label, confidence, "published attribution for a directly observed address", source
    if indirect_labels and len(rewards) < 5:
        category, label, source, _ = sorted(indirect_labels)[0]
        return category, label, "medium", "published attribution for a co-spent cluster member", source
    if len(rewards) >= 5 and len(protocol_outputs) >= 5:
        return "unknown", "", "", "repeated miner-reward and protocol-subsidy spends", PROTOCOL_SOURCE
    if len(rewards) < 5 and len(protocol_outputs) >= 5:
        return "other identified entity", "Protocol subsidy recipient", "medium", (
            f"signed spends of {len(protocol_outputs)} coinbase outputs to published subsidy recipients"
        ), PROTOCOL_SOURCE
    if len(rewards) < 5:
        evidence = f"{len(rewards)} eligible direct coinbase rewards observed"
        if weak_labels:
            evidence += "; published label covers only a small share of the cluster"
        return "unknown", "", "", evidence, ""

    tags_seen = Counter()
    for tag, _ in rewards.values():
        for token, name in POOL_TAGS.items():
            if token in tag.lower():
                tags_seen[name] += 1
    examples = "; ".join(
        f"{height}:{txid[::-1].hex()}" for height, (_, txid) in list(rewards.items())[:3]
    )
    if len(tags_seen) == 1:
        name, matches = tags_seen.most_common(1)[0]
        if matches >= 5:
            return "miner or mining pool", name, "medium", (
                f"{len(rewards)} eligible direct coinbase rewards; {matches} with matching pool tag; {examples}"
            ), POOL_SOURCE
    if len(tags_seen) > 1:
        return "unknown", "", "", f"conflicting pool tags on direct coinbase spends; {examples}", POOL_SOURCE
    return "miner or mining pool", "", "medium", (
        f"{len(rewards)} direct coinbase rewards after excluding protocol recipients; {examples}"
    ), PROTOCOL_SOURCE


def export_outliers(db, unit, path, cutoff, labels, protocol_recipients):
    ranking = db.execute(f"""
        SELECT entity,lifetime,observations,first_time,last_time,first_height,last_height
        FROM {unit}_counts ORDER BY lifetime DESC, entity LIMIT 25
    """).fetchall()
    db.executescript("DROP TABLE IF EXISTS selected; CREATE TABLE selected(entity PRIMARY KEY);")
    db.executemany("INSERT INTO selected VALUES (?)", ((row[0],) for row in ranking))
    if unit == "public_key":
        owner, join = "s.key", ""
    else:
        owner, join = "w.wallet", "JOIN wallets w ON w.address=s.address"

    addresses = defaultdict(Counter)
    rewards = defaultdict(dict)
    protocol_outputs = defaultdict(set)
    payment_addresses = defaultdict(set)
    for entity, address, funding_address, value, height, tag, cb_tx, occurrences in db.execute(f"""
        SELECT {owner}, s.address, s.funding_address, s.funded_value, s.funded_at, c.tag, c.tx, count(*)
        FROM raw.signatures s {join} JOIN selected x ON x.entity={owner}
            LEFT JOIN raw.coinbases c ON c.height=s.funded_at
        WHERE s.height <= ?
        GROUP BY {owner}, s.address, s.funding_address, s.funded_value, s.funded_at
        ORDER BY {owner}, s.funded_at
    """, (cutoff,)):
        if address:
            addresses[entity][address] += occurrences
        if funding_address:
            payment_addresses[entity].add(funding_address)
        if height is not None and value and value > 0:
            if funding_address in protocol_recipients:
                protocol_outputs[entity].add(height)
            else:
                rewards[entity][height] = (tag, cb_tx)

    rows = []
    categories = Counter()
    for rank, (entity, total, observations, first, last, first_height, last_height) in enumerate(ranking, 1):
        ranked_addresses = addresses[entity].most_common(10)
        direct = ()
        indirect = ()
        weak_labels = False
        if unit == "public_key":
            direct = [label for address in payment_addresses[entity] for label in labels.get(address, ())]
        else:
            matched = {address: labels[address] for address in addresses[entity] if address in labels}
            if len(addresses[entity]) == 1:
                direct = [label for candidates in matched.values() for label in candidates]
            else:
                labeled_observations = sum(addresses[entity][address] for address in matched)
                if len(matched) >= 2 or labeled_observations * 10 >= observations:
                    indirect = [label for candidates in matched.values() for label in candidates]
                else:
                    weak_labels = bool(matched)
        category, name, confidence, evidence, source = attributed(
            rewards[entity], protocol_outputs[entity], direct, indirect, weak_labels
        )
        categories[category] += 1
        member_count = len(addresses[entity])
        rows.append([
            rank, entity.hex() if isinstance(entity, bytes) else entity, total, observations,
            observations - total, instant(first).isoformat(), instant(last).isoformat(),
            first_height, last_height, member_count, " ".join(a for a, _ in ranked_addresses),
            category, name, confidence, evidence, source,
        ])
    write_csv(path, [
        "rank", "public_key_or_wallet_representative", "distinct_signatures", "observations",
        "repeated_observations", "first_utc", "last_utc", "first_height", "last_height", "address_count",
        "top_member_addresses", "category", "entity", "confidence", "evidence", "source",
    ], rows)
    return dict(categories)


def write_report(path, report, percentile_table):
    title = "Historical Zcash transparent signatures" if report["full_study"] else "Zcash signature study pilot"
    lines = [
        f"# {title}", "",
        f'Observed {report["blocks"]:,} consecutive Mainnet blocks ending at height '
        f'{report["cutoff_height"]:,} on {report["cutoff_utc"]}. '
        f'Resolved {report["inputs_resolved"]:,} transparent inputs and replayed '
        f'{report["inputs_replayed"]:,} spend scripts.',
        "", "| Population | Window | Members | p50 | p90 | p99 | Maximum |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    populations = {"public_key": "Public key", "address": "Address", "inferred_wallet": "Inferred wallet"}
    windows = {"lifetime": "Observed lifetime", "trailing_12_months": "Trailing 12 months",
               "mature_lifetime": "Lifetime, mature members"}
    for unit, window, n, p50, p90, p99, maximum, *_ in percentile_table:
        formatted = [f"{value:,}" if value is not None else "—" for value in (n, p50, p90, p99, maximum)]
        values = " | ".join(formatted)
        lines.append(f"| {populations[unit]} | {windows[window]} | {values} |")
    lines.extend([
        "", "The budget exceedance counts and repeat counts are in [percentiles.csv](percentiles.csv).",
        "", "## Outliers", "",
    ])
    for unit, breakdown in report["outlier_categories"].items():
        parts = ", ".join(f"{count} {name}" for name, count in sorted(breakdown.items()))
        lines.append(f"- {populations[unit]} top 25 contained {parts}. [Ranked CSV](outliers_{unit}.csv)")
    lines.extend([
        "", "Wallet estimates group single-key addresses spent together and can combine several "
        "participants or split one operator. Signatures are counted only when observed in confirmed "
        "transparent spends. Off-chain signing and future key use are unobservable.", "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cutoff", type=int, default=CUTOFF)
    parser.add_argument("--partial", action="store_true")
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--protocol-recipients", required=True, type=Path)
    args = parser.parse_args()
    if not args.partial and args.cutoff != CUTOFF:
        parser.error("a prefix report requires --partial")
    args.output.mkdir(parents=True, exist_ok=True)
    labels = published_labels(args.labels)
    recipients = set(args.protocol_recipients.read_text().splitlines())
    with sqlite3.connect(args.output / "aggregation.sqlite", uri=True) as db:
        db.execute("PRAGMA temp_store=FILE")
        db.execute("PRAGMA cache_size=-196608")
        db.execute("ATTACH DATABASE ? AS raw", (args.db.resolve().as_uri() + "?mode=ro",))
        report, end = coverage(db, args.cutoff, require_complete=not args.partial)
        start = last_year(end)
        cluster_wallets(db, args.cutoff)
        counts(db, args.cutoff, start, end)
        percentile_table = list(percentile_rows(db, start))
        write_csv(args.output / "percentiles.csv", [
            "unit", "window", "population", "p50", "p90", "p99", "maximum",
            "distinct_signatures", "observations", "repeated_observations",
            *(f"at_least_2^{power}" for power in BUDGETS),
        ], percentile_table)
        report["outlier_categories"] = {
            unit: export_outliers(db, unit, args.output / f"outliers_{unit}.csv", args.cutoff, labels, recipients)
            for unit in ("public_key", "inferred_wallet")
        }
        report["trailing_window_start_utc"] = instant(start).isoformat()
        report["mature_first_confirmed_signature_at_or_before_utc"] = instant(start).isoformat()
        write_report(args.output / "report.md", report, percentile_table)
        (args.output / "coverage.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report))


if __name__ == "__main__":
    main()
