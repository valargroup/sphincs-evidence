# SLH-DSA-SHA2-192f signing on a Ledger

How long does a standard FIPS 205 SLH-DSA-SHA2-192f signature take on a physical Ledger Nano S Plus (firmware 1.7.0)? The device app signs in pieces and streams the signature to the host over many APDUs, so the device never holds a whole 35,664-byte signature. The host checks every streamed signature byte for byte against an independent reference (`host/expected`).

## Summary

| Measurement | Value | Source |
|---|---|---|
| Signature / public key size | 35,664 B / 48 B | `nanosplus-20261109-100811-run1.csv` |
| Key generation | 1.02 s | same |
| Signing | 29.63 s | same |
| Stack peak (of 38,104 B) | 12,648 B | same |
| Signature check | ok | same |

Two later runs of a newer build agree: signing 29.65 s with the app's own `sha2` crate (`nanosplus-20261127-175845-run1.csv`) and 29.01 s (`nanosplus-20261127-171924-run1.csv`). The same files also time the Ledger OS's SHA-256/SHA-512 (76.04 s) and `ring`'s portable SHA-2 (31.86 s) for 192f; both are slower than the `sha2` crate, which is why the app uses the crate.

Limits:

- One signature per run (`n=1`), three runs over three weeks, one device. Run-to-run spread is about 2%, but this is not a distribution.
- The 2026-11-09 build is not recorded in the CSV. It was run minutes before commit `c1e3fab` (which added 192f and recorded this 29.6 s), so that commit is the closest pin. The 11-27 runs come from the later commits listed below.
- `nanosplus-20261109-095716-run1.csv` (the run just before) is not kept: it printed no signature (aborted).
- SHA2-128s was not run on a device. This app does not include it, and an earlier one-shot build overflowed the stack. See the ZIP for the M4 Max figure in `../slh-dsa-parameter-sets/`.

## Files

Raw output of `host/pq_bench.py` via `device.sh nanosplus`, as written. Times are in microseconds; `pieces` and `chunk_apdus` count hypertree-layer pieces and APDUs.

- `nanosplus-20261109-100811-run1.csv`: SLH-SHA2-192f, `sha2` crate. Primary run.
- `nanosplus-20261127-175845-run1.csv`: 128f and 192f, `sha2` crate against `ring`.
- `nanosplus-20261127-171924-run1.csv`: 128f and 192f, `sha2` crate against the Ledger OS's SHA-2.

## Sources

| Source | Commit | Used for |
|---|---|---|
| valargroup/ledger-pq-bench, branch `roman/mac/claude/ledger-slh-streaming` | `c1e3fab0b55737d697f5db34df29156fa97f0f51` | App and host for the 11-09 run (closest pin, see Limits) |
| valargroup/ledger-pq-bench, branch `roman/mac/claude/ledger-os-sha2` | `71cbebb94286a9b0771d99742aaa3cf1da904d81` | App and host for `171924` (OS SHA-2) |
| same branch | `6fa15900ff51c0939d4cc85f631039dcb803b323` | App and host for `175845` (`ring`) |

Rerun: build and install with `./device.sh nanosplus 1 SLH-SHA2-192f` at the commit above, with the device connected and unlocked. The streaming design is explained in that repository's README.
