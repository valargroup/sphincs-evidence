# Bonsai on a laptop

How long do key setup, signing and verification take with the Bonsai reference implementation on a laptop? These are the laptop figures the Bonsai ZIP draft quotes. Every figure is **measured**; the table is copied from `out.txt`.

## Sources

- valargroup/bonsai at commit `a0d7ec57a30cb14848a924ff50327aeedf23703f`, pinned in `Cargo.toml`.
- `src/main.rs`: builds one key per profile, signs 30 fixture messages, then verifies each signature 40 times on one thread.

## Results

Apple M4 Max (Mac16,6), 16 threads, three runs. Each cell is the range over the three runs.

| | Regular | High-volume |
|---|---:|---:|
| Key setup | 0.019 to 0.027 s | 0.220 to 0.331 s |
| Signing, median of 30 | 15.44 to 15.78 ms | 24.49 to 24.94 ms |
| Signing, 90th percentile of 30 | 17.07 to 17.56 ms | 25.54 to 28.55 ms |
| Verification, mean of 1,200, one thread | 63.3 to 69.4 µs | 62.1 to 62.7 µs |

The reference code builds the top tree on every available thread, so the setup times are for 16 threads. Verification is timed on one.

## Limits

- One machine. This is not the phone or the 4-vCPU x86-64 server that the ZIP's requirements name; neither has been measured with the BLAKE2 functions.
- The laptop was not otherwise idle, which shows in the spread of the setup times and in one slow verification pass.

## Rerun

```sh
{ for i in 1 2 3; do echo "# run $i"; cargo run --release -q; done; } > out.txt
```

The first line of `out.txt`, naming the machine and compiler, was added by hand from `sysctl` and `rustc --version`.
