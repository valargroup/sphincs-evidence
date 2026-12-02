// Two signer profiles on one verifier layout, at a 160-bit hash width.
//
// Every layout is one set of verifier rules (one signature size). Two signers use it:
// - regular wallets prune the top layer to 2^9 (width 8) or 2^8 (width 16) one-time keys,
//   so a Ledger Nano S Plus builds it within 30 s. They sign from 2^(H - p) positions.
// - custody signers build the whole top tree and sign from all 2^H positions.
// A pruned key's FORS security equals an unpruned tree p levels shorter with p more
// grinding bits (security-target-width/pruned-equiv.mjs): a forger's digest lands on any
// of the 2^H positions, and the 2^H - 2^(H-p) the signer never uses have revealed nothing.
//
// FORS security is averaged over signing randomness (Cantelli term off, coverage 1e-9),
// as in security-target-width. Timings are the draft ZIP's Ledger model anchored to the
// measured 19.68 s p90 of 16x9 g8 on 9,6,7,7.
//
// Usage: BONSAI=~/projects/pq-transparent-bonsai node sweep.mjs
const { security } = await import(process.env.BONSAI + "/site/lab/security.js");

const LIMITS = { bytes: 8500, signP90: 24, keygen: 30 }; // 24 s leaves 1 s of model error under 25 s
const W = {
  8: { chains: 54, sum: 229, steps: 7, ots: 0.0422, builtTop: 9 },
  16: { chains: 40, sum: 370, steps: 15, ots: 0.059, builtTop: 8 }, // digit sum assumed at the same acceptance as width 8
};
const LED = { fixed: 0.66, forsLeaf: 0.00056, grindTry: 0.00114, grindP90: 2.3 };
const TODAY = { w: 8, trees: 16, height: 9, grind: 8, layers: [9, 6, 7, 7] };

const sum = (v) => v.reduce((a, b) => a + b, 0);
const bytes = (l) => 20 * (1 + sum(l.layers) + l.trees * (l.height + 1)) + l.layers.length * (4 + 20 * W[l.w].chains);
const model = (l) => {
  const lower = sum(l.layers.slice(1).map((h) => 2 ** h));
  const grind = LED.grindTry * 2 ** l.grind;
  const mean = LED.fixed + LED.forsLeaf * l.trees * 2 ** l.height + W[l.w].ots * lower + grind;
  return mean + (LED.grindP90 - 1) * grind;
};
const p90 = (l) => 19.68 + model(l) - model(TODAY);
// Verifier hash blocks: FORS leaves, Winternitz chain steps left to the verifier, and
// SHA-512 node and endpoint compressions weighted 1.7 (security-target-width/sweep160.mjs).
const blocks = (l) => {
  const w = W[l.w];
  return l.trees + l.layers.length * (w.steps * w.chains - w.sum + 1) +
    1.7 * (l.trees * l.height + Math.ceil((20 * l.trees + 17) / 128) + sum(l.layers) +
      l.layers.length * Math.ceil((20 * w.chains + 17) / 128));
};
const verifier = (l) => blocks(l) / blocks(TODAY);

const cache = new Map();
const fors = (trees, height, H, logq) => {
  const key = `${trees}/${height}/${H}/${logq}`;
  let v = cache.get(key);
  if (v === undefined) {
    v = security({ trees, height, grind: 0, fullHeights: [H], prune: [0] }, Math.round(2 ** logq), 1e-9).floor;
    cache.set(key, v);
  }
  return v;
};
// Bits for each profile at a count; and the largest count (log2) still at 160 bits.
const regular = (r, q) => fors(r.l.trees, r.l.height, r.H - r.p, q) + r.l.grind + r.p;
const custody = (r, q) => fors(r.l.trees, r.l.height, r.H, q) + r.l.grind;
const holds = (bits) => {
  let lo = 0, hi = 36;
  if (bits(0) < 160) return 0;
  for (let i = 0; i < 14; i++) { const m = (lo + hi) / 2; bits(Math.round(m * 100) / 100) >= 160 ? (lo = m) : (hi = m); }
  return lo;
};

function* multisets(values, k, start = 0) {
  if (k === 0) return yield [];
  for (let i = start; i < values.length; i++) for (const rest of multisets(values, k - 1, i)) yield [values[i], ...rest];
}

const COUNTS = [20, 22, 24, 26, 28, 30];
const all = [];
let enumerated = 0;
for (const w of [8, 16])
  for (const d of [3, 4, 5])
    for (let top = 9; top <= 18; top++)
      for (const lower of multisets([4, 5, 6, 7, 8, 9], d - 1))
        for (let trees = 12; trees <= 26; trees++)
          for (const height of [8, 9, 10, 11]) {
            const layers = [top, ...lower], H = sum(layers), p = Math.max(0, top - W[w].builtTop);
            const size = bytes({ w, trees, height, layers });
            enumerated += 13;
            if (size >= LIMITS.bytes || p90({ w, trees, height, grind: 0, layers }) > LIMITS.signP90) continue;
            for (let grind = 0; grind <= 12; grind++) {
              const l = { w, trees, height, grind, layers };
              const t = p90(l);
              if (t > LIMITS.signP90) break;
              const r = { l, H, p, size, p90: t, keygenRegular: W[w].ots * 2 ** (top - p), keygenCustody: W[w].ots * 2 ** top };
              r.reg = Object.fromEntries(COUNTS.map((q) => [q, regular(r, q)]));
              r.cus = Object.fromEntries(COUNTS.map((q) => [q, custody(r, q)]));
              all.push(r);
            }
          }

const f = (x, k = 1) => x.toFixed(k);
console.log(`Enumerated ${enumerated} layouts (widths 8 and 16, 3-5 layers, top 9-18, lower 4-9, 12-26 FORS trees of height 8-11, 0-12 grinding bits).`);
console.log(`${all.length} are under ${LIMITS.bytes} B and sign within ${LIMITS.signP90} s at p90 (modeled). Regular-wallet keygen is 21.6 s (width 8) or 15.1 s (width 16) for all of them.`);

const header = "| Size | Width | Layers | FORS | Grind | Prune | Sign p90 | Verifier | Regular: 160 to | Regular 2^24 / 2^26 / 2^28 | Custody: 160 to | Custody 2^26 / 2^28 / 2^30 |";
const rule = "|---:|---:|---|---|---:|---:|---:|---:|---:|---|---:|---|";
const row = (r) =>
  `| ${r.size} B | ${r.l.w} | ${r.l.layers.join(",")} | ${r.l.trees}×${r.l.height} | ${r.l.grind} | ${r.p} | ${f(r.p90)} s | ${f(verifier(r.l), 2)}× | ` +
  `2^${f(holds((q) => regular(r, q)))} | ${f(r.reg[24])} / ${f(r.reg[26])} / ${f(r.reg[28])} | ` +
  `2^${f(holds((q) => custody(r, q)))} | ${f(r.cus[26])} / ${f(r.cus[28])} / ${f(r.cus[30])} |`;

// Gentle decline: past its 160-bit mark a profile loses at most about 6 bits per doubling.
// Regular wallets are checked four doublings out (at least 136 bits at 2^(n+4)), because
// 3-layer layouts lose bits faster the further they go; custody two doublings out (148 bits).
const REQS = [
  ["Regular 160 to 2^20, custody 160 to 2^26", 20, 26],
  ["Regular 160 to 2^22, custody 160 to 2^26", 22, 26],
  ["Regular 160 to 2^22, custody 160 to 2^28", 22, 28],
  ["Regular 160 to 2^24, custody 160 to 2^28", 24, 28],
];
for (const w of [8, 16])
  for (const [name, rq, cq] of REQS)
    for (const gentle of [false, true]) {
      const pass = all
        .filter((r) => r.l.w === w && r.reg[rq] >= 160 && r.cus[cq] >= 160 && (!gentle || (r.reg[rq + 4] >= 136 && r.cus[Math.min(cq + 2, 30)] >= 148)))
        .sort((a, b) => a.size - b.size || a.p90 - b.p90);
      console.log(`\n### Width ${w}: ${name}${gentle ? ", declining gently" : ""} (${pass.length} layouts)\n`);
      if (!pass.length) continue;
      console.log(header);
      console.log(rule);
      // Frontier: each row signs at least 0.4 s faster than every smaller one.
      let best = Infinity, n = 0;
      for (const r of pass) if (r.p90 < best - 0.4) { best = r.p90; console.log(row(r)); if (++n === 4) break; }
    }

console.log("\n### Shortlist and today's layout\n");
console.log(header);
console.log(rule);
const pick = (w, trees, height, grind, layers) => {
  const l = { w, trees, height, grind, layers }, H = sum(layers), p = Math.max(0, layers[0] - W[w].builtTop);
  const r = { l, H, p, size: bytes(l), p90: p90(l) };
  r.reg = Object.fromEntries(COUNTS.map((q) => [q, regular(r, q)]));
  r.cus = Object.fromEntries(COUNTS.map((q) => [q, custody(r, q)]));
  return r;
};
const todayRow = { ...pick(8, 16, 9, 8, [9, 6, 7, 7]) };
for (const r of [
  todayRow,
  pick(8, 17, 9, 9, [9, 6, 6, 7]),
  pick(8, 17, 9, 9, [15, 7, 7, 7]),
  pick(8, 15, 10, 9, [17, 6, 6, 7]),
  pick(8, 21, 9, 8, [16, 7, 8]),
  pick(16, 17, 10, 9, [13, 6, 6, 6]),
]) console.log(row(r));
