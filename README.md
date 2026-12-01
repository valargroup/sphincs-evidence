# sphincs-evidence

Measurements behind the parameter and hash choices of the post-quantum transparent signature scheme (a SPHINCS+ derivative for Zcash transparent spends). Each directory holds one experiment: what was measured, the raw output, and the code that produced it.

| Experiment | Question | Measured on |
|---|---|---|
| [blake2s-vs-sha256](blake2s-vs-sha256/) | Is BLAKE2s faster than the optimized Thumb-2 SHA-256 for signing on a Ledger, and for verifying? | Ledger Nano S Plus, QEMU (Cortex-M33), x86-64 droplet, Apple M4 Max |

## Conventions

- Raw output is committed as the tools printed it. Tables in a README are copied from those files, never typed in.
- Each experiment names the exact commits of every source it used, and how to rerun it.
- A number that was projected or emulated rather than timed on the target says so where it appears.
