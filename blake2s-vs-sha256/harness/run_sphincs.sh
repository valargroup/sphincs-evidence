#!/bin/bash
# leanSphincs end-to-end sign/verify with hash counts: 128-bit BLAKE2s vs SHA-256, and level192 SHA2, layered, h=24, forest.
set -eu
. /root/.cargo/env
cd /root/src/sphincs.art
cargo bench -q -p sphincs --features hash-counts --bench configurations --no-run 2>&1 | grep -v warning || true
taskset -c 2 cargo bench -q -p sphincs --features hash-counts --bench configurations -- \
  --families 128,192 --hashes BLAKE2s,SHA-256,SHA2 --heights 24 --shapes layered --variants forest \
  --runs 3 --messages 5 --verify-iters 2000
echo SPHINCS_DONE
