#!/usr/bin/env python3
"""Count guest instructions (libinsn) and memory accesses (libmem) per call under QEMU mps2-an505.
Per call = (count(N) - count(0)) / N; the 'empty' row is the harness loop alone."""
import json, re, subprocess, sys

N = 1000
MODES = {1: "empty loop", 2: "asm sha256_compress_asm", 3: "in-repo sha256::compress", 4: "sha2 0.11 compress256 (soft)",
         5: "asm b2s_compress_asm", 6: "in-repo blake2s::compress",
         7: "asm SHA-256 (adapter 2-block)", 8: "in-repo sha256::hash", 9: "sha2 0.11 Sha256::digest",
         10: "asm BLAKE2s (b2s_compress_asm)", 11: "in-repo blake2s::hash", 12: "blake2 0.10 Blake2s256::digest", 13: "sha2 0.11 compress512 (soft, 128-B block)"}

def run(elf, mode, iters, ln, plug):
    out = subprocess.run(["/root/bench/qrun.sh", elf, str(mode), str(iters), str(ln), plug],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=True).stdout
    if plug == "insn":
        return int(re.search(r"total insns: (\d+)", out).group(1))
    return int(re.search(r"mem accesses: (\d+)", out).group(1))

res = {}
for opt in sys.argv[1:] or ["3", "s", "z"]:
    elf = f"/root/bench/bin/thumb-O{opt}.elf"
    for mode, name in MODES.items():
        for ln in ([0] if mode <= 6 or mode == 13 else [64, 83, 91]):
            row = {}
            for plug in ("insn", "mem"):
                a, b = run(elf, mode, 0, ln, plug), run(elf, mode, N, ln, plug)
                row[plug] = (b - a) / N
            res[f"O{opt}|{name}|{ln}"] = row
            print(f"O{opt:1} {name:34} len {ln:3}: insns {row['insn']:9.1f}  mem {row['mem']:8.1f}", flush=True)
json.dump(res, open("/root/bench/thumb_counts.json", "w"), indent=1)
