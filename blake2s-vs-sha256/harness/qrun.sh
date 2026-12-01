#!/bin/bash
# qrun.sh <elf> <mode> <iters> <len> [plugin]  -> runs under QEMU mps2-an505 and prints semihosting output + plugin output
set -eu
ELF=$1; MODE=$2; ITERS=$3; LEN=$4; PLUG=${5:-insn}
P=/root/src/qemu-9.2.0/build/tests/tcg/plugins/lib$PLUG.so
ARGS=""
if [ "$PLUG" = "mem" ]; then ARGS=",inline=on,callback=off"; fi
if [ "$PLUG" = "insn" ]; then ARGS=",inline=on"; fi
exec timeout 600 /opt/qemu/bin/qemu-system-arm -M mps2-an505 -nographic -monitor none -serial none \
  -semihosting-config enable=on,target=native \
  -device loader,addr=0x38100000,data=$MODE,data-len=4 \
  -device loader,addr=0x38100004,data=$ITERS,data-len=4 \
  -device loader,addr=0x38100008,data=$LEN,data-len=4 \
  -kernel "$ELF" -plugin "$P$ARGS" -d plugin
