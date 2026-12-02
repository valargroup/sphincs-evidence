# Two signer profiles at 160 bits

Which layout lets ZPQ-SHA2-160 hold one 160-bit level for two kinds of signer, under the limits set in #pq-transparent on 2026-12-02: key setup at most 30 s, signing at most 25 s, signatures under 8,500 bytes, smaller is better, and verifier work counted in the trade-off.

- **Regular wallets** create keys on a Ledger Nano S Plus and get a shorter lifetime.
- **Custody signers** create keys on a laptop or HSM and get a longer lifetime.

Every number here is **modeled**. FORS security uses the Bonsai model (`pq-transparent-bonsai/site/lab/security.js` at `598e658`), averaged over signing randomness as in `security-target-width`. Ledger times use the draft ZIP's timing model, anchored to the measured 19.68 s p90 of today's layout. None of the new layouts has run on a device.

## How the two profiles share one layout

Both profiles verify under the same rules and produce signatures of the same size. They differ only in how much of the top tree the signer builds:

- **Regular wallets** fix the top p bits of every signing position. Key setup then builds 2^9 top one-time keys (21.6 s on the Ledger) instead of the whole top tree.
- **Custody signers** build the whole top tree once and sign from every position.

A forger's digest can land on any position, and the positions a pruned key never uses have revealed nothing. So a pruned key is exactly as secure as an unpruned tree p levels shorter with p more grinding bits (`../security-target-width/pruned-equiv.mjs`).

Pruning makes a tall top tree affordable. Each extra top level costs 20 bytes and no signing time, because signers cache the top tree. The cost falls on custody key setup: 2^15 to 2^18 one-time keys, which takes about 23 minutes to 3 hours on a Ledger and has not been timed on a laptop.

A pruned key and an unpruned key from the same seed are different keys, with different addresses. Each profile therefore needs its own key-derivation path.

## Result

From 3,166,800 layouts (widths 8 and 16, 3 to 5 layers, top heights 9 to 18, lower heights 4 to 9, 12 to 26 FORS trees of height 8 to 11, 0 to 12 grinding bits), 364,703 are under 8,500 bytes and sign within 24 s at the 90th percentile. The 24 s cap leaves 1 s for model error under the 25 s limit.

| Size | Width | Layers (top first) | FORS | Grind | Prune | Sign p90 | Verifier | Regular: 160 to | Regular at 2^24 / 2^26 / 2^28 | Custody: 160 to | Custody at 2^26 / 2^28 / 2^30 |
|---:|---:|---|---|---:|---:|---:|---:|---:|---|---:|---|
| 8,136 B | 8 | 9,6,7,7 (today) | 16×9 | 8 | 0 | 19.7 s | 1.00× | 2^17.4 | 143.2 / 135.4 / 125.2 | 2^17.4 | 135.4 / 125.2 / 111.4 |
| 8,316 B | 8 | 9,6,6,7 (160 test) | 17×9 | 9 | 0 | 17.9 s | 1.01× | 2^20.3 | 147.6 / 138.3 / 125.9 | 2^20.3 | 138.3 / 125.9 / 109.0 |
| **8,476 B** | 8 | **15,7,7,7** | 17×9 | 9 | 6 | 23.3 s | 1.03× | **2^24.3** | 160.9 / 153.6 / 144.3 | **2^28.3** | 165.6 / 160.7 / 154.9 |
| 8,376 B | 8 | 17,6,6,7 | 15×10 | 9 | 8 | 21.7 s | 1.02× | 2^23.0 | 156.5 / 148.0 / 136.7 | 2^28.1 | 164.7 / 160.3 / 155.0 |
| 8,476 B | 8 | 18,6,6,6 | 17×9 | 9 | 9 | 15.2 s | 1.03× | 2^22.1 | 152.3 / 141.6 / 127.1 | 2^28.3 | 165.6 / 160.7 / 154.9 |
| 8,092 B | 8 | 16,7,8 | 21×9 | 8 | 7 | 23.8 s | 0.92× | 2^23.4 | 155.5 / 135.7 / 109.2 | 2^29.5 | 178.6 / 168.9 / 156.3 |
| 7,596 B | 16 | 13,6,6,6 | 17×10 | 9 | 5 | 23.3 s | 1.37× | 2^24.0 | 160.2 / 147.8 / 130.9 | 2^28.0 | 168.4 / 160.2 / 149.5 |

The bold row is the smallest of the four width-8 layouts that meet all of these at once: 160 bits to 2^24 for regular wallets, 160 bits to 2^28 for custody, and a gentle decline past both. It is 24 bytes under the size limit; the next is 8,496 B (17,6,7,7, 10 grinding bits, 22.0 s). Its regular wallets prune 6 bits and its custody signers build 2^15 top keys. `out-sweep.md` has the full frontier for each lifetime pair.

## What separates the candidates

- **Lifetime for regular wallets.** With the same total height, a shorter top tree means fewer pruned bits and more positions for regular wallets. The 15,7,7,7 layout gives regular wallets 2^30 positions; 17,6,6,7 gives them 2^28. Moving two levels into the lower layers costs signing time (384 one-time keys rebuilt per signature instead of 256), which a smaller FORS partly recovers.
- **Three layers fall off a cliff.** Dropping a layer saves 1,084 bytes and about 10% of verifier work, but regular wallets then have few enough positions that security drops faster the further past the limit a key goes: 8,092 B loses 20 to 27 bits per two doublings past its mark, while the 4-layer layouts lose 7 to 11. The ZIP promises that security declines gradually rather than failing, so these are listed but not recommended.
- **Width 16 is 900 bytes smaller but costs about 1.35× the verifier work.** Under the draft ZIP's 2:1 rate, a 10% smaller signature justifies at most 20% more verifier work, so width 16 is out unless that rate changes.

## Gentle decline

`sweep.mjs` treats a profile as declining gently if it loses at most about 6 bits per doubling past its 160-bit mark. Regular wallets are checked four doublings out (at least 136 bits), because 3-layer layouts lose bits faster the further they go. Custody is checked two doublings out (at least 148 bits). The check is a screen, not a guarantee: read the 2^26 and 2^28 columns before choosing.

## Limits of this study

- Signing times beyond 20 s and with 9 or 10 grinding bits are extrapolated. The model has been checked within 0.2 s for 6 to 8 grinding bits, and it read 0.58 s low at 11 bits.
- Verifier work for width 16 assumes a digit sum of 370, chosen to accept counters about as often as width 8's 229. It has not been measured.
- The firmware and reference signer do not implement pruning yet. A device run of the chosen layout needs pruned key setup in both.

## Rerun

```sh
BONSAI=~/projects/pq-transparent-bonsai node sweep.mjs > out-sweep.md
```

Node 18 or later, standard library only, about a minute.
