// Figures the explainer shows, kept free of DOM code so tests can check them.
//
// The pick and its two wallet profiles come from the Pareto search in
// lab/pareto.js, the same model the workbench's Search tab runs.
import { defaultPick, defaults as criteria, evaluate, bitsAt, counterOdds, today, layoutId, chainsOf, lowerPruneOf, verifierBlocks as searchVerifierBlocks } from "./lab/pareto.js";

export { criteria, bitsAt, counterOdds, today, layoutId, chainsOf, lowerPruneOf };

// The layout the search picks. `width` lets the hypertree drawing reuse it.
export const pick = Object.freeze({ ...defaultPick, width: "8" });

// The pick's timings measured on hardware. Each hardware wallet's figures are
// its catalog run's: the Ledgers set up one fresh key, then signed messages 130
// to 159 over USB, and the Keystone bench signed one fixed message three times
// on the device. `evidence` holds their raw output. The regular profile shows
// the Nano S Plus. Custody: three fresh key builds of the scheme's earlier
// 7,860-byte version, each followed by 30 signatures, from results.json in
// site/7860-benchmark.zip. Every p90 uses nearest rank.
const wallets = Object.freeze([
  { device: "Ledger Nano S Plus", run: "522e3911693bdecf595cbc6c", setup: 11.102425, median: 11.8472935, p90: 13.079564, n: 30 },
  { device: "Ledger Flex", run: "8b1750f810313ed9cc5ec2ad", setup: 11.384635, median: 12.1176775, p90: 13.356695, n: 30 },
  { device: "Keystone 3", run: "7d83bad001187d53dbe7fef1", setup: 3.335718, median: 3.557078, p90: null, n: 1 },
]);
export const pickMeasured = Object.freeze({
  evidence: "https://github.com/valargroup/sphincs-evidence/tree/b149d73/bonsai-hardware-wallets",
  archive: "./7860-benchmark.zip",
  wallets,
  regular: wallets[0],
  custody: { setup: 3.134631, builds: 3, p90: 0.142661, n: 90 },
});

// Both wallets run the same layout and produce the same signatures. A regular
// wallet prunes on a Ledger; a high-volume wallet builds every tree in full on an
// x86-64 server. Setup and signing times are measured for the pick and
// predicted for any other layout; `setupModel` and `p90Model` keep the
// predictions.
export function profiles(l = pick) {
  const e = evaluate(l), m = criteria;
  const meas = l === pick ? pickMeasured : null;
  const timing = (setup, p90, run) => (run
    ? { setup: run.setup, p90: run.p90, setupModel: setup, p90Model: p90, measured: run }
    : { setup, p90, setupModel: setup, p90Model: p90, measured: null });
  return {
    e,
    regular: {
      name: "Regular", who: "everyday users", device: "Ledger Nano S Plus", pruned: e.pruned,
      prune: [Math.max(0, l.layers[0] - m.prunedTop), ...lowerPruneOf(l)],
      built: Math.min(l.layers[0], m.prunedTop),
      ...timing(e.regSetup, e.p90, meas?.regular), setupMax: m.regSetupMax, p90Max: m.regP90Max,
      life: e.life, needLog: m.regAtLog, bits: m.regBits,
    },
    custody: {
      name: "High-volume", who: "exchanges, mining pools and other very active servers", device: meas ? "4 x86-64 vCPUs without SHA-NI" : "4-vCPU x86-64 server", pruned: 0,
      prune: l.layers.map(() => 0),
      built: l.layers[0],
      ...timing(e.custSetup, e.custP90, meas?.custody), setupMax: m.custSetupMax, p90Max: m.custP90Max,
      life: e.custLife, needLog: m.custAtLog, bits: m.custBits,
    },
  };
}

// Verifier work of the standard SLH-DSA sets, in the search model's unit:
// hash blocks, a SHA-512 block weighing 1.7 SHA-256 blocks. Parameters are
// FIPS 205's. At these sets a chain step and a FORS leaf are one SHA-256
// block, a tree node is one SHA-512 block, and compressing a one-time public
// key or the FORS roots is counted as the search model counts it. The chain
// steps are the expected number for a random message, checksum included.
export const fips205 = Object.freeze({
  "SHA2-128s": { n: 16, h: 63, d: 7, a: 12, k: 14, lgw: 4 },
  "SHA2-128f": { n: 16, h: 66, d: 22, a: 6, k: 33, lgw: 4 },
  "SHA2-192s": { n: 24, h: 63, d: 7, a: 14, k: 17, lgw: 4 },
  "SHA2-192f": { n: 24, h: 66, d: 22, a: 8, k: 33, lgw: 4 },
});
export function slhVerifierBlocks({ n, h, d, a, k, lgw }) {
  const w = 2 ** lgw, len1 = (8 * n) / lgw, len2 = Math.floor(Math.log2(len1 * (w - 1)) / lgw) + 1;
  // Distribution of the checksum, the sum of (w - 1 - digit) over the message digits.
  let dist = [1];
  for (let i = 0; i < len1; i++) {
    const next = new Array(dist.length + w - 1).fill(0);
    dist.forEach((p, c) => { for (let v = 0; v < w; v++) next[c + v] += p / w; });
    dist = next;
  }
  // The verifier walks w - 1 - digit steps on every chain: on average
  // (w - 1) / 2 for a message digit, and the checksum's own digits exactly.
  let checksumSteps = 0;
  dist.forEach((p, c) => { for (let j = 0; j < len2; j++) checksumSteps += p * (w - 1 - (Math.floor(c / w ** j) % w)); });
  const steps = (len1 * (w - 1)) / 2 + checksumSteps;
  const sha256 = k + d * steps;
  const sha512 = k * a + Math.ceil((n * k + 17) / 128) + h + d * Math.ceil((n * (len1 + len2) + 17) / 128);
  return sha256 + criteria.sha512Weight * sha512;
}
// The pick's verifier work in the same unit.
export const pickVerifierBlocks = (l = pick) => searchVerifierBlocks(l, criteria);
// The pick's verifier calls, unweighted: SHA-256 and SHA-512 compressions.
export function pickVerifierCalls(l = pick) {
  const sha256 = searchVerifierBlocks(l, { ...criteria, sha512Weight: 0 });
  return { sha256, sha512: searchVerifierBlocks(l, { ...criteria, sha512Weight: 1 }) - sha256 };
}
// The search reports verifier work relative to the previous layout; this
// turns that ratio back into hashes.
export const verifierHashes = (work) => work * searchVerifierBlocks(today, criteria);

// Winternitz width of the top layer and of the layers below it, for the
// hypertree drawing.
export const topWidth = (l) => (l.width === "top16" ? 16 : Number(l.width));
export const lowerWidth = (l) => (l.width === "16" ? 16 : 8);

// The 2:1 rule on the search frontier: 10% fewer bytes is worth 20% more
// verifier hashing, since every node relays and checks every signature. A
// layout's cost against a reference is its byte change plus half its
// verifier change, both relative; below zero it beats the reference. Each
// layout is judged at its setting with the fewest verifier hashes.
export const bandwidthRate = 2;
export function ruleAgainst(a, ref) {
  const bytes = a.bytes / ref.bytes - 1, work = a.work / ref.work - 1;
  // For a smaller layout, the most extra hashing its saving pays for.
  const allowed = bytes < 0 ? -bandwidthRate * bytes : null;
  return { bytes, work, allowed, cost: bytes + work / bandwidthRate };
}
// Every frontier layout against the pick, and the one the rule ranks first.
export function ruleCheck(frontier, pickId) {
  const at = (p) => ({ bytes: p.bytes, work: p.best.work });
  const mine = frontier.find((p) => p.id === pickId);
  if (!mine) return null;
  const rows = frontier.map((p) => ({ p, ...ruleAgainst(at(p), at(mine)) }));
  const winner = rows.reduce((a, b) => (b.cost < a.cost - 1e-12 ? b : a));
  return { rows, pick: mine, winner: winner.p };
}
