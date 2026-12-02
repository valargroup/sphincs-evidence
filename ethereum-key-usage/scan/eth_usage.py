"""Signatures per Ethereum sending key, from the AWS public blockchain dataset (no sign-in).

A transaction's sender (from_address) is the key that signed it, and its nonce is how many
transactions that key had sent before. So the number of transactions carrying nonce k equals
the number of keys that signed at least k+1 times; the whole-history distribution needs only the
nonce column. The trailing-window distribution counts transactions per sender directly.

Usage: eth_usage.py <workdir> list|fetch|aggregate|all [--workers N] [--fetch-modes samples,window,nonce,blocks]
Outputs in <workdir>/results: percentiles.csv, top_senders.csv, coverage.json, report.md
"""
import argparse, csv, json, math, pathlib, re, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

END, WIN_START = "2026-11-30", "2025-12-01"
HTTP = "https://aws-public-blockchain.s3.us-east-2.amazonaws.com"
COLS = {"window": ["from_address", "nonce"], "nonce": ["nonce", "transaction_type"],
        "samples": ["from_address", "nonce"], "blocks": ["number", "transaction_count"]}
PS = [(50, 100), (90, 100), (99, 100), (999, 1000), (9999, 10000)]
BUDGETS = [10, 16, 20, 26]


def list_keys(work, table="transactions"):
    out, tok = [], None
    while True:
        q = {"list-type": "2", "prefix": f"v1.0/eth/{table}/"}
        if tok:
            q["continuation-token"] = tok
        body = urllib.request.urlopen(f"{HTTP}/?{urllib.parse.urlencode(q)}", timeout=60).read().decode()
        out += re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", body)
        m = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", body)
        if not m:
            break
        tok = m.group(1)
    (work / f"{table}_keys.txt").write_text("".join(f"{k}\t{s}\n" for k, s in out))
    print(f"listed {len(out)} {table} objects", flush=True)


def select(work, mode):
    files = []
    table = "blocks" if mode == "blocks" else "transactions"
    for line in (work / f"{table}_keys.txt").read_text().splitlines():
        key, size = line.split("\t")
        m = re.search(r"date=(\d{4}-\d{2}-\d{2})/(.+)\.parquet$", key)
        if not m or int(size) == 0 or m.group(1) > END:
            continue
        d = m.group(1)
        if mode == "window" and d < WIN_START:
            continue
        if mode == "samples" and not (d < WIN_START and d.endswith("-15")):
            continue
        files.append((d, m.group(2), "aws-public-blockchain/" + key))
    return files


def fetch(work, mode, workers):
    import pyarrow as pa, pyarrow.parquet as pq
    from pyarrow import fs
    files = select(work, mode)
    dest = work / mode
    dest.mkdir(parents=True, exist_ok=True)
    s3 = fs.S3FileSystem(anonymous=True, region="us-east-2", connect_timeout=20, request_timeout=120)
    lock, done, t0 = threading.Lock(), [0, 0], time.time()

    def one(d, part, key):
        target = dest / f"{d}__{part}.parquet"
        if target.exists():
            return 0
        for attempt in range(6):
            try:
                t = pq.read_table(key, columns=COLS[mode], filesystem=s3, pre_buffer=True)
                t = t.append_column("date", pa.array([d] * t.num_rows))
                tmp = target.with_suffix(".tmp")
                pq.write_table(t, tmp, compression="zstd")
                tmp.rename(target)
                return t.num_rows
            except Exception as e:
                print(f"retry {attempt + 1} {d} {part}: {type(e).__name__}: {str(e)[:150]}", flush=True)
                time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"failed {key}")

    print(f"fetch {mode}: {len(files)} files, {workers} workers", flush=True)
    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(one, *x) for x in files]):
            with lock:
                done[0] += 1; done[1] += f.result()
                if done[0] % 50 == 0 or done[0] == len(files):
                    print(f"  {mode} {done[0]}/{len(files)} files {done[1]:,} rows {time.time() - t0:.0f}s", flush=True)


def labels_for(addrs):
    labels = {}
    al = sorted(addrs)
    for i in range(0, len(al), 20):
        url = ("https://metadata.services.blockscout.com/api/v1/metadata?chainId=1&addresses="
               + ",".join(al[i:i + 20]))
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "curl/8.7.1", "Accept": "application/json"})
                d = json.load(urllib.request.urlopen(req, timeout=30))
                break
            except Exception as e:
                print(f"label retry: {e}", flush=True); time.sleep(3)
        else:
            print("labels unavailable; skipping", flush=True)
            return labels
        for a, v in d.get("addresses", {}).items():
            labels[a.lower()] = [t["name"] for t in v.get("tags", [])]
    return labels


def aggregate(work):
    import duckdb
    res = work / "results"
    res.mkdir(exist_ok=True)
    c = duckdb.connect(str(work / "agg.duckdb"))
    c.execute(f"SET temp_directory='{work}/duck-tmp'; SET preserve_insertion_order=false")
    rows_out, report = [], []

    c.execute(f"""CREATE TABLE IF NOT EXISTS nonce_hist AS SELECT nonce, count(*) c, sum((transaction_type = 4)::INT) type4
        FROM read_parquet('{work}/nonce/*.parquet') GROUP BY nonce""")
    c.execute(f"""CREATE TABLE IF NOT EXISTS senders AS SELECT from_address a, count(*) n, min(nonce) lo, max(nonce) hi
        FROM read_parquet('{work}/window/*.parquet') GROUP BY from_address""")
    c.execute(f"""CREATE TABLE IF NOT EXISTS sampled AS SELECT from_address a, max(nonce) hi, max(date) last_seen
        FROM read_parquet('{work}/samples/*.parquet') GROUP BY from_address HAVING max(nonce) >= 50000""")

    # whole history from the nonce histogram
    hist = c.execute("SELECT nonce, c FROM nonce_hist ORDER BY nonce").fetchall()
    S = dict(hist)
    N, maxn = S.get(0, 0), hist[-1][0]
    total = sum(x[1] for x in hist)
    type4 = c.execute("SELECT sum(type4) FROM nonce_hist").fetchone()[0]
    rises = sum(1 for (_, a), (_, b) in zip(hist, hist[1:]) if b > a)

    def at_most(m):
        return N - S.get(m, 0)

    life = {}
    for p, q in PS:
        need, lo, hi = -(-N * p // q), 1, maxn + 1
        while lo < hi:
            mid = (lo + hi) // 2
            lo, hi = (lo, mid) if at_most(mid) >= need else (mid + 1, hi)
        life[f"p{100 * p / q:g}"] = lo
    life_b = {f">=2^{b}": S.get((1 << b) - 1, 0) for b in BUDGETS}
    rows_out.append({"window": f"lifetime to {END}", "senders": N, "transactions": total, **life,
                     "maximum": maxn + 1, **life_b})

    # trailing window, exact per sender
    n, tx = c.execute("SELECT count(*), sum(n) FROM senders").fetchone()
    win = {}
    for p, q in PS:
        k = -(-n * p // q)
        win[f"p{100 * p / q:g}"] = c.execute(f"SELECT n FROM senders ORDER BY n LIMIT 1 OFFSET {k - 1}").fetchone()[0]
    win_b = {f">=2^{b}": c.execute(f"SELECT count(*) FROM senders WHERE n >= {1 << b}").fetchone()[0] for b in BUDGETS}
    rows_out.append({"window": f"{WIN_START}..{END}", "senders": n, "transactions": tx, **win,
                     "maximum": c.execute("SELECT max(n) FROM senders").fetchone()[0], **win_b})
    gaps = c.execute("SELECT count(*), coalesce(sum(hi - lo + 1 - n), 0) FROM senders WHERE n <> hi - lo + 1").fetchone()

    with open(res / "percentiles.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0])); w.writeheader(); w.writerows(rows_out)

    # top senders: window count, lifetime (final nonce) for active senders and on sampled earlier days
    top_win = c.execute("SELECT a, n, hi + 1 FROM senders ORDER BY n DESC LIMIT 100").fetchall()
    top_life = c.execute("SELECT a, hi + 1 FROM senders ORDER BY hi DESC LIMIT 100").fetchall()
    top_old = c.execute("SELECT a, hi + 1, last_seen FROM sampled ORDER BY hi DESC LIMIT 100").fetchall()
    lab = labels_for({r[0] for r in top_win} | {r[0] for r in top_life} | {r[0] for r in top_old})
    with open(res / "top_senders.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ranking", "rank", "address", "window_count", "lifetime_lower_bound", "last_seen_sample", "labels"])
        for i, (a, k, l) in enumerate(top_win, 1):
            w.writerow(["window_count", i, a, k, l, "", "; ".join(lab.get(a.lower(), []))])
        for i, (a, l) in enumerate(top_life, 1):
            w.writerow(["lifetime_active_in_window", i, a, "", l, "", "; ".join(lab.get(a.lower(), []))])
        for i, (a, l, s) in enumerate(top_old, 1):
            w.writerow(["lifetime_sampled_days", i, a, "", l, s, "; ".join(lab.get(a.lower(), []))])

    blocks = c.execute(f"""SELECT count(*), count(DISTINCT number), min(number), max(number), sum(transaction_count)
        FROM read_parquet('{work}/blocks/*.parquet')""").fetchone()
    cov = {"blocks_rows": blocks[0], "blocks_distinct": blocks[1], "block_min": blocks[2], "block_max": blocks[3],
           "transactions_in_block_headers": blocks[4], "transactions_read_nonce_column": total, "transactions_read_window": tx, "max_nonce": maxn,
           "type4_transactions": type4, "nonce_histogram_rises": rises,
           "window_senders_with_nonce_gaps": gaps[0], "window_missing_nonces": gaps[1],
           "end_date": END, "window_start": WIN_START}
    (res / "coverage.json").write_text(json.dumps(cov, indent=1))
    print(json.dumps(rows_out, indent=1)); print(json.dumps(cov, indent=1))
    print("top window:"); [print(f"  {k:>11,} {l:>11,} {a} {'; '.join(lab.get(a.lower(), []))[:90]}") for a, k, l in top_win[:30]]
    print("top lifetime active:"); [print(f"  {l:>11,} {a} {'; '.join(lab.get(a.lower(), []))[:90]}") for a, l in top_life[:30]]
    print("top lifetime sampled:"); [print(f"  {l:>11,} {s} {a} {'; '.join(lab.get(a.lower(), []))[:90]}") for a, l, s in top_old[:30]]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("work"); ap.add_argument("step")
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--fetch-modes", default="samples,window,nonce,blocks")
    a = ap.parse_args()
    work = pathlib.Path(a.work); work.mkdir(parents=True, exist_ok=True)
    if a.step in ("list", "all"):
        list_keys(work, "transactions"); list_keys(work, "blocks")
    if a.step in ("fetch", "all"):
        for m in a.fetch_modes.split(","):
            fetch(work, m, a.workers)
    if a.step in ("aggregate", "all"):
        aggregate(work)
