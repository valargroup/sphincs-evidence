#!/bin/bash
# leanSPHINCS with SHA-256, in rust:1.98.1-bookworm pinned to vCPUs 4-7:
# leanVM's keccak256 helper needs stable AVX-512 intrinsics and cfg_select,
# which Rust 1.87 and 1.89 lack.
set -euo pipefail
export CARGO_TARGET_DIR=/work/target198
cd /work/bench && cargo build --release
for t in a b c; do /work/target198/release/lean-x86-timing > /work/out/lean-$t.csv; done
