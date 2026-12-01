#!/bin/sh
# Build outside the Ledger tree so its embedded-target Cargo settings do not apply.
set -eu
src=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
out=${1:?usage: build.sh ABSOLUTE_OUTPUT_DIRECTORY}
case "$out" in /*) ;; *) echo 'provide an absolute output path' >&2; exit 2;; esac
mkdir -p "$out/guest/src"
cp "$src/guest/Cargo.toml" "$src/guest/Cargo.lock" "$out/guest/"
cp "$src/guest/src/main.rs" "$out/guest/src/"
cd "$out"
cargo +stable build --release --locked --manifest-path "$src/host/Cargo.toml" --target-dir "$out/host-target"
cd "$out/guest"
case "${2:-single}" in
    single) RUSTUP_TOOLCHAIN=stable cargo prove build --locked --output-directory "$out" --elf-name signature.elf ;;
    batch) RUSTUP_TOOLCHAIN=stable cargo prove build --locked --features batch --output-directory "$out" --elf-name batch.elf ;;
    *) echo 'expected single or batch' >&2; exit 2 ;;
esac
