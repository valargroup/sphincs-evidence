# Attacker models

How likely is one key to be forged in a year, at 160-bit hashes and at each profile's lifetime? All figures here are **computed** from stated inputs and the FORS reuse model, not measured. Every table is copied from `out.txt`.

## Method

A forger guesses messages. Each guess costs one hash of the message digest and succeeds with probability 2^−bits, where bits is the smaller of the hash width (160) and the key's FORS security at its signature count. The digest includes the public key, so a guess targets one key; an attacker with many targets gains nothing per key. So the chance one key is forged in a year is the attacker's hashes per year divided by 2^bits.

FORS security comes from the explainer's own model (`site/model.js` `bitsAt` in pq-transparent), averaged over signing randomness, for the chosen layout: hypertree layers 18,7,7, 18 FORS trees of height 10, no grinding. Regular keys prune 9 bits of the top tree on a Ledger; custody keys build all of it.

## Attackers

| Attacker | Hashes a year | Inputs |
|---|---|---|
| Expected | 2^118.2 | Bitcoin's network, 2^95.6 a year, × 625 for a $1 trillion yearly budget, × 10 for cheaper electricity, × 1,000 for more efficient ASICs (factors from pq-transparent `site/evidence.json`) |
| Cross-check | 2^118.7 | All sunlight reaching Earth, 1.74 × 10^17 W, at today's ASIC efficiency of about 10^-11 J per hash |
| Physical ceiling | 2^133.8 | All sunlight reaching Earth, at the Landauer floor kT ln 2 = 2.87 × 10^-21 J per irreversible bit operation at 300 K, with 10^5 bit operations per hash |
| Near the Sun | 2^138.7 | The same collecting area at 0.1 AU (100× the light), run at 1,000 K (10/3 the energy per bit) |

The expected attacker and the cross-check reach the same figure by different routes: one from money, one from energy at today's efficiency.

The ceiling is not an absolute bound. It assumes irreversible computing at room temperature. Colder or reversible hardware would go further, but an attacker at that scale needs decades of construction that others can see, and the response to it is moving to a new scheme rather than widening the hash today.

## Buffers

Each buffer applies to the ceiling on its own, not stacked.

| Buffer | Extra bits |
|---|---:|
| 10× fewer bit operations per hash | 3.3 |
| Near the Sun | 4.9 |
| An attack lasting a century | 6.6 |

At 160 bits the worst single buffer, a century of the ceiling, gives 1 in 764,146 against one key.

## Hash width alone

Chance per year against one key.

| Width | Expected | Physical ceiling | Ceiling for a century |
|---|---|---|---|
| 128 | 1 in 907 | broken in 6 days | broken in 94 min |
| 160 | 1 in 3,894,499,957,322 | 1 in 76,414,555 | 1 in 764,146 |
| 192 | 1 in 1.7 × 10^22 | 1 in 3.3 × 10^17 | 1 in 3.3 × 10^15 |

## Per profile

Chance per year against one key. A mark is the signature count where FORS security falls to 160 bits.

| Profile, signatures | Bits | Expected | Physical ceiling | Near the Sun |
|---|---:|---|---|---|
| Regular, 2^21.48 (mark) | 160.0 | 1 in 3,894,499,957,322 | 1 in 76,414,555 | 1 in 2,547,152 |
| Regular, 2^22 | 156.8 | 1 in 412,083,023,722 | 1 in 8,085,541 | 1 in 269,518 |
| Regular, 2^23 | 149.8 | 1 in 3,275,264,234 | 1 in 64,264 | 1 in 2,142 |
| Regular, 2^24 | 141.6 | 1 in 11,534,654 | 1 in 226 | 1 in 8 |
| Regular, 2^26 | 121.0 | 1 in 7 | broken in 75 min | broken in 3 min |
| Custody, 2^28 | 160.0 | 1 in 3,894,499,957,322 | 1 in 76,414,555 | 1 in 2,547,152 |
| Custody, 2^28.78 (mark) | 160.0 | 1 in 3,894,499,957,322 | 1 in 76,414,555 | 1 in 2,547,152 |
| Custody, 2^30 | 153.8 | 1 in 51,565,213,564 | 1 in 1,011,769 | 1 in 33,726 |

Up to each mark the 160-bit hash sets the level. Past it, the regular profile falls fastest, the price of its small pruned layout: against the expected attacker it stays below 1 in 10 million a year to about 2^24 signatures, while the ceiling reaches 1 in 226 there. Custody FORS security at 2^28 is above 160 bits, so the hash width caps it.

## Differences from the first draft of these figures

- The expected attacker is 2^118.2, not a rounded 2^118, so its odds read about 10% lower (1 in 3.9 trillion at 160 bits, not 4.4 trillion).
- The near-Sun budget is 2^138.7 (4.9 bits over the ceiling), not 2^138.9.
- Custody at 2^28 is capped at the 160-bit hash width; the draft used its uncapped FORS figure of 163.5 bits.

## Files

- `attackers.mjs`: the calculation. It imports the model from a pq-transparent checkout.
- `out.txt`: its output as printed, from pq-transparent `39957c563560`.

## Rerun

```sh
PQ=~/projects/pq-transparent node attackers.mjs
```

Node 22 or later, under a second.
