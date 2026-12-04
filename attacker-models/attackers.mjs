// Attacker budgets and the yearly chance of forging one key, for the chosen
// layout's two profiles.
//
// budget (hashes a year) = power [W] * one year [s] / energy per hash [J]
// energy per hash at the thermodynamic floor = bit operations * k * T * ln 2
// chance one key is forged in a year = budget / 2^bits
//
// Bits are min(160, FORS bits), FORS averaged over signing randomness, taken
// from the explainer's own model so the numbers match the page.
//
// Usage: node attackers.mjs > out.txt, which reads the model snapshot in
// ../bonsai-model; set PQ to a pq-transparent checkout to use that instead.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

const snapshot = new URL("../bonsai-model", import.meta.url).pathname;
const PQ = process.env.PQ ?? snapshot;
const { bitsAt, pick, profiles } = await import(`${PQ}/site/model.js`);
const ev = JSON.parse(readFileSync(`${PQ}/site/evidence.json`, "utf8"));
const commit = PQ === snapshot
  ? readFileSync(`${PQ}/COMMIT`, "utf8").trim().slice(0, 12)
  : execFileSync("git", ["-C", PQ, "rev-parse", "--short=12", "HEAD"], { encoding: "utf8" }).trim();

const k = 1.380649e-23, year = 365.25 * 86400, l2 = Math.log2;
const floor = (kelvin) => k * kelvin * Math.LN2;
const sunlightOnEarth = 1.74e17; // W, intercepted by Earth's disk
const opsPerHash = 1e5; // irreversible bit operations per SHA-256 compression, roughly 2^16.6

const yearly = (watts, joulesPerHash) => l2((watts * year) / joulesPerHash);
const a = ev.attacker;
const expected = a.bitcoinLog2 + a.factors.reduce((s, f) => s + l2(f.value), 0);
const ceiling = yearly(sunlightOnEarth, opsPerHash * floor(300));
// The same collecting area moved to 0.1 AU gets 100x the light but must run
// hotter; 1,000 K raises the floor's energy per bit by 10/3.
const nearSun = yearly(sunlightOnEarth * 100, opsPerHash * floor(1000));
const sunAtAsics = yearly(sunlightOnEarth, 1e-11); // today's ASICs, about 1e-11 J per hash

const fx = (x, d = 1) => x.toFixed(d);
console.log(`pq-transparent ${commit}; layout ${pick.layers.join(",")}, FORS ${profiles().e.trees}x${profiles().e.height}, grinding ${profiles().e.grind}\n`);
console.log("Budgets, hashes a year (log2)");
console.log(`  Expected attacker          2^${fx(expected)}  Bitcoin 2^${a.bitcoinLog2} x ${a.factors.map((f) => f.value).join(" x ")}`);
console.log(`  Cross-check                2^${fx(sunAtAsics)}  all sunlight on Earth at 1e-11 J per hash (today's ASICs)`);
console.log(`  Physical ceiling           2^${fx(ceiling)}  all sunlight on Earth (${sunlightOnEarth.toExponential(2)} W), ${opsPerHash.toExponential(0)} bit ops per hash at kT ln2, 300 K (${floor(300).toExponential(3)} J)`);
console.log(`  Near the Sun               2^${fx(nearSun)}  same area at 0.1 AU, 1,000 K`);

console.log("\nBuffers on the ceiling, one at a time (bits)");
const buffers = [
  ["10x fewer bit operations per hash", l2(10)],
  ["near the Sun", nearSun - ceiling],
  ["an attack lasting a century", l2(100)],
];
for (const [name, b] of buffers) console.log(`  ${name.padEnd(36)} +${fx(b)}`);

const odds = (budget, bits) => {
  const margin = bits - budget;
  if (margin >= 0) return `1 in ${Math.round(2 ** margin).toLocaleString("en-US")}`;
  const minutes = (2 ** margin * year) / 60;
  return minutes < 120 ? `broken in ${fx(minutes, 0)} min` : minutes < 2880 ? `broken in ${fx(minutes / 60, 0)} h` : `broken in ${fx(minutes / 1440, 0)} days`;
};

console.log("\nHash width alone, chance per year against one key");
for (const bits of [128, 160, 192])
  console.log(`  ${bits}-bit   expected ${odds(expected, bits).padEnd(32)} ceiling ${odds(ceiling, bits).padEnd(28)} ceiling for a century ${odds(ceiling + l2(100), bits)}`);

const P = profiles();
const rows = [
  ["Regular", P.regular.pruned, [P.regular.life, 22, 23, 24, 26]],
  ["Custody", 0, [28, P.custody.life, 30]],
];
console.log("\nPer profile, chance per year against one key");
console.log(`  ${"Profile, signatures".padEnd(26)}${"bits".padStart(6)}   ${"Expected".padEnd(24)}${"Physical ceiling".padEnd(26)}Near the Sun`);
for (const [name, pruned, counts] of rows)
  for (const q of counts) {
    const bits = Math.min(160, bitsAt(pick, pruned, q));
    const label = `${name}, 2^${fx(q, 2)}${q === P.regular.life || q === P.custody.life ? " (mark)" : ""}`;
    console.log(`  ${label.padEnd(26)}${fx(bits).padStart(6)}   ${odds(expected, bits).padEnd(24)}${odds(ceiling, bits).padEnd(26)}${odds(nearSun, bits)}`);
  }
