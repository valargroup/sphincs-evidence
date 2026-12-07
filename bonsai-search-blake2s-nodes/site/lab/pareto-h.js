// The Pareto layout search behind the Search, Explore and Choose tabs, free of
// page code so tests can run it.
//
// A setting is one layout (XMSS layer heights, FORS trees and height) at one
// grinding level and one digit sum. The search enumerates settings at a
// 160-bit hash width with Winternitz width 8, keeps those that pass every
// filter for both kinds of wallet, and finds the settings no other passing
// setting beats on bytes, verifier work, regular-wallet lifetime and regular
// signing p90.
//
// Two kinds of wallet share one setting:
// - A regular wallet signs on a Ledger and prunes its top tree to 2^prunedTop
//   one-time keys, so key setup stays short. It may also prune up to
//   maxLowerPrune bits of each lower layer (`lowerPrune`), so it rebuilds
//   2^(height - pruned) keys there. Each pruned bit doubles the randomizer
//   tries per signature, and the security model counts it as a filter bit on
//   fewer signing positions.
// - A high-volume wallet builds every tree in full on an x86-64 host and never
//   prunes.
//
// Regular wallets see only the heights left after pruning and the total
// pruned bits, so a layout with lower-layer pruning signs, verifies and holds
// security exactly like one with those bits moved to the top. Moving them
// down only shortens the high-volume wallet's top tree. The search therefore
// enumerates the regular wallet's view of each layout and moves top bits down
// only as far as high-volume key setup needs (see `arrange`).
//
// A setting has 54 chains per one-time signature, or 53 (`chains`), when the
// counter must also make the digest's top bit zero.
import { security, maxModeledLifetime } from "./security.js";

// Fixed by the hash width, not searched.
export const scheme = Object.freeze({
  hashBytes: 20, // 160-bit hashes, secrets and seeds
  width: 8, // Winternitz width
  chains: 54, // ceil(160 / 3): each chain encodes 3 bits; a setting may drop to 53
  padBits: 2, // 54 × 3 − 160: the last digit's low bits are zero
  counterBytes: 4, // per layer, ground until the digits reach the digit sum
});

// Today's layout: the anchor for signing time and the unit for verifier work.
// It prunes nothing.
export const today = Object.freeze({ layers: [9, 6, 7, 7], trees: 16, height: 9, grind: 8, digitSum: 229 });

// The pick when the page address names none: the 7,812-byte candidate measured
// on a Ledger and a 4-vCPU x86-64 host.
export const defaultPick = Object.freeze({ layers: [16, 8, 8], lowerPrune: [1, 1], chains: 53, trees: 18, height: 10, grind: 0, digitSum: 232 });

export const defaults = Object.freeze({
  // Search space, as inclusive ranges.
  layersMin: 2, layersMax: 4,
  topMin: 6, topMax: 19,
  lowerMin: 3, lowerMax: 9,
  treesMin: 10, treesMax: 40,
  heightMin: 6, heightMax: 12,
  grindMin: 0, grindMax: 12,
  sumMin: 188, sumMax: 252,
  chainsOptions: [53, 54], // chains per one-time signature
  maxLowerPrune: 2, // bits a regular wallet may prune from each lower layer
  // Filters.
  maxBytes: 8500, // signature must be under this
  maxDigestBits: 512, // FORS index bits plus hypertree address bits
  regSetupMax: 30, // s, Ledger key setup
  regP90Max: 25, // s, Ledger signing p90
  regBits: 160, regAtLog: 21, // regular wallet: this many bits at 2^regAtLog signatures
  custSetupMax: 10, // s, high-volume key setup on the x86-64 host
  custP90Max: 1, // s, high-volume signing p90
  custBits: 160, custAtLog: 28, // high-volume wallet: this many bits at 2^custAtLog signatures
  // Models.
  prunedTop: 9, // a regular wallet's top tree keeps 2^prunedTop one-time keys
  fixed: 0.66, // s per Ledger signature, everything not listed below
  forsLeaf: 0.56, // ms per FORS leaf
  otsKey: 42.2, // ms per one-time key
  grindTry: 1.14, // ms per randomizer try
  counterTry: 0.1, // ms per counter try, assumed
  p90Ratio: 2.3, // p90 of the randomizer tries over their mean
  anchorP90: 19.68, // s, measured p90 of today's layout
  x86Key: 196, // µs per one-time key on one x86-64 core without SHA-NI, measured with SHA-2 (62 with SHA-NI)
  x86Cores: 3.9, // measured speedup of high-volume key setup on 4 vCPUs
  custSetupPref: 5, // s, preference, not a filter: high-volume setup the lower-layer split aims for
  sha512Weight: 1.7, // wide-hash block cost in short-hash blocks, set for SHA-512 against SHA-256; not re-measured for BLAKE2b against BLAKE2s
  // Frontier resolution: objectives are compared after rounding to these steps.
  lifeRes: 0.1, // log2 signatures
  p90Res: 0, // seconds, 0 compares exact values
  // Preference, not a filter: regular signing margin under the p90 cap.
  marginPref: 1, // s
});

const sum = (v) => v.reduce((a, b) => a + b, 0);

export const chainsOf = (l) => l.chains ?? scheme.chains;
export const lowerPruneOf = (l) => l.lowerPrune ?? l.layers.slice(1).map(() => 0);

// Probability that the digits of one digest reach each sum. With 54 chains
// all digits are uniform over 0..7 except the last, whose low padBits bits
// are zero. With 53 chains all 53 digits are uniform and the digest's
// remaining top bit must be zero, which halves the odds.
function digitTable(chains) {
  const { width, padBits } = scheme;
  const full = chains === scheme.chains;
  let p = [1];
  for (let i = 0; i < chains; i++) {
    const values = [];
    for (let v = 0; v < width; v += full && i === chains - 1 ? 2 ** padBits : 1) values.push(v);
    const next = new Array(p.length + width - 1).fill(0);
    p.forEach((x, s) => {
      for (const v of values) next[s + v] += x / values.length;
    });
    p = next;
  }
  return full ? p : p.map((x) => x / 2);
}
const digitOdds = new Map([53, 54].map((c) => [c, digitTable(c)]));
export const counterOdds = (s, chains = scheme.chains) => digitOdds.get(chains)?.[s] ?? 0;
export const oddsOf = (l) => counterOdds(l.digitSum, chainsOf(l));
export const likeliestSum = digitOdds.get(scheme.chains).indexOf(Math.max(...digitOdds.get(scheme.chains)));

// The 90th percentile over the mean of the total tries across k layers. Each
// layer's tries are geometric with small success odds, so the total is close
// to a Gamma(k) variable.
const gammaP90 = new Map();
export function triesP90Ratio(k) {
  if (!gammaP90.has(k)) {
    const cdf = (x) => {
      let term = 1, total = 1;
      for (let i = 1; i < k; i++) total += term *= x / i;
      return 1 - Math.exp(-x) * total;
    };
    let lo = 0, hi = 10 * k + 20;
    for (let i = 0; i < 80; i++) {
      const mid = (lo + hi) / 2;
      if (cdf(mid) < 0.9) lo = mid;
      else hi = mid;
    }
    gammaP90.set(k, lo / k);
  }
  return gammaP90.get(k);
}

// Bits a regular wallet prunes: the top tree down to 2^prunedTop keys, plus
// its lower-layer pruning.
export const prunedBits = (l, m) => Math.max(0, l.layers[0] - m.prunedTop) + sum(lowerPruneOf(l));
// One-time key cost scales with the chains each key has.
const keyScale = (l) => chainsOf(l) / scheme.chains;

// Signature bytes: the randomizer, FORS, authentication paths, and per layer
// a counter and the one-time signature.
export function sizeParts(l) {
  const { hashBytes: n, counterBytes } = scheme;
  const chains = chainsOf(l);
  return {
    randomizer: n,
    fors: n * l.trees * (l.height + 1),
    paths: n * sum(l.layers),
    ots: l.layers.length * (counterBytes + n * chains),
  };
}
export const bytes = (l) => sum(Object.values(sizeParts(l)));
export const digestBits = (l) => l.trees * l.height + sum(l.layers);

// Ledger signing time in seconds for a wallet that prunes `pruned` bits in
// all. It rebuilds the lower layers' unpruned one-time keys and the FORS
// instance, tries about 2^(grind + pruned) randomizers, and per layer about
// 1/P(digit sum) counters. `lowerPrune` is the regular wallet's lower-layer
// pruning; a high-volume wallet passes none.
export function ledgerParts(l, m, pruned, lowerPrune = lowerPruneOf(l)) {
  return {
    fixed: m.fixed,
    fors: (m.forsLeaf / 1000) * l.trees * 2 ** l.height,
    lower: (m.otsKey / 1000) * keyScale(l) * sum(l.layers.slice(1).map((h, i) => 2 ** (h - (lowerPrune[i] ?? 0)))),
    grinding: (m.grindTry / 1000) * 2 ** (l.grind + pruned),
    counter: ((m.counterTry / 1000) * l.layers.length) / oddsOf(l),
  };
}
function rawP90(parts, m, layers) {
  return (
    sum(Object.values(parts)) +
    (m.p90Ratio - 1) * parts.grinding +
    (triesP90Ratio(layers) - 1) * parts.counter
  );
}
// Anchored to today's measured p90: the model's difference from today's layout
// added to the measurement.
export function regularSigning(l, m) {
  const parts = ledgerParts(l, m, prunedBits(l, m));
  const base = rawP90(ledgerParts(today, m, 0), m, today.layers.length);
  const p90 = m.anchorP90 + rawP90(parts, m, l.layers.length) - base;
  return { parts, mean: sum(Object.values(parts)), p90 };
}
export const regularSetup = (l, m) => (m.otsKey / 1000) * keyScale(l) * 2 ** Math.min(l.layers[0], m.prunedTop);

// High-volume key setup builds the whole top tree on all cores.
export const custodySetup = (l, m) => (2 ** l.layers[0] * m.x86Key * keyScale(l) * 1e-6) / m.x86Cores;
// High-volume signing on one core with the top tree in memory. FORS leaves,
// randomizer tries and counter tries are priced at the Ledger's ratio to a
// one-time key.
export function custodySigning(l, m) {
  const key = m.x86Key * 1e-6;
  const parts = {
    lower: key * keyScale(l) * sum(l.layers.slice(1).map((h) => 2 ** h)),
    fors: key * (m.forsLeaf / m.otsKey) * l.trees * 2 ** l.height,
    grinding: key * (m.grindTry / m.otsKey) * 2 ** l.grind,
    counter: (key * (m.counterTry / m.otsKey) * l.layers.length) / oddsOf(l),
  };
  const p90 =
    parts.lower + parts.fors + m.p90Ratio * parts.grinding + triesP90Ratio(l.layers.length) * parts.counter;
  return { parts, p90 };
}

// Verifier work in hash blocks: a chain step is one short-hash block, so each
// layer adds 7 × chains − digit sum + 1 blocks; FORS leaves are short-hash
// blocks too, and so is every binary parent in the FORS trees and the XMSS
// trees (H, one BLAKE2s compression each, since valargroup/bonsai PR 40).
// Only the compression of the FORS roots and of each layer's chain ends uses
// the wide hash. The names and the 17 bytes of padding date from the SHA-256
// and SHA-512 version.
export function verifierBlocks(l, m) {
  const { hashBytes: n, width } = scheme;
  const chains = chainsOf(l);
  const sha256 =
    l.trees + l.layers.length * (chains * (width - 1) - l.digitSum + 1) +
    l.trees * l.height +
    sum(l.layers);
  const sha512 =
    Math.ceil((n * l.trees + 17) / 128) +
    l.layers.length * Math.ceil((n * chains + 17) / 128);
  return sha256 + m.sha512Weight * sha512;
}
export const verifierWork = (l, m) => verifierBlocks(l, m) / verifierBlocks(today, m);

// FORS bits at 2^logq signatures under the Bonsai model, averaged over signing
// randomness (the Cantelli term is switched off with a vanishing coverage).
// The model counts only the total pruned bits, so `pruned` is booked on the
// top layer wherever the wallet prunes them.
const averaged = 1e-9;
function profile(l, pruned) {
  return {
    trees: l.trees,
    height: l.height,
    grind: l.grind,
    fullHeights: [...l.layers],
    prune: [pruned, ...l.layers.slice(1).map(() => 0)],
  };
}
export function bitsAt(l, pruned, logq) {
  const count = Math.min(maxModeledLifetime, Math.max(1, Math.round(2 ** logq)));
  return security(profile(l, pruned), count, averaged).floor;
}
// The largest log2 signature count at which `level` bits still hold.
export function lifetime(l, pruned, level) {
  if (bitsAt(l, pruned, 0) < level) return 0;
  const top = Math.log2(maxModeledLifetime);
  if (bitsAt(l, pruned, top) >= level) return top;
  let lo = 0, hi = top;
  for (let i = 0; i < 24; i++) {
    const mid = (lo + hi) / 2;
    if (bitsAt(l, pruned, mid) >= level) lo = mid;
    else hi = mid;
  }
  return lo;
}

function* multisets(values, k, start = 0) {
  if (k === 0) return yield [];
  for (let i = start; i < values.length; i++)
    for (const rest of multisets(values, k - 1, i)) yield [values[i], ...rest];
}
export const range = (lo, hi) => Array.from({ length: Math.max(0, hi - lo + 1) }, (_, i) => lo + i);

// Lower layers are listed in ascending order: their order changes nothing the
// search measures, so each set of heights is searched once. These are the
// heights a regular wallet sees; `arrange` turns them into the layout's tree
// heights.
export function hypertrees(m) {
  const out = [];
  const lowers = range(m.lowerMin, m.lowerMax);
  for (let d = m.layersMin; d <= m.layersMax; d++)
    for (const top of range(m.topMin, m.topMax))
      for (const lower of multisets(lowers, d - 1)) out.push([top, ...lower]);
  return out;
}

// The pruning and chains a layout name carries when they differ from a plain
// layout: lower-layer pruning as "q1,1", 53 chains as "c53".
export const extras = (l) => {
  const q = lowerPruneOf(l);
  return (q.some((x) => x) ? ` q${q.join(",")}` : "") + (chainsOf(l) !== scheme.chains ? ` c${chainsOf(l)}` : "");
};
// The tree heights for a regular wallet's view `view` (heights after its
// lower-layer pruning). Each bit moved from the top to a lower layer halves
// high-volume key setup and changes nothing the regular wallet or the verifier
// does. Moves go one bit at a time to the shortest lower layer, at most
// maxLowerPrune per layer, keeping every height within lowerMax and the top
// at or above the regular wallet's prunedTop. The fewest moves that bring
// high-volume setup within custSetupPref win, else the fewest within
// custSetupMax, else none (the setting then fails the high-volume setup check).
export function arrange(view, chains, m = defaults) {
  const lower = view.slice(1).map((h) => ({ h, q: 0 }));
  const steps = [{ layers: [...view], lowerPrune: lower.map(() => 0) }];
  for (let top = view[0] - 1; top >= m.prunedTop; top--) {
    const open = lower.filter((x) => x.q < m.maxLowerPrune && x.h < m.lowerMax);
    if (!open.length) break;
    const t = open.reduce((a, b) => (b.h < a.h ? b : a));
    t.h++, t.q++;
    const sorted = [...lower].sort((a, b) => a.h - b.h || a.q - b.q);
    steps.push({ layers: [top, ...sorted.map((x) => x.h)], lowerPrune: sorted.map((x) => x.q) });
  }
  const setup = (a) => custodySetup({ ...a, chains }, m);
  return steps.find((a) => setup(a) <= m.custSetupPref) ?? steps.find((a) => setup(a) <= m.custSetupMax) ?? steps[0];
}

export const layoutId = (l) => `${l.layers.join(",")} ${l.trees}×${l.height}${extras(l)}`;
export const settingId = (l) => `${layoutId(l)} g${l.grind} s${l.digitSum}`;
export const same = (a, b) => !!a && !!b && settingId(a) === settingId(b);

// A setting as text for the page address: 16.8.8-18x10-g0-s232-q1.1-c53,
// with -q for lower-layer pruning and -c for 53 chains.
export function encodeSetting(l) {
  const q = lowerPruneOf(l);
  return `${l.layers.join(".")}-${l.trees}x${l.height}-g${l.grind}-s${l.digitSum}` +
    (q.some((x) => x) ? `-q${q.join(".")}` : "") +
    (chainsOf(l) !== scheme.chains ? `-c${chainsOf(l)}` : "");
}
export function decodeSetting(text) {
  const m = /^(\d+(?:\.\d+){0,5})-(\d+)x(\d+)-g(\d+)-s(\d+)(?:-q(\d+(?:\.\d+){0,4}))?(?:-c(5[34]))?$/.exec(String(text ?? ""));
  if (!m) return null;
  const l = { layers: m[1].split(".").map(Number), trees: +m[2], height: +m[3], grind: +m[4], digitSum: +m[5] };
  if (m[6] != null) {
    const q = m[6].split(".").map(Number);
    if (q.length !== l.layers.length - 1) return null;
    l.lowerPrune = q;
  }
  if (m[7] != null) l.chains = +m[7];
  return l;
}

// A setting as the catalog saves it: everything a Ledger measurement depends
// on, with the regular wallet's pruned top height written out rather than
// taken from the criteria, so a run stays attached to exactly what was
// measured.
export function savedSetting(l, m = defaults) {
  const s = {
    layers: [...l.layers], trees: l.trees, height: l.height, grind: l.grind, digitSum: l.digitSum,
    prunedTop: l.prunedTop ?? m.prunedTop,
  };
  // Written only when they differ from a plain layout, so older saved
  // settings keep their keys.
  if (lowerPruneOf(l).some((x) => x)) s.lowerPrune = [...lowerPruneOf(l)];
  if (chainsOf(l) !== scheme.chains) s.chains = chainsOf(l);
  return s;
}
const whole = (v, lo, hi) => Number.isInteger(v) && v >= lo && v <= hi;
export function validateSetting(s) {
  if (!s || !Array.isArray(s.layers) || s.layers.length < 1 || s.layers.length > 6 || !s.layers.every((h) => whole(h, 1, 20)))
    throw Error("A setting needs 1 to 6 XMSS layers, each 1 to 20 high.");
  if (!whole(s.trees, 1, 64) || !whole(s.height, 1, 16)) throw Error("FORS needs 1 to 64 trees, each 1 to 16 high.");
  if (!whole(s.grind, 0, 24)) throw Error("Grinding must be 0 to 24 bits.");
  if (s.chains != null && ![53, 54].includes(s.chains)) throw Error("A setting has 53 or 54 chains.");
  if (s.lowerPrune != null && (!Array.isArray(s.lowerPrune) || s.lowerPrune.length !== s.layers.length - 1 || !s.lowerPrune.every((q, i) => whole(q, 0, s.layers[i + 1] - 1))))
    throw Error("Lower-layer pruning needs one count per lower layer, each below that layer's height.");
  if (!Number.isInteger(s.digitSum) || !oddsOf(s)) throw Error("That digit sum is not reachable.");
  if (!whole(s.prunedTop, 0, s.layers[0])) throw Error("The pruned top height must be between 0 and the top tree's height.");
  return savedSetting(s, { prunedTop: s.prunedTop });
}
// The catalog file name of a saved setting: 18.7.7-18x10-g0-s234-p9.
export const savedKey = (s) => `${encodeSetting(s)}-p${s.prunedTop}`;

// The filters in the order the funnel applies them. `perSum` filters depend
// on the digit sum; the others hold for every sum of a layout.
export const filters = [
  { key: "bytes", label: "Signature size", limit: (m) => `under ${m.maxBytes.toLocaleString("en-US")} B`, value: (l) => bytes(l), pass: (v, m) => v < m.maxBytes },
  { key: "digest", label: "Message digest", limit: (m) => `at most ${m.maxDigestBits} bits`, value: (l) => digestBits(l), pass: (v, m) => v <= m.maxDigestBits },
  { key: "regSetup", label: "Regular key setup", limit: (m) => `at most ${m.regSetupMax} s on a Ledger Nano S Plus`, value: (l, m) => regularSetup(l, m), pass: (v, m) => v <= m.regSetupMax },
  { key: "custSetup", label: "Custody key setup", limit: (m) => `at most ${m.custSetupMax} s on 4 vCPUs`, value: (l, m) => custodySetup(l, m), pass: (v, m) => v <= m.custSetupMax },
  { key: "regP90", label: "Regular signing", perSum: true, limit: (m) => `p90 at most ${m.regP90Max} s on a Ledger`, value: (l, m) => regularSigning(l, m).p90, pass: (v, m) => v <= m.regP90Max },
  { key: "custP90", label: "Custody signing", perSum: true, limit: (m) => `p90 at most ${m.custP90Max} s on x86-64`, value: (l, m) => custodySigning(l, m).p90, pass: (v, m) => v <= m.custP90Max },
  { key: "regBits", label: "Regular security", limit: (m) => `${m.regBits} bits to at least 2^${m.regAtLog} signatures`, value: (l, m) => bitsAt(l, prunedBits(l, m), m.regAtLog), pass: (v, m) => v >= m.regBits },
  { key: "custBits", label: "Custody security", limit: (m) => `${m.custBits} bits at 2^${m.custAtLog} signatures`, value: (l, m) => bitsAt(l, 0, m.custAtLog), pass: (v, m) => v >= m.custBits },
];

// Every filter's value and verdict for one setting.
export function check(l, overrides = {}) {
  const m = { ...defaults, ...overrides };
  return filters.map((f) => {
    const value = f.value(l, m);
    return { key: f.key, label: f.label, limit: f.limit(m), value, pass: f.pass(value, m) };
  });
}

// Every figure the pages show for one setting.
export function evaluate(l, overrides = {}) {
  const m = { ...defaults, ...overrides };
  const pruned = prunedBits(l, m);
  const reg = regularSigning(l, m);
  const cust = custodySigning(l, m);
  const checks = check(l, m);
  return {
    ...l,
    pruned,
    bytes: bytes(l),
    sizeParts: sizeParts(l),
    digestBits: digestBits(l),
    chains: chainsOf(l),
    lowerPrune: [...lowerPruneOf(l)],
    odds: oddsOf(l),
    regSetup: regularSetup(l, m),
    custSetup: custodySetup(l, m),
    regParts: reg.parts,
    regMean: reg.mean,
    p90: reg.p90,
    margin: m.regP90Max - reg.p90,
    tries: 2 ** (l.grind + pruned),
    custParts: cust.parts,
    custP90: cust.p90,
    work: verifierWork(l, m),
    life: lifetime(l, pruned, m.regBits),
    custLife: lifetime(l, 0, m.custBits),
    regAt: Object.fromEntries([20, 21, 22, 24, 26].map((q) => [q, bitsAt(l, pruned, q)])),
    custAt: Object.fromEntries([26, 28, 30].map((q) => [q, bitsAt(l, 0, q)])),
    checks,
    passes: checks.every((c) => c.pass),
  };
}

const step = (v, res) => (res > 0 ? Math.round(v / res) * res : v);
// a is no worse than b on every objective and strictly better on one, after
// rounding lifetime and p90 to the frontier resolution.
function dominates(a, b) {
  return (
    a.bytes <= b.bytes && a.work <= b.work && a.lifeKey >= b.lifeKey && a.p90Key <= b.p90Key &&
    (a.bytes < b.bytes || a.work < b.work || a.lifeKey > b.lifeKey || a.p90Key < b.p90Key)
  );
}

export const rank = (a, b) =>
  a.bytes - b.bytes || a.work - b.work || a.p90 - b.p90 || settingId(a).localeCompare(settingId(b));

// Runs the whole search. Returns the funnel (counted in settings), the
// passing settings, the frontier and the frontier profiles (one per layout,
// with its grinding and digit-sum ranges). Passing rows carry only what the
// tables and chart need; `evaluate` gives the full breakdown of any setting.
export function run(overrides = {}) {
  const m = { ...defaults, ...overrides };
  const trees = range(m.treesMin, m.treesMax);
  const heights = range(m.heightMin, m.heightMax);
  const grinds = range(m.grindMin, m.grindMax);
  const sumsBy = new Map(m.chainsOptions.map((c) => [c, range(m.sumMin, m.sumMax).filter((s) => counterOdds(s, c) > 0)]));
  const removed = filters.map(() => 0);
  const layoutFilters = filters.map((f, i) => [f, i]).filter(([f]) => !f.perSum);
  const early = layoutFilters.filter(([f]) => !["regBits", "custBits"].includes(f.key));
  const late = layoutFilters.filter(([f]) => ["regBits", "custBits"].includes(f.key));
  const iReg = filters.findIndex((f) => f.key === "regP90");
  const iCust = filters.findIndex((f) => f.key === "custP90");
  // Digit sum only adds counter tries to signing time and changes the chain
  // steps the verifier walks, so each sum is a closed-form step from the
  // layout's sum-free figures. These match regularSigning, custodySigning
  // and verifierWork.
  const todayP90 = rawP90(ledgerParts(today, m, 0), m, today.layers.length);
  const todayBlocks = verifierBlocks(today, m);
  const key = m.x86Key * 1e-6;
  let space = 0;
  const passing = [];
  for (const view of hypertrees(m))
    for (const chains of m.chainsOptions) {
      const { layers, lowerPrune } = arrange(view, chains, m);
      const sums = sumsBy.get(chains), n = sums.length;
      const inverse = sums.map((s) => 1 / counterOdds(s, chains));
      for (const t of trees)
      for (const h of heights)
        for (const g of grinds) {
          space += n;
          const l = { layers, lowerPrune, chains, trees: t, height: h, grind: g, digitSum: sums[0] };
          const failEarly = early.find(([f]) => !f.pass(f.value(l, m), m));
          if (failEarly) {
            removed[failEarly[1]] += n;
            continue;
          }
          // Per-sum filters, in funnel order, for every digit sum.
          const k = layers.length;
          const lp = ledgerParts(l, m, prunedBits(l, m));
          const regBase = m.anchorP90 - todayP90 + lp.fixed + lp.fors + lp.lower + m.p90Ratio * lp.grinding;
          const regUnit = (m.counterTry / 1000) * k * triesP90Ratio(k);
          const cp = custodySigning(l, m).parts;
          const custBase = cp.lower + cp.fors + m.p90Ratio * cp.grinding;
          const custUnit = key * (m.counterTry / m.otsKey) * k * triesP90Ratio(k);
          const ok = [];
          for (let i = 0; i < n; i++) {
            const p90 = regBase + regUnit * inverse[i];
            if (!(p90 <= m.regP90Max)) removed[iReg]++;
            else if (!(custBase + custUnit * inverse[i] <= m.custP90Max)) removed[iCust]++;
            else ok.push({ s: sums[i], p90 });
          }
          if (!ok.length) continue;
          const failLate = late.find(([f]) => !f.pass(f.value(l, m), m));
          if (failLate) {
            removed[failLate[1]] += ok.length;
            continue;
          }
          const pruned = prunedBits(l, m);
          const life = lifetime(l, pruned, m.regBits);
          const custLife = lifetime(l, 0, m.custBits);
          const size = bytes(l);
          const blocksAtZero = verifierBlocks({ ...l, digitSum: 0 }, m);
          for (const { s, p90 } of ok) {
            passing.push({
              layers, lowerPrune, chains, trees: t, height: h, grind: g, digitSum: s,
              pruned, bytes: size, work: (blocksAtZero - k * s) / todayBlocks, p90, margin: m.regP90Max - p90, life, custLife,
              lifeKey: step(life, m.lifeRes), p90Key: step(p90, m.p90Res),
            });
          }
        }
    }
  passing.sort(rank);
  // Only settings with no more bytes can dominate, and passing is sorted by bytes.
  const frontier = passing.filter((b, i) => {
    for (let j = 0; j < passing.length && passing[j].bytes <= b.bytes; j++)
      if (j !== i && dominates(passing[j], b)) return false;
    return true;
  });
  const groups = new Map();
  for (const r of frontier) {
    const id = layoutId(r);
    if (!groups.has(id)) groups.set(id, []);
    groups.get(id).push(r);
  }
  const spread = (rows, k) => [Math.min(...rows.map((r) => r[k])), Math.max(...rows.map((r) => r[k]))];
  const profiles = [...groups.values()].map((rows) => ({
    id: layoutId(rows[0]),
    layers: rows[0].layers,
    lowerPrune: rows[0].lowerPrune,
    chains: rows[0].chains,
    trees: rows[0].trees,
    height: rows[0].height,
    pruned: rows[0].pruned,
    bytes: rows[0].bytes,
    grind: spread(rows, "grind"),
    digitSum: spread(rows, "digitSum"),
    work: spread(rows, "work"),
    p90: spread(rows, "p90"),
    life: spread(rows, "life"),
    custLife: rows[0].custLife,
    rows,
  }));
  let left = space;
  const funnel = filters.map((f, i) => {
    left -= removed[i];
    return { key: f.key, label: f.label, limit: f.limit(m), removed: removed[i], left };
  });
  return {
    params: m,
    space,
    sums: Math.max(...[...sumsBy.values()].map((v) => v.length)),
    funnel,
    passing,
    layouts: new Set(passing.map(layoutId)).size,
    layoutGrinds: new Set(passing.map((r) => layoutId(r) + " g" + r.grind)).size,
    frontier,
    profiles,
  };
}

// The setting Choose and Explore start from for a profile: the first by rank
// whose regular signing margin meets the preference, else the first by rank.
export function representative(profile, m = defaults) {
  return profile.rows.find((r) => r.margin >= m.marginPref) ?? profile.rows[0];
}
