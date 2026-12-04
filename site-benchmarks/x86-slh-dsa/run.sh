#!/bin/bash
# Inside rust:1.87.0-bookworm, pinned to vCPUs 4-7 like the custody run.
set -euo pipefail
export CARGO_TARGET_DIR=/work/target
(cd /work/zpq && cargo build --release --example custody_timing)
(cd /work/bench && cargo build --release)
nproc
grep -c sha_ni /proc/cpuinfo || true
for trial in a b c; do /work/target/release/examples/custody_timing > /work/out/zpq-$trial.csv; done
for trial in a b c; do /work/target/release/slh-x86-timing > /work/out/slh-$trial.csv; done
echo done
