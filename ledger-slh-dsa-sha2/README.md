# SLH-DSA-SHA2 signing on a Ledger (192f and 128s)

How long do standard FIPS 205 SLH-DSA-SHA2-192f and SHA2-128s signatures take on a physical Ledger Nano S Plus (firmware 1.7.0)? The device app signs in pieces and streams the signature to the host over many APDUs, so the device never holds a whole 35,664-byte signature. The host checks every streamed signature byte for byte against an independent reference (`host/expected`).

## Summary

| Measurement | SHA2-192f | SHA2-128s |
|---|---|---|
| Signature / public key size | 35,664 B / 48 B | 7,856 B / 32 B |
| Key generation | 1.02 s | 43.59 s |
| Signing (includes USB transfer) | 29.63 s | 332.43 s (5 min 32.43 s) |
| Stack peak (of 38,104 B) | 12,648 B | 18,880 B |
| Signature check | ok | ok |
| Source | `nanosplus-20261109-100811-run1.csv` | `nanosplus-20261201-223219-run1.csv` |

SHA2-128s has the smallest signature of the sets measured here but signs about 11 times slower than 192f, because each hypertree layer needs 512 WOTS+ key generations instead of 8 (192s does the same, at 651.9 s in `../ledger-hash-alternatives/`).

For 192f, two later runs of a newer build agree: signing 29.65 s with the app's own `sha2` crate (`nanosplus-20261127-175845-run1.csv`) and 29.01 s (`nanosplus-20261127-171924-run1.csv`). The same files also time the Ledger OS's SHA-256/SHA-512 (76.04 s) and `ring`'s portable SHA-2 (31.86 s) for 192f; both are slower than the `sha2` crate, which is why the app uses the crate.

Limits:

- One signature per run (`n=1`), one device. For 192f there are three runs over three weeks with about 2% spread; for 128s there is one run, so no p90 or spread. Neither is a distribution.
- The 2026-11-09 build is not recorded in the CSV. It was run minutes before commit `c1e3fab` (which added 192f and recorded this 29.6 s), so that commit is the closest pin. The 11-27 runs come from the later commits listed below.
- `nanosplus-20261109-095716-run1.csv` (the run just before) is not kept: it printed no signature (aborted).
- The 128s run used a build of the same streaming app with 128s added (commit below). That commit was local to the measuring machine when this was written and was not yet on the `ledger-pq-bench` remote.
- The Apple M4 Max figures for all four sets are in `../slh-dsa-parameter-sets/`.

## Files

Raw output of `host/pq_bench.py` via `device.sh nanosplus`, as written. Times are in microseconds; `pieces` and `chunk_apdus` count hypertree-layer pieces and APDUs.

- `nanosplus-20261109-100811-run1.csv`: SLH-SHA2-192f, `sha2` crate. Primary run.
- `nanosplus-20261127-175845-run1.csv`: 128f and 192f, `sha2` crate against `ring`.
- `nanosplus-20261127-171924-run1.csv`: 128f and 192f, `sha2` crate against the Ledger OS's SHA-2.
- `nanosplus-20261201-223219-run1.csv`: SLH-SHA2-128s, `sha2` crate, 2026-12-01. Includes the device's stack, globals and USB round-trip (4.0 ms).

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench, branch `roman/mac/claude/ledger-slh-streaming` | `c1e3fab0b55737d697f5db34df29156fa97f0f51` | App and host for the 11-09 run (closest pin, see Limits) |
| valargroup/ledger-pq-bench, branch `roman/mac/claude/ledger-os-sha2` | `71cbebb94286a9b0771d99742aaa3cf1da904d81` | App and host for `171924` (OS SHA-2) |
| same branch | `6fa15900ff51c0939d4cc85f631039dcb803b323` | App and host for `175845` (`ring`) |
| valargroup/ledger-pq-bench, local branch `roman/mac/codex/stream-sha2-128s` (not pushed when written) | `e2328968d0f316d3b22876ff38d478d9c1101089` | App and host for the 128s run |

Rerun: build and install with `./device.sh nanosplus 1 SLH-SHA2-192f` (or `SLH-SHA2-128s`) at the commit above, with the device connected and unlocked. The streaming design is explained in that repository's README.
