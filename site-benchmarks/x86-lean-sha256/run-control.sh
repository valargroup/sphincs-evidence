#!/bin/bash
# The custody signer as a control, in rust:1.87.0-bookworm pinned to vCPUs 4-7 like the custody run.
set -euo pipefail
export CARGO_TARGET_DIR=/work/target187
cd /work/zpq && cargo build --release --example custody_timing
nproc
grep -c sha_ni /proc/cpuinfo || true
for t in a b c; do /work/target187/release/examples/custody_timing > /work/out/zpq-$t.csv; done
