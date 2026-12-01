"""Replay native reference verification with counted OpenSSL SHA compression calls."""
import argparse
import ctypes
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "host"))
import m_balanced as ref


class Hash:
    def __init__(self, lib, counts, algorithm, phase, prefix=None):
        self.block = 64 if algorithm == "SHA256" else 128
        self.word = self.block // 16
        self.ctx = ctypes.create_string_buffer(256)
        self.counts = counts
        self.name = algorithm
        self.phase = phase
        self.transform = getattr(lib, algorithm + "_Transform")
        if prefix is None:
            getattr(lib, algorithm + "_Init")(self.ctx)
        else:
            self.ctx.raw = prefix.ctx.raw

    def compress(self, data):
        assert len(data) == self.block
        self.transform(self.ctx, data)
        self.counts[self.phase, self.name] += 1

    def finish(self, data, prior_length=0):
        length_bytes = self.block // 8
        padded = data + b"\x80"
        padded += bytes((-len(padded)-length_bytes) % self.block)
        padded += ((prior_length + len(data))*8).to_bytes(length_bytes, "big")
        for start in range(0, len(padded), self.block):
            self.compress(padded[start:start+self.block])
        # SHA*_CTX starts with eight native-endian chaining words (OpenSSL sha.h).
        state = self.ctx.raw[:8*self.word]
        return b"".join(state[i:i+self.word][::-1] if sys.byteorder == "little" else state[i:i+self.word]
                        for i in range(0, len(state), self.word))


def measure(lib, vector):
    counts = Counter()
    def hashes(layout, seed):
        def seeded(name):
            prefix = Hash(lib, counts, name, "seed initialization")
            prefix.compress(seed.ljust(prefix.block,b"\0"))
            def digest(address, data):
                phase = {0:"Winternitz chains", 1:"Winternitz endpoints", 2:"Merkle paths",
                         3:"FORS", 4:"FORS"}[address[9]]
                return Hash(lib, counts, name, phase, prefix).finish(data=address+data, prior_length=prefix.block)[:24]
            return digest
        return seeded("SHA256"), seeded("SHA512")

    class Digest:
        def __init__(self, name, data):
            phase = "Winternitz digits" if name == "SHA256" else "message"
            self.value = Hash(lib, counts, name, phase).finish(data)

        def digest(self):
            return self.value

    base = vector[0]
    layout = ref.LAYOUTS["fast-b-fors18x9-mixed"]
    if base == 4:
        layout = replace(layout, wots_bits=2, wots_target=144)
    pk, sig = vector[1:49], vector[85:]
    iteration = int.from_bytes(vector[81:85], "big")
    top = (ref.message_digest(sig[:24], pk, iteration, layout) >> (248-199+18)) & 2047
    with patch.object(ref, "tree_hashes", hashes), patch.object(ref.hashlib, "sha256", lambda d: Digest("SHA256",d)), patch.object(ref.hashlib, "sha512", lambda d: Digest("SHA512",d)):
        assert ref.verify(pk, sig, iteration, layout, top)
    return {phase:{name:counts[phase,name] for name in ("SHA256","SHA512")} for phase in sorted({p for p,n in counts})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("libcrypto")
    parser.add_argument("vectors", nargs="+", type=Path)
    args = parser.parse_args()
    lib = ctypes.CDLL(args.libcrypto)
    for path in args.vectors:
        print(json.dumps({"vector":path.name,"counts":measure(lib,path.read_bytes())}))
