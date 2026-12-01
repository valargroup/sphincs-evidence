"""Generate deterministic benchmark signatures and verify them with the Ledger host reference."""
import hashlib
import hmac
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))
import m_balanced as ref


def sign(round_id, base):
    layout = ref.LAYOUTS["fast-b-fors18x9-mixed"]
    if base == 4:
        layout = replace(layout, wots_bits=2, wots_target=144)
    key, _ = ref.top_cache(layout, round_id)
    pub = key[:24]
    sk = ref.seed(5 ^ 240, round_id)
    prf = ref.seed(6 ^ 240, round_id)
    short, long = ref.tree_hashes(layout, pub)
    message = ref.MESSAGE + round_id.to_bytes(4, "big")
    for nonce in range(2**32):
        randomizer = hmac.digest(prf, pub + ref.FORS_DOMAIN + message + nonce.to_bytes(4, "big"), "sha512")[:24]
        digest = ref.message_digest(randomizer, key, round_id, layout) >> (248 - 199)
        index = digest & ((1 << 29) - 1)
        if not ((digest >> 29) & 255 or index & ((7 << 26) | (1 << 17))):
            break
    else:
        raise ValueError("no eligible address")
    sig = bytearray(randomizer)
    tree, leaf = divmod(index, 64)
    roots = []
    for t in range(18):
        selected = (digest >> (199 - 9 * (t + 1))) & 511
        nodes = []
        for i in range(512):
            absolute = t * 512 + i
            secret = short(ref.address(0, tree, 6, leaf, 0, absolute), sk)
            if i == selected:
                sig.extend(secret)
            nodes.append(short(ref.address(0, tree, 3, leaf, 0, absolute), secret))
        for h in range(1, 10):
            sig.extend(nodes[(selected >> (h - 1)) ^ 1])
            nodes = [long(ref.address(0, tree, 3, leaf, h, (t * 512 >> h) + i // 2),
                          nodes[i] + nodes[i+1]) for i in range(0, len(nodes), 2)]
        roots.extend(nodes)
    value = long(ref.address(0, tree, 4, leaf), b"".join(roots))
    top_index = index >> 18
    for layer, (height, retained) in enumerate(zip(reversed(layout.heights), reversed(layout.retained_heights))):
        tree, leaf = divmod(index, 1 << height)
        for counter in range(2**32):
            count = counter.to_bytes(4, "big")
            data = ref.WOTS_DOMAIN + pub + ref.address(layer, tree, 0, leaf) + value + count
            encoded = int.from_bytes(hashlib.sha256(data).digest()[:24], "big")
            digits = [(encoded >> (layout.wots_bits * j)) & (base-1) for j in reversed(range(layout.wots_chains))]
            if sum(digits) == layout.wots_target:
                break
        sig.extend(count)
        nodes = []
        for i in range(1 << retained):
            endpoints = bytearray()
            for j, digit in enumerate(digits):
                secret = short(ref.address(layer, tree, 5, i, j), sk)
                split = digit if i == leaf else 0
                part = ref.chain(short, layer, tree, i, j, secret, 0, split)
                if i == leaf:
                    sig.extend(part)
                endpoints.extend(ref.chain(short, layer, tree, i, j, part, split, base-1))
            nodes.append(long(ref.address(layer, tree, 1, i), endpoints))
        for h in range(1, height + 1):
            if h > retained:
                data = pub + ref.PRUNED_NODE_DOMAIN + ref.address(layer, tree, 2, 0, h-1, 1)
                nodes.append(hmac.digest(prf, data, "sha512")[:24])
            sig.extend(nodes[(leaf >> (h-1)) ^ 1])
            nodes = [long(ref.address(layer, tree, 2, 0, h, i//2), nodes[i] + nodes[i+1])
                     for i in range(0, len(nodes), 2)]
        value = nodes[0]
        index = tree
    assert ref.verify(key, sig, round_id, layout, top_index)
    return bytes([base]) + key + message + sig


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.mkdir(exist_ok=True, parents=True)
    for round_id in range(6):
        for base in (8, 4):
            (output / f"{round_id}-{base}.bin").write_bytes(sign(round_id, base))
