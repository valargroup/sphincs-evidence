# SLH-DSA signing on the custody machine

Signing times for the four standard SHA-2 SLH-DSA sets (128f, 128s, 192f, 192s) on the machine that timed the
custody profile, with the custody signer rerun in the same session as a control.

## Machine

DigitalOcean Premium Intel droplet, eight vCPUs, no SHA-NI. The container was
pinned to vCPUs 4–7 (`docker run --cpuset-cpus 4-7`), as in the custody run.
Built and run in `rust:1.87.0-bookworm` (linux/amd64), release profile.

## What was timed

- `slh-*.csv`: RustCrypto `slh-dsa` 0.0.3 with SHA-2 seed-state caching
  (valargroup/signatures, a fork of RustCrypto/signatures, at commit 8a3d495). One key from fixed seeds per set,
  then the same 30 messages as the custody run, each signed deterministically
  with an empty context and verified outside the timer. `setup_s` is key
  generation. Three runs (a, b, c), each a fresh process.
- `zpq-*.csv`: the proposal's custody signer (valargroup/pq-transparent-hash-scheme
  at commit 9458f21, `examples/custody_timing.rs`), three fresh runs, as a check
  that the machine matches the published custody figures.

Signing is single-threaded for every signer; custody key setup uses all four
vCPUs. The 90th percentile is by nearest rank over the 90 signatures of each
set.

## Reproducing

`run.sh` runs inside the container with the signer sources mounted at
`/work/signatures` and `/work/zpq`, the harness at `/work/bench`, and results
written to `/work/out`. `bench/Cargo.lock` and `zpq.Cargo.lock` are the lockfiles of the
run. `summary.json` holds the medians and 90th percentiles; the control's
90th percentile came out 6% above the published custody figure (151 ms
against 143 ms).
