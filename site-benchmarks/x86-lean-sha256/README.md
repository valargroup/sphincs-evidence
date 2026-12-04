# leanSPHINCS with SHA-256 on the custody machine

Signing times for leanSPHINCS's published 128-bit set with SHA-256 in place of
Keccak-256, on the same kind of machine that timed the custody profile and the
standard SLH-DSA sets, with the proposal's custody signer rerun as a control.

## Machine

DigitalOcean Premium Intel droplet (s-8vcpu-16gb-intel, nyc1), eight vCPUs,
CPU model DO-Premium-Intel, no SHA-NI. Each container was pinned to vCPUs 4-7
(`docker run --cpuset-cpus 4-7`), as in the custody run. Run on 2026-12-03.

## What was timed

- `lean-*.csv`: `lean_sha256_128`, the experimental port of leanEthereum/leanVM
  e92bc93 `crates/lean_sphincs` that the phone benchmark ran, with every hash
  invocation on SHA-256. One key from a fixed seed, then the same 30 fixture
  messages as the custody run, each signed as its SHA-256 digest (as the phone
  benchmark does) and verified outside the timer. `setup_s` is key
  generation. Three runs (a, b, c), each a fresh process. Built with Rust
  1.98.1: leanVM's keccak256 helper, which the port still uses for byte
  truncation and Merkle paths, does not compile on 1.87 or 1.89.
- `zpq-*.csv`: the proposal's custody signer (valargroup/pq-transparent-hash-scheme
  at commit 9458f21, `examples/custody_timing.rs`), built with Rust 1.87 as in
  the published runs, three fresh runs, as a check on the machine.

Signing is single-threaded. The 90th percentile is by nearest rank over the 90
signatures.

## Results

| Signer | Median | p90 |
| --- | ---: | ---: |
| leanSPHINCS, SHA-256 | 446.2 ms | 508.6 ms |
| Custody control | 139.1 ms | 154.4 ms |

The control's p90 came out 8% above the published custody figure (154 ms
against 143 ms); the SLH-DSA session's control came out 6% above.

## Reproducing

`run-control.sh` and `run-lean.sh` run inside their containers with the
sources mounted under `/work` and results written to `/work/out`.
`bench/Cargo.lock` is the harness lockfile. `build-info.txt` holds the
compiler version and the SHA-256 of both measured executables.
