#!/bin/bash
# Build and run the native microbenchmark on one pinned core, default sha2 backend and forced soft.
set -eu
. /root/.cargo/env
cd /root/bench/native
cargo build --release -q
cp target/release/native-bench /root/bench/bin/native-default
RUSTFLAGS='--cfg sha2_backend="soft"' CARGO_TARGET_DIR=target-soft cargo build --release -q
cp target-soft/release/native-bench /root/bench/bin/native-soft
for b in default soft; do
  echo "=== $b"; taskset -c 2 /root/bench/bin/native-$b /root/src/sphincs.art/crates
done
echo NATIVE_DONE
