// Screen every layout in the draft ZIP's search space against its three limits
// and print the funnel, the smallest layouts, and how the chosen FORS was sized.
// Node 18 or later, standard library only: node search.mjs

// The three limits from the proposal's "Parameter selection".
const LIMITS = { setup: 40, signP90: 20, bits: 132, lifetime: 2 ** 26, coverage: 0.999 };

// Ledger Nano S Plus constants fitted to 18 device runs (calibration.md).
const LEDGER = {
  fixed: 0.66, // seconds per signature, everything not listed below
  forsLeaf: 0.00056, // seconds per FORS leaf
  ots: { 4: 0.0318, 8: 0.0422, 16: 0.059 }, // seconds per one-time key; width 4 extrapolated
  grindTry: 0.00114, // seconds per randomizer try
  grindP90: 2.3, // 90th percentile of grinding tries over their mean
};

// Winternitz chains per one-time signature of a 160-bit value, by width.
const CHAINS = { 4: 80, 8: 54, 16: 40 };

// The search space.
const WIDTHS = [4, 8, 16];
const LAYERS = [3, 4, 5];
const TOP = [6, 7, 8, 9, 10];
const LOWER = [3, 4, 5, 6, 7, 8, 9];
const TREES = Array.from({ length: 22 }, (_, i) => 10 + i); // 10 to 31
const HEIGHTS = [7, 8, 9, 10, 11];
const MAX_GRIND = 12;

const sum = (v) => v.reduce((a, b) => a + b, 0);

// FORS security at a lifetime and coverage, before grinding. Copied from the
// parameter study (valargroup/pq-transparent, site/lab/security.js at 3c4469f):
// the mean and spread of the chance that a fresh digest lands on a position
// whose needed leaves are all revealed, and a Cantelli bound at the coverage.
const cache = new Map();
function forsBits(trees, height, totalHeight, lifetime, coverage) {
  const sites = 2 ** totalHeight;
  const leaves = 2 ** height;
  const id = [sites, height, trees, lifetime].join("/");
  let m = cache.get(id);
  if (!m) {
    const probability = 1 / sites;
    const mode = Math.floor((lifetime + 1) * probability);
    if (mode > 10000) return 0;
    let mass = 0, first = 0, second = 0, missing = 0;
    const add = (r, w) => {
      const hit = -Math.expm1(r * Math.log1p(-1 / leaves));
      const both = r === 0 ? 0 : Math.max(0, 2 * hit + Math.expm1(r * Math.log1p(-2 / leaves)));
      mass += w;
      first += w * hit ** trees;
      second += w * (hit / leaves + (1 - 1 / leaves) * both) ** trees;
    };
    const odds = probability / (1 - probability);
    add(mode, 1);
    let w = 1;
    for (let r = mode; r > 0 && w > 0; r--) {
      w *= r / ((lifetime - r + 1) * odds);
      add(r - 1, w);
    }
    w = 1;
    for (let r = mode; r < lifetime; r++) {
      const ratio = ((lifetime - r) * odds) / (r + 1);
      const next = w * ratio;
      if (ratio < 1 && next / (1 - ratio) <= 1e-14 * Math.min(first, second)) {
        missing = next / (1 - ratio);
        break;
      }
      w = next;
      add(r + 1, w);
    }
    m = { lower: first / (mass + missing), upper: (first + missing) / mass, second: (second + missing) / mass };
    cache.set(id, m);
  }
  const variance = Math.max(0, m.second - m.lower ** 2) / sites;
  const upper = m.upper + Math.sqrt((variance * coverage) / (1 - coverage));
  return -Math.log2(Math.min(1, upper));
}

// Lower-layer heights as unordered sets: the order does not change size, time or security.
function* multisets(values, n, start = 0) {
  if (n === 0) return yield [];
  for (let i = start; i < values.length; i++)
    for (const rest of multisets(values, n - 1, i)) yield [values[i], ...rest];
}

const size = (w, layers, k, a) => 20 + 20 * k * (a + 1) + 20 * sum(layers) + layers.length * (20 * CHAINS[w] + 4);

function evaluate(w, layers, k, a) {
  const h = sum(layers);
  const setup = LEDGER.ots[w] * 2 ** layers[0];
  const base = forsBits(k, a, h, LIMITS.lifetime, LIMITS.coverage);
  const grind = Math.max(0, Math.ceil(LIMITS.bits - base - 1e-9));
  const lowerKeys = sum(layers.slice(1).map((x) => 2 ** x));
  const fors = LEDGER.forsLeaf * k * 2 ** a;
  const ots = LEDGER.ots[w] * lowerKeys;
  const grinding = LEDGER.grindTry * 2 ** grind;
  const mean = LEDGER.fixed + fors + ots + grinding;
  const p90 = mean + (LEDGER.grindP90 - 1) * grinding;
  return { w, layers, k, a, grind, bits: base + grind, setup, fors, ots, mean, p90, bytes: size(w, layers, k, a) };
}

const funnel = { enumerated: 0, setup: 0, security: 0, signing: 0 };
const survivors = [];
for (const w of WIDTHS)
  for (const d of LAYERS)
    for (const top of TOP)
      for (const lower of multisets(LOWER, d - 1))
        for (const k of TREES)
          for (const a of HEIGHTS) {
            funnel.enumerated++;
            const r = evaluate(w, [top, ...lower], k, a);
            if (r.setup >= LIMITS.setup) continue;
            funnel.setup++;
            if (r.grind > MAX_GRIND) continue;
            funnel.security++;
            if (r.p90 >= LIMITS.signP90) continue;
            funnel.signing++;
            survivors.push(r);
          }

const f1 = (x) => x.toFixed(1);
const row = (r) =>
  `${String(r.bytes).padStart(6)} B  width ${String(r.w).padStart(2)}  layers ${r.layers.join(",").padEnd(12)}` +
  `  FORS ${r.k}x${r.a} g${String(r.grind).padStart(2)}  ${f1(r.bits)} bits  setup ${f1(r.setup).padStart(4)} s  p90 ${f1(r.p90)} s`;

console.log("Funnel");
console.log(`  layouts enumerated               ${funnel.enumerated}`);
console.log(`  set up in under 40 s             ${funnel.setup}`);
console.log(`  reach 132 bits with <= 12 grind  ${funnel.security}`);
console.log(`  sign within 20 s at p90          ${funnel.signing}`);

survivors.sort((x, y) => x.bytes - y.bytes || x.p90 - y.p90);
console.log("\nSmallest survivor at each width");
for (const w of WIDTHS) {
  const best = survivors.find((r) => r.w === w);
  if (best) console.log(row(best));
}
console.log("\nSmallest width-8 sizes (one line per size)");
const seen = new Set();
for (const r of survivors.filter((r) => r.w === 8)) {
  if (seen.has(r.bytes)) continue;
  seen.add(r.bytes);
  console.log(row(r));
  if (seen.size === 3) break;
}

// How the chosen FORS was sized: with the chosen hypertree fixed, every FORS
// shape that reaches 132 bits, by bytes, with its share of the 20 s budget.
const chosen = [9, 6, 7, 7];
const c = evaluate(8, chosen, 16, 9);
const left = LIMITS.signP90 - LEDGER.fixed - c.ots;
console.log(`\nChosen hypertree ${chosen.join(",")} at width 8`);
console.log(`  20 s - ${LEDGER.fixed} s fixed - ${f1(c.ots)} s lower layers = ${f1(left)} s for FORS and grinding at p90`);
console.log("  FORS shapes that reach 132 bits with <= 12 grinding bits, smallest first:");
const shapes = [];
for (const k of TREES)
  for (const a of HEIGHTS) {
    const r = evaluate(8, chosen, k, a);
    if (r.grind <= MAX_GRIND) shapes.push(r);
  }
shapes.sort((x, y) => x.bytes - y.bytes);
for (const r of shapes.slice(0, 8)) {
  const need = r.fors + LEDGER.grindP90 * LEDGER.grindTry * 2 ** r.grind;
  const verdict = r.p90 < LIMITS.signP90 ? "fits" : "over";
  console.log(
    `  ${String(20 * r.k * (r.a + 1)).padStart(5)} B FORS  ${r.k}x${r.a} g${String(r.grind).padStart(2)}` +
      `  ${String(r.k * 2 ** r.a).padStart(6)} leaves  FORS+grind ${f1(need).padStart(4)} s  p90 ${f1(r.p90).padStart(4)} s  ${verdict}`,
  );
}
