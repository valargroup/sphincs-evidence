#!/usr/bin/env python3
"""Summarize the configurations bench JSON lines: median sign/verify/keygen ns and ns per compression."""
import json, statistics, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.startswith('{')]
by = {}
for r in rows:
    by.setdefault((r['family'], r['hash']), []).append(r)
for (fam, h), rs in by.items():
    sign = [s for r in rs for s in r['sign_ns']]
    ver = [r['verify_ns'] for r in rs]
    kg = [r['keygen_ns'] for r in rs]
    if fam == 128:
        sc = [c for r in rs for c in r['sign_compressions']]
        vc = rs[0]['verify_compressions']; kc = rs[0]['keygen_compressions']
        print(f"{fam} {h:8} sign median {statistics.median(sign)/1e6:7.2f} ms (n={len(sign)}), mean compr {statistics.mean(sc):9.0f}, "
              f"ns/compr {sum(sign)/sum(sc):6.1f} | verify {statistics.median(ver)/1e3:7.1f} us, {vc} compr, {statistics.median(ver)/vc:6.1f} ns/compr | "
              f"keygen {statistics.median(kg)/1e6:6.1f} ms, {kc} compr, {statistics.median(kg)/kc:6.1f} ns/compr")
    else:
        s256 = [c['sha256'] for r in rs for c in r['sign_counts']]; s512 = [c['sha512'] for r in rs for c in r['sign_counts']]
        print(f"{fam} {h:8} sign median {statistics.median(sign)/1e6:7.2f} ms (n={len(sign)}), sha256 {statistics.mean(s256):.0f} (min {min(s256)} max {max(s256)}), "
              f"sha512 mean {statistics.mean(s512):.0f} (min {min(s512)} max {max(s512)}) | verify {statistics.median(ver)/1e3:7.1f} us, counts {rs[0]['verify_counts']} | "
              f"keygen {statistics.median(kg)/1e6:6.1f} ms counts {rs[0]['keygen_counts']}")
