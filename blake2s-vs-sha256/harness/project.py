#!/usr/bin/env python3
"""Tables and projections from thumb_counts.json (QEMU insns) and the sphincs counts."""
import json, sys
c = json.load(open(sys.argv[1]))
def g(opt, name, ln=0, k="insn"): return c[f"O{opt}|{name}|{ln}"][k]
# Counts from the configurations bench on the droplet (sphincs_results.jsonl)
L192_SIGN_256, L192_SIGN_512, L192_VER_256, L192_VER_512 = 382596, 75944, 876, 247
C128_SIGN, C128_VER, C128_KG = 161654, 461, 247810   # sign: pooled mean of 30 signs (15 BLAKE2s + 15 SHA-256)
pairs = [("asm vs asm", "asm sha256_compress_asm", "asm b2s_compress_asm", "asm SHA-256 (adapter 2-block)", "asm BLAKE2s (b2s_compress_asm)"),
         ("in-repo vs in-repo", "in-repo sha256::compress", "in-repo blake2s::compress", "in-repo sha256::hash", "in-repo blake2s::hash"),
         ("asm SHA vs in-repo BLAKE2s", "asm sha256_compress_asm", "in-repo blake2s::compress", "asm SHA-256 (adapter 2-block)", "in-repo blake2s::hash"),
         ("RustCrypto vs RustCrypto", "sha2 0.11 compress256 (soft)", None, "sha2 0.11 Sha256::digest", "blake2 0.10 Blake2s256::digest"),
         ("asm SHA vs RustCrypto blake2", "asm sha256_compress_asm", None, "asm SHA-256 (adapter 2-block)", "blake2 0.10 Blake2s256::digest")]
for opt in ["3", "s", "z"]:
    print(f"\n### opt-level {opt}")
    print("| comparison | SHA cmp | B2s cmp | ratio | SHA h64 | B2s h64 | ratio | SHA h83 | B2s h83 | ratio | SHA h91 | B2s h91 | ratio |")
    for lab, sc, bc, sh, bh in pairs:
        row = [lab]
        s = g(opt, sc); b = g(opt, bc) if bc else None
        row += [f"{s:.0f}", f"{b:.0f}" if b else "n/a", f"{b/s:.2f}" if b else "n/a"]
        for ln in (64, 83, 91):
            s = g(opt, sh, ln); b = g(opt, bh, ln)
            row += [f"{s:.0f}", f"{b:.0f}", f"{b/s:.2f}"]
        print("| " + " | ".join(row) + " |")
    s512 = g(opt, "sha2 0.11 compress512 (soft, 128-B block)")
    print(f"sha2 0.11 compress512: {s512:.0f} insns")
    # level192 projection: SHA-256 part = small hashes (each 83 or 91 B, 2 compressions) -> per-hash cost at 83 B
    print("level192 SHA2 layered h24 forest projection (M insns): sign = n256/2 small hashes x per-83B-hash + n512 x compress512")
    for lab, sh, bh in [("asm", "asm SHA-256 (adapter 2-block)", "asm BLAKE2s (b2s_compress_asm)"),
                        ("in-repo", "in-repo sha256::hash", "in-repo blake2s::hash"),
                        ("RustCrypto", "sha2 0.11 Sha256::digest", "blake2 0.10 Blake2s256::digest")]:
        hs, hb = g(opt, sh, 83), g(opt, bh, 83)
        sign_s = L192_SIGN_256 / 2 * hs + L192_SIGN_512 * s512
        sign_b = L192_SIGN_256 / 2 * hb + L192_SIGN_512 * s512
        ver_s = L192_VER_256 / 2 * hs + L192_VER_512 * s512
        ver_b = L192_VER_256 / 2 * hb + L192_VER_512 * s512
        print(f"  {lab:10} small-hash part only: SHA {L192_SIGN_256/2*hs/1e6:7.1f} B2s {L192_SIGN_256/2*hb/1e6:7.1f} ({hb/hs:.2f}) | "
              f"sign total SHA {sign_s/1e6:7.1f} B2s {sign_b/1e6:7.1f} ({sign_b/sign_s:.2f}) | verify total SHA {ver_s/1e6:.2f} B2s {ver_b/1e6:.2f} ({ver_b/ver_s:.2f})")
    print("128-bit layered h24 forest projection (M insns, same compression counts for both):")
    for lab, sc, bc in [("asm", "asm sha256_compress_asm", "asm b2s_compress_asm"), ("in-repo", "in-repo sha256::compress", "in-repo blake2s::compress")]:
        s, b = g(opt, sc), g(opt, bc)
        print(f"  {lab:10} sign SHA {C128_SIGN*s/1e6:7.1f} B2s {C128_SIGN*b/1e6:7.1f} | verify SHA {C128_VER*s/1e6:.2f} B2s {C128_VER*b/1e6:.2f} | keygen SHA {C128_KG*s/1e6:.0f} B2s {C128_KG*b/1e6:.0f} | ratio {b/s:.2f}")
