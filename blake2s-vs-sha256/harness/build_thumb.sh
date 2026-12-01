#!/bin/bash
# Build the Thumb-2 harness at each opt-level into /root/bench/bin/thumb-O<level>.elf
set -eu
. /root/.cargo/env
cd /root/bench/thumb
export SHA256_ASM=/root/src/hardware-wallet-benchmark/ledger-app/src/crypto/sha256_thumb2.S
export B2S_ASM=/root/src/hardware-wallet-benchmark/ledger-app/src/crypto/blake2s_thumb2.S
mkdir -p /root/bench/bin
for o in ${OPTS:-3 s z}; do
  CARGO_PROFILE_RELEASE_OPT_LEVEL=$o CARGO_TARGET_DIR=target-O$o cargo build --release -q
  cp target-O$o/thumbv8m.main-none-eabi/release/thumb-bench /root/bench/bin/thumb-O$o.elf
  echo "built O$o"
done
