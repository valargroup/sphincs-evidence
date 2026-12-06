// Reruns the Bonsai layout search (site/lab/pareto.js, unmodified) under its defaults and
// under 15 s / 15 s Ledger limits with Ledger costs recalibrated to the BLAKE2 Thumb-2 run.
// Usage: node rerun.mjs [limits|weights]   ("limits" adds the signing-limit sweep, "weights" the
// wide-hash weight sweep; a few minutes each). Writes out.txt, out-limits.txt or out-weights.txt.
import fs from "node:fs";
const P = await import("./site/lab/pareto.js");
const { measured, fit, keygen, rows: runRows } = await import("./calib.mjs");
const { defaults: d, defaultPick: pick } = P;
const pickId = P.layoutId(pick);
const out = [];
const log = (...a) => { const s = a.join(" "); console.log(s); out.push(s); };

// --- calibrations -----------------------------------------------------------------------
const base = P.evaluate(pick);
const a = measured.setup / base.regSetup, b = measured.p90 / base.p90;
// (a) Scale-only. Signing p90 is linear in these six terms, so scaling them by b scales every
// layout's p90 by b. Setup shares otsKey with signing, so its separate factor a is applied
// by scaling the setup limit instead: setup*a <= 15  <=>  setup*b <= 15*b/a.
const scaleOnly = {
  fixed: d.fixed * b, forsLeaf: d.forsLeaf * b, otsKey: d.otsKey * b, grindTry: d.grindTry * b,
  counterTry: d.counterTry * b, anchorP90: d.anchorP90 * b, regP90Max: 15, regSetupMax: (15 * b) / a,
};
// (b) Per-phase. otsKey from setup (512 keys of 53 chains). grindTry and counterTry from the
// regression of the ten signing times on the tries replayed with the reference signer.
// forsLeaf from device time per F call (alpha) and per BLAKE2b block (beta), solved from two
// equations: setup time and the regression intercept against the reference signer's hash counts.
const [c0, g, c] = fit.beta;
const det = keygen.f * runRows[0].tb - keygen.tb * runRows[0].f;
const alpha = (measured.setup * runRows[0].tb - keygen.tb * c0) / det;
const beta = (keygen.f * c0 - runRows[0].f * measured.setup) / det;
const otsKey = ((measured.setup / 512) * 54) / 53 * 1000;
const forsLeaf = (2 * alpha + beta * (1023 / 1024)) * 1000;
const lowerS = (otsKey / 1000) * (53 / 54) * 256, forsS = (forsLeaf / 1000) * 18 * 1024;
const phase0 = { fixed: c0 - lowerS - forsS, forsLeaf, otsKey, grindTry: g * 1000, counterTry: c * 1000, regP90Max: 15, regSetupMax: 15 };
// No BLAKE2 measurement of the old 9,6,7,7 layout exists, so drop the anchor offset: set the
// anchor to the model's own raw p90 of that layout, which makes p90 the plain sum of the terms.
const rawToday = (m) => { const t = P.ledgerParts(P.today, m, 0); return t.fixed + t.fors + t.lower + m.p90Ratio * t.grinding + P.triesP90Ratio(4) * t.counter; };
const perPhase = { ...phase0, anchorP90: rawToday({ ...d, ...phase0 }) };

const scenarios = {
  "S0 search defaults (30 s / 25 s, SHA-2 fit)": {},
  "S1 defaults, limits 15 s / 15 s only": { regSetupMax: 15, regP90Max: 15 },
  "A scale-only, 15 s / 15 s": scaleOnly,
  "B per-phase, 15 s / 15 s": perPhase,
};
const setupOf = (name, e) => (name.startsWith("A") ? (e.regSetup * a) / b : e.regSetup);

// --- ranking ------------------------------------------------------------------------------
const best = (p) => p.rows[0]; // rank order: fewest verifier hashes first
function ranking(r, m, ref, rate = 2) {
  const blocks = P.verifierBlocks(P.today, m);
  return r.profiles.map((p) => {
    const x = best(p), db = x.bytes / ref.bytes - 1, dw = x.work / ref.work - 1;
    return { id: p.id, bytes: x.bytes, grind: x.grind, sum: x.digitSum, hashes: x.work * blocks, p90: x.p90, life: x.life, db, dw, cost: db + dw / rate };
  }).sort((x, y) => x.cost - y.cost);
}
// Rates r (bytes : verifier work = r : 1) at which `ref` beats every frontier layout.
function rateRange(rows, selfId) {
  let lo = 0, hi = Infinity, loBy = "", hiBy = "";
  for (const x of rows) {
    if (x.id === selfId) continue;
    if (x.db <= 0 && x.dw <= 0 && (x.db < 0 || x.dw < 0)) return { lo: NaN, hi: NaN, loBy: x.id, hiBy: x.id };
    if (x.db < 0 && x.dw > 0 && x.dw / -x.db < hi) (hi = x.dw / -x.db), (hiBy = x.id);
    if (x.db > 0 && x.dw < 0 && -x.dw / x.db > lo) (lo = -x.dw / x.db), (loBy = x.id);
  }
  return { lo, hi, loBy, hiBy };
}
const pct = (v) => (v >= 0 ? "+" : "") + (100 * v).toFixed(2) + "%";
const row = (x) => `  ${x.id.padEnd(28)} ${x.bytes} B  g${x.grind} s${x.sum}  hashes ${x.hashes.toFixed(1)}  p90 ${x.p90.toFixed(2)} s  life 2^${x.life.toFixed(2)}  bytes ${pct(x.db)} work ${pct(x.dw)}  cost ${pct(x.cost)}`;

function report(name, o, verbose = true) {
  const m = { ...d, ...o }, t = Date.now(), r = P.run(o), e = P.evaluate(pick, o);
  const blocks = P.verifierBlocks(P.today, m);
  const mine = r.profiles.find((p) => p.id === pickId);
  const res = { name, passing: r.passing.length, layouts: r.layouts, profiles: r.profiles.length };
  if (verbose) {
    log(`\n=== ${name} ===  (${((Date.now() - t) / 1000).toFixed(1)} s)`);
    log(`settings searched ${r.space}; pass ${r.passing.length}; layouts ${r.layouts}; frontier layouts ${r.profiles.length} (${r.frontier.length} settings)` + (r.profiles.length ? `, ${r.profiles[0].bytes} to ${r.profiles.at(-1).bytes} B` : ""));
    log("funnel left: " + r.funnel.map((f) => `${f.key} ${f.left}`).join(", "));
    log(`pick setting g0 s232: passes ${e.passes}; modelled setup ${setupOf(name, e).toFixed(3)} s, p90 ${e.p90.toFixed(3)} s (mean ${e.regMean.toFixed(3)}); weighted hashes ${(e.work * blocks).toFixed(1)}; on frontier ${r.frontier.some((x) => P.same(x, pick))}; failing: ${e.checks.filter((c) => !c.pass).map((c) => c.key).join(",") || "none"}`);
    log(`  parts s: ${Object.entries(e.regParts).map(([k, v]) => k + " " + v.toFixed(3)).join(", ")}; custody setup ${e.custSetup.toFixed(2)} s, custody p90 ${e.custP90.toFixed(3)} s; life 2^${e.life.toFixed(2)}`);
  }
  if (!r.profiles.length) return res;
  // The chosen layout at its fewest-hash setting, as the site's rule judges it.
  if (mine) {
    const rk = ranking(r, m, best(mine)), at = rk.findIndex((x) => x.id === pickId), rr = rateRange(rk, pickId);
    Object.assign(res, { rank: at + 1, winner: rk[0].id, winnerCost: rk[0].cost, lo: rr.lo, hi: rr.hi, loBy: rr.loBy, hiBy: rr.hiBy, bestSum: best(mine).digitSum });
    if (verbose) {
      log(`chosen LAYOUT judged at its fewest-hash setting (g${best(mine).grind} s${best(mine).digitSum}): rank ${at + 1} of ${rk.length} at 2:1`);
      rk.slice(0, Math.max(6, Math.min(at + 2, 12))).forEach((x) => log(row(x)));
      if (at >= 12) log("  ...\n" + row(rk[at]));
      log(`  first for rates ${rr.lo.toFixed(3)}:1 (limited by ${rr.loBy}) to ${rr.hi.toFixed(3)}:1 (limited by ${rr.hiBy})`);
      for (const rate of [1, 1.5, 2, 3, 4, 6, 10]) { const k = ranking(r, m, best(mine), rate); log(`  rate ${rate}:1 winner ${k[0].id} (${k[0].bytes} B, cost ${pct(k[0].cost)}); chosen layout rank ${k.findIndex((x) => x.id === pickId) + 1}`); }
    }
  } else if (verbose) log("chosen LAYOUT is not on the frontier");
  // The chosen SETTING exactly as specified (grind 0, digit sum 232) against every layout's best.
  const ref = { bytes: e.bytes, work: e.work };
  const rk = ranking(r, m, ref), beat = rk.filter((x) => x.cost < -1e-12), rr = rateRange(rk, null);
  Object.assign(res, { settingBeatBy: beat.length, sLo: rr.lo, sHi: rr.hi });
  if (verbose) {
    log(`chosen SETTING as specified (g0 s232): ${beat.length} frontier layouts cost less at 2:1; first for rates ${rr.lo.toFixed(3)}:1 to ${rr.hi.toFixed(3)}:1`);
    rk.slice(0, 5).forEach((x) => log(row(x)));
  }
  return res;
}

log(`measured BLAKE2 run: setup ${measured.setup} s, mean ${measured.mean.toFixed(3)}, median ${measured.median.toFixed(3)}, p90 ${measured.p90} s`);
log(`default model for the pick: setup ${base.regSetup.toFixed(3)} s, p90 ${base.p90.toFixed(3)} s -> factors setup a=${a.toFixed(4)}, signing b=${b.toFixed(4)}`);
log(`regression (10 signatures): intercept ${c0.toFixed(3)} ± ${fit.se[0].toFixed(3)} s, per randomizer try ${(g * 1e3).toFixed(4)} ± ${(fit.se[1] * 1e3).toFixed(4)} ms, per counter try ${(c * 1e3).toFixed(5)} ± ${(fit.se[2] * 1e3).toFixed(5)} ms, residual rms ${(fit.rms * 1e3).toFixed(1)} ms`);
log(`hash-count solve: per F call ${(alpha * 1e6).toFixed(2)} µs, per BLAKE2b block ${(beta * 1e6).toFixed(2)} µs (ratio ${(beta / alpha).toFixed(2)}); setup counts F ${keygen.f}, T blocks ${keygen.tb}; signing counts F ${runRows[0].f}, T blocks ${runRows[0].tb}`);
log("per-phase parameters: " + JSON.stringify(Object.fromEntries(Object.entries(perPhase).map(([k, v]) => [k, +v.toPrecision(5)]))));
log("scale-only parameters: " + JSON.stringify(Object.fromEntries(Object.entries(scaleOnly).map(([k, v]) => [k, +v.toPrecision(5)]))));
for (const [name, o] of Object.entries(scenarios)) report(name, o);

if (process.argv[2] === "weights") {
  log("\n=== wide-hash weight sweep (winner and chosen-layout rank at 2:1; rate range where the chosen layout is first) ===");
  for (const [name, o] of Object.entries(scenarios)) {
    if (name.startsWith("S1")) continue;
    log(name);
    for (let w = 10; w <= 25; w++) {
      const x = report(name, { ...o, sha512Weight: w / 10 }, false);
      log(`  weight ${(w / 10).toFixed(1)}: frontier layouts ${x.profiles}; chosen layout rank ${x.rank ?? "off frontier"} (best s${x.bestSum}); winner ${x.winner} (${pct(x.winnerCost ?? 0)}); first for ${x.lo?.toFixed(2)}:1 to ${x.hi?.toFixed(2)}:1 [${x.loBy} | ${x.hiBy}]; setting g0 s232 beaten by ${x.settingBeatBy}, first for ${x.sLo?.toFixed(2)}:1 to ${x.sHi?.toFixed(2)}:1`);
    }
  }
}

if (process.argv[2] === "limits") {
  log("\n=== signing-limit sweep (15 s setup limit; winner and chosen-layout rank at 2:1) ===");
  for (const [name, o] of Object.entries(scenarios)) {
    if (name.startsWith("S")) continue;
    log(name);
    for (let lim = 12.25; lim <= 15.001; lim += 0.25) {
      const x = report(name, { ...o, regP90Max: lim }, false);
      log(`  p90 limit ${lim.toFixed(2)} s: pass ${x.passing}, layouts ${x.layouts}, frontier ${x.profiles}; chosen layout rank ${x.rank ?? "off frontier"} (best s${x.bestSum}); winner ${x.winner} (${pct(x.winnerCost ?? 0)}); setting g0 s232 beaten by ${x.settingBeatBy}`);
    }
  }
  log("\n=== the layouts that beat the chosen one, in full ===");
  const rivals = [
    { layers: [16, 8, 9], lowerPrune: [0, 2], chains: 53, trees: 17, height: 10, grind: 1, digitSum: 231 },
    { layers: [16, 9, 9], lowerPrune: [1, 1], chains: 53, trees: 19, height: 9, grind: 0, digitSum: 233 },
    { layers: [16, 7, 8], lowerPrune: [0, 1], chains: 53, trees: 18, height: 10, grind: 2, digitSum: 236 },
    { ...pick, digitSum: 237 }, pick,
  ];
  for (const [name, o] of Object.entries(scenarios)) {
    if (name.startsWith("S")) continue;
    log(name);
    for (const l of rivals) {
      const e = P.evaluate(l, o), blocks = P.verifierBlocks(P.today, { ...d, ...o });
      log(`  ${P.settingId(l).padEnd(36)} ${e.bytes} B passes ${e.passes}; setup ${setupOf(name, e).toFixed(2)} s; p90 ${e.p90.toFixed(2)} s (margin ${e.margin.toFixed(2)}); mean ${e.regMean.toFixed(2)}; hashes ${(e.work * blocks).toFixed(1)}; reg life 2^${e.life.toFixed(2)}; bits at 2^21 ${e.regAt[21].toFixed(1)}; custody setup ${e.custSetup.toFixed(2)} s p90 ${e.custP90.toFixed(3)} s life 2^${e.custLife.toFixed(2)}; tries ${e.tries}; counter odds 1/${Math.round(1 / e.odds)}`);
    }
  }
}
fs.writeFileSync(new URL(`out${process.argv[2] ? "-" + process.argv[2] : ""}.txt`, import.meta.url), out.join("\n") + "\n");
