# sphincs-evidence

Measurements behind the parameter and hash choices of the post-quantum transparent signature scheme (a SPHINCS+ derivative for Zcash transparent spends). Each directory holds one experiment: what was measured, the raw output, and the code that produced it.

| Experiment | Question | Measured on | Raw data |
|---|---|---|---|
| [slh-dsa-parameter-sets](slh-dsa-parameter-sets/) | Signing time and size of the NIST SHA2-128s/128f/192s/192f sets | Apple M4 Max | Complete |
| [ledger-15x10-signing](ledger-15x10-signing/) | How long does the proposed 160-bit 15×10 pruned signer take on a hardware wallet? | Ledger Nano S Plus | Complete |
| [ledger-width-18x9](ledger-width-18x9/) | What do 192-bit values cost over 160-bit, at a matched 18×9 layout? | Ledger Nano S Plus | Complete |
| [ledger-hash-alternatives](ledger-hash-alternatives/) | BLAKE2b, BLAKE3 and SHAKE256 against SHA-2 on the device | Ledger Nano S Plus | Complete; SHAKE256 is one signature per set |
| [blake2s-vs-sha256](blake2s-vs-sha256/) | Is BLAKE2s faster than the optimized Thumb-2 SHA-256 for signing, and for verifying? | Ledger Nano S Plus, QEMU, x86-64, Apple M4 Max | Complete; per-signature ratio is projected |
| [sp1-aggregation](sp1-aggregation/) | At what batch size does a proof of many signatures save on-chain bytes? | SP1 prover | Complete; prover rates are assumptions |
| [ledger-slh-dsa-sha2](ledger-slh-dsa-sha2/) | How long do standard SLH-DSA-SHA2-128s and 192f signatures take on a hardware wallet? | Ledger Nano S Plus | Partial: one signature per run for 128s, 192f build of the first run inferred |
| [ledger-lean160](ledger-lean160/) | How does leanSPHINCS compare with the proposal at the same 160-bit width? | Ledger Nano S Plus | Complete; leanSPHINCS's own lifetime model, not the ZIP's |
| [ledger-sphincs-g](ledger-sphincs-g/) | How fast is SPHINCS-G's online signing, and what does a slot refill cost? | Ledger Nano S Plus | Partial: 26 of 30 pairs, no proof step, key generation extrapolated |
| [key-lifetime-usage](key-lifetime-usage/) | How many times do Zcash transparent keys sign? | Zcash mainnet scan | Complete; large scan databases pinned by hash, not committed |
| [ethereum-key-usage](ethereum-key-usage/) | How many times do Ethereum sending keys sign? | Ethereum mainnet, AWS public dataset | Complete; full top-sender ranking pinned by hash, not committed |
| [fors-sizing](fors-sizing/) | Why 16 FORS trees of height 9, and which layouts meet the setup, signing and security limits? | Model fitted to Ledger Nano S Plus runs | Partial: the 18 calibration medians are not traced to their individual runs |
| [two-profiles](two-profiles/) | Which layout holds 160 bits for a pruned regular-wallet signer and an unpruned custody signer under 8,500 bytes and 25 s signing? | Model only (FORS model and anchored Ledger timing) | Partial: no device run; pruning is not implemented in the firmware |
| [fors-reuse-model](fors-reuse-model/) | FORS security after a key signs 2^24 or 2^28 messages | Model | Partial: the 99% floors (136.07, 133.10 bits) are copied from an internal post, their script was not found |
| [attacker-models](attacker-models/) | How likely is one key to be forged in a year, at 160-bit hashes and each profile's lifetime? | Computed from stated budgets and the FORS reuse model | Complete |
| [bonsai-hardware-wallets](bonsai-hardware-wallets/) | How long does the current Bonsai signer take to set up a regular key and sign on hardware wallets? | Ledger Nano S Plus, Ledger Flex, Keystone 3 (ForgeBox) | Complete; Keystone is one message, three runs |
| [bonsai-model](bonsai-model/) | Which ZIP figures are modeled (lifetimes, security of real keys, Ledger timing model, verifier work), and how do they reproduce? | Model only, snapshot of the explainer's code | Complete for the model; the x86-64 per-key constants and the width-16 verifier ratio have no raw data |
| [site-benchmarks](site-benchmarks/) | The runs the Bonsai site serves: the proposal on a Ledger and x86-64, SLH-DSA and leanSPHINCS on x86-64, leanSPHINCS on a Ledger | Ledger Nano S Plus, x86-64 without SHA-NI | Complete, except the iPhone 16e column, which is a summary only |
| [ledger-lean192](ledger-lean192/) | How long does leanSPHINCS adapted to 192-bit values take to sign on a hardware wallet? | Ledger Nano S Plus | Partial: three signatures, app commit inferred |
| [bonsai-search-blake2](bonsai-search-blake2/) | Is the chosen layout still first in the layout search at 15 s limits with the BLAKE2 signer's costs? | Model fitted to one Ledger Nano S Plus run | Complete for the model; it is not first, a 7,612-byte layout is. The server costs and wide-hash weight are not remeasured |
| [bonsai-search-blake2s-nodes](bonsai-search-blake2s-nodes/) | With BLAKE2s tree nodes, is the chosen layout first in the layout search at 15 s limits? | Model fitted to one Ledger Nano S Plus run | Complete for the model; it is eighth or ninth, a 7,492-byte layout is first, and the chosen layout is first only up to a signing limit of about 10.3 to 10.8 s. The server costs and wide-hash weight are not remeasured |
| [bonsai-laptop-timing](bonsai-laptop-timing/) | How long do key setup, signing and verification take with the reference implementation on a laptop? | Apple M4 Max | Complete; one machine, three runs at each of two Bonsai commits |

## Conventions

- Raw output is committed as the tools printed it. Tables in a README are copied from those files, never typed in.
- Each experiment names the exact commits of every source it used, and how to rerun it.
- A number that was projected, modeled or emulated rather than timed on the target says so where it appears.
- Where raw data could not be found, the README says so and lists where it looked.
