// Prints the modeled figures the Bonsai ZIP draft quotes, from a snapshot of
// the explainer's own model (site/ here, copied from pq-transparent at the
// commit in COMMIT). Nothing here is measured: measured figures are in the
// other directories of this repository.
//
// Usage: node figures.mjs > out.txt
import { readFileSync } from "node:fs";

const here = new URL(".", import.meta.url).pathname;
const { pick, profiles, bitsAt, counterOdds, fips205, slhVerifierBlocks, pickVerifierBlocks, pickVerifierCalls, criteria } =
  await import(`${here}site/model.js`);
const ev = JSON.parse(readFileSync(`${here}site/evidence.json`, "utf8"));
const commit = readFileSync(`${here}COMMIT`, "utf8").trim().slice(0, 12);

const P = profiles(pick), e = P.e, m = criteria;
const f = (x, d = 1) => x.toFixed(d);
const n = (x) => Math.round(x).toLocaleString("en-US");

console.log(`pq-transparent ${commit}; layout ${pick.layers.join(",")}, FORS ${pick.trees}x${pick.height}, ` +
  `lower prune ${pick.lowerPrune.join(",")}, grinding ${pick.grind}, ${pick.chains} chains, digit sum ${pick.digitSum}\n`);

console.log("Signature");
console.log(`  bytes ${n(e.bytes)} = randomizer ${e.sizeParts.randomizer} + FORS ${n(e.sizeParts.fors)} + paths ${e.sizeParts.paths} + one-time signatures ${n(e.sizeParts.ots)}`);
console.log(`  digest bits used ${e.digestBits}`);

console.log("\nLifetimes at 160 bits of FORS security (log2 signatures)");
console.log(`  Regular (prunes ${P.regular.pruned} bits)   2^${f(P.regular.life, 2)}  (${n(2 ** P.regular.life)} signatures)`);
console.log(`  High-volume (no pruning) 2^${f(P.custody.life, 2)}  (${n(2 ** P.custody.life)} signatures)`);

console.log("\nFORS security of real keys, bits (signature counts from site/evidence.json; sources in key-lifetime-usage and ethereum-key-usage)");
const rows = [
  ...ev.usage.zcash.points.map((p) => ["Zcash", p]),
  ...ev.usage.ethereum.points.map((p) => ["Ethereum", p]),
];
for (const [chain, p] of rows) {
  const lq = Math.log2(p.value);
  console.log(`  ${(chain + ", " + p.label).padEnd(62)} ${n(p.value).padStart(11)}  regular ${f(bitsAt(pick, P.regular.pruned, lq)).padStart(5)}  high-volume ${f(bitsAt(pick, 0, lq)).padStart(5)}`);
}

console.log("\nFORS security against signature count, bits");
for (const [name, pruned, lq] of [
  ["Regular", P.regular.pruned, 21.5], ["Regular", P.regular.pruned, 23.9], ["Regular", P.regular.pruned, 24], ["Regular", P.regular.pruned, 26],
  ["High-volume", 0, 28.8], ["High-volume", 0, 30],
]) console.log(`  ${name.padEnd(12)} 2^${f(lq)}  ${f(bitsAt(pick, pruned, lq))}`);

console.log("\nLedger Nano S Plus timing model (regular signer)");
console.log(`  fitted constants: ${m.fixed} s per signature, ${m.forsLeaf} ms per FORS leaf, ${m.otsKey} ms per one-time key, ${m.grindTry} ms per randomizer try, ${m.counterTry} ms per counter try (assumed)`);
console.log(`  key setup, 2^${P.regular.built} top keys            ${f(e.regSetup, 2)} s`);
console.log(`  full top tree, 2^${pick.layers[0]} keys, if built    ${f(e.regSetup * 2 ** (pick.layers[0] - P.regular.built) / 60, 0)} min`);
console.log(`  signing p90                      ${f(e.p90, 2)} s (mean ${f(e.regMean, 2)} s)`);
console.log(`  randomizer tries per signature   ${e.tries} on average, ${f(e.regParts.grinding, 2)} s`);
const odds = counterOdds(pick.digitSum, pick.chains);
console.log(`  counter tries per layer          1 in ${n(1 / odds)} meet the digit sum and zero bit; ${f(e.regParts.counter, 2)} s over ${pick.layers.length} layers`);

console.log("\nx86-64 timing model (high-volume signer, 4 vCPUs without SHA-NI)");
console.log(`  constants: ${m.x86Key} µs per one-time key on one core, ${m.x86Cores}x speedup on 4 vCPUs (raw data not published)`);
console.log(`  key setup ${f(e.custSetup, 2)} s, signing p90 ${f(e.custP90 * 1000, 1)} ms`);

console.log(`\nVerifier work, hash blocks (a SHA-512 block weighs ${m.sha512Weight} SHA-256 blocks)`);
const mine = pickVerifierBlocks(pick), calls = pickVerifierCalls(pick);
console.log(`  This proposal          ${f(mine, 0).padStart(5)}  1.0x   (${n(calls.sha256)} SHA-256 and ${n(calls.sha512)} SHA-512 blocks)`);
const lean = ev.leanSpec.verifyPermutations;
console.log(`  leanSPHINCS            ${String(lean).padStart(5)}  ${f(lean / mine)}x   (Keccak-f permutations, from site/evidence.json leanSpec)`);
for (const [name, params] of Object.entries(fips205)) {
  const b = slhVerifierBlocks(params);
  console.log(`  ${name.padEnd(22)} ${f(b, 0).padStart(5)}  ${f(b / mine)}x`);
}
