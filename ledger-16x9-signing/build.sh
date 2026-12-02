#!/bin/sh
set -eu
docker run --rm -v "$PWD":/app -w /app -v /Users/roman/projects/ledger-thumb2-upstream:/lean:ro -e B160_SHA512_ASM=/app/b160-artifacts/pqm4/integer-thumb.s -e B160_SHA256_ASM=/lean/ledger-app/src/crypto/sha256_thumb2.S -v ledger-b160-9677-pair:/app/target -v ledger-cargo-registry:/opt/.cargo/registry -v ledger-cargo-git:/opt/.cargo/git ghcr.io/ledgerhq/ledger-app-builder/ledger-app-dev-tools:latest bash -c 'cargo ledger build nanosplus -- --ignore-rust-version --features mixed-only,thumb2-f,fixed-sha512 && cp target/nanosplus/release/ledger-pq-bench{,.apdu} b160-artifacts/'
