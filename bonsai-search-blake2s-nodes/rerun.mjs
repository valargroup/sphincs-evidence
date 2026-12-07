// Reruns the Bonsai layout search after valargroup/bonsai PR 40 (BLAKE2s parents, commit 55798eb),
// with Ledger costs refitted to that revision's device run and the verifier-work count either as
// the site has it (site/lab/pareto.js, parents wide) or patched (site/lab/pareto-h.js, parents short).
// Usage: node rerun.mjs                      cases (i) to (iv) and the single-setting figures -> out.txt
//        node rerun.mjs limits [from to step] signing-limit sweep, 15 s setup limit -> out-limits[-from-to-step].txt
import fs from "node:fs";
const models = { unpatched: await import("./site/lab/pareto.js"), patched: await import("./site/lab/pareto-h.js") };
const { measured, fit, keygen, rows: runRows } = await import("./calib.mjs");
const P0 = models.unpatched;
const { defaults: d, defaultPick: pick } = P0;
const pickId = P0.layoutId(pick);
const out = [];
const log = (...a) => { const s = a.join(" "); console.log(s); out.push(s); };

// --- calibrations (timing only; identical in both pareto copies) ---------------------------
const base = P0.evaluate(pick);
const a = measured.setup / base.regSetup, b = measured.p90 / base.p90;
// (A) Scale-only. Every signing term times b; setup's separate factor a goes into the setup limit:
// setup*a <= 15  <=>  setup*b <= 15*b/a.
const scaleOnly = {
  fixed: d.fixed * b, forsLeaf: d.forsLeaf * b, otsKey: d.otsKey * b, grindTry: d.grindTry * b,
  counterTry: d.counterTry * b, anchorP90: d.anchorP90 * b, regP90Max: 15, regSetupMax: (15 * b) / a,
};
// (B) Per-phase. otsKey from setup (512 keys of 53 chains). grindTry and counterTry from the
// regression of the ten signing times on the replayed tries. A FORS leaf is two F calls plus
// (1023/1024) of a parent, and a parent is now one H call, a BLAKE2s compression on the same
// Thumb-2 path as F, so it is priced as an F call: short = F + H calls. alpha (per short call)
// and beta (per BLAKE2b block of T) solve the setup time and the regression intercept.
const [c0, g, c] = fit.beta;
const s0 = runRows[0], kShort = keygen.f + keygen.h, sShort = s0.f + s0.h;
const det = kShort * s0.tb - keygen.tb * sShort;
const alpha = (measured.setup * s0.tb - keygen.tb * c0) / det;
const beta = (kShort * c0 - sShort * measured.setup) / det;
const otsKey = ((measured.setup / 512) * 54) / 53 * 1000;
const lowerS = (otsKey / 1000) * (53 / 54) * 256;
const leaves = 18 * 1024;
const phase = (forsLeaf) => ({ fixed: c0 - lowerS - (forsLeaf / 1000) * leaves, forsLeaf, otsKey, grindTry: g * 1000, counterTry: c * 1000, regP90Max: 15, regSetupMax: 15 });
// No measurement of the old 9,6,7,7 layout exists for this signer, so drop the anchor offset: set
// the anchor to the model's own raw p90 of that layout, which makes p90 the plain sum of the terms.
const rawToday = (m) => { const t = P0.ledgerParts(P0.today, m, 0); return t.fixed + t.fors + t.lower + m.p90Ratio * t.grinding + P0.triesP90Ratio(4) * t.counter; };
const anchored = (o) => ({ ...o, anchorP90: rawToday({ ...d, ...o }) });
const perPhase = anchored(phase((3 - 1 / 1024) * alpha * 1000));
// (C) Sensitivity for the split of the intercept between the fixed cost and FORS, which the two
// equations do not pin down well: keep the fixed cost of the scale-only fit and give FORS the rest.
const perPhaseC = anchored(phase(((c0 - lowerS - scaleOnly.fixed) / leaves) * 1000));

const fits = { "A scale-only": scaleOnly, "B per-phase": perPhase, "C per-phase, fixed cost as scale-only": perPhaseC };
const setupOf = (name, e) => (name.startsWith("A") ? (e.regSetup * a) / b : e.regSetup);

// --- ranking ------------------------------------------------------------------------------
const best = (p) => p.rows[0]; // rank order: fewest verifier hashes first
function ranking(P, r, m, ref, rate = 2) {
  const blocks = P.verifierBlocks(P.today, m);
  return r.profiles.map((p) => {
    const x = best(p), db = x.bytes / ref.bytes - 1, dw = x.work / ref.work - 1;
    return { id: p.id, bytes: x.bytes, grind: x.grind, sum: x.digitSum, hashes: x.work * blocks, p90: x.p90, life: x.life, custLife: x.custLife, db, dw, cost: db + dw / rate };
  }).sort((x, y) => x.cost - y.cost);
}
const pct = (v) => (v >= 0 ? "+" : "") + (100 * v).toFixed(2) + "%";
const row = (x) => `  ${x.id.padEnd(28)} ${x.bytes} B  g${x.grind} s${x.sum}  blocks ${x.hashes.toFixed(1)}  p90 ${x.p90.toFixed(2)} s  reg 2^${x.life.toFixed(2)}  high-volume 2^${x.custLife.toFixed(2)}  bytes ${pct(x.db)} work ${pct(x.dw)}  cost ${pct(x.cost)}`;

function report(model, name, o, verbose = true) {
  const P = models[model], m = { ...d, ...o }, t = Date.now(), r = P.run(o), e = P.evaluate(pick, o);
  const blocks = P.verifierBlocks(P.today, m);
  const mine = r.profiles.find((p) => p.id === pickId);
  const res = { passing: r.passing.length, layouts: r.layouts, profiles: r.profiles.length };
  if (verbose) {
    log(`\n=== ${name} | verifier count ${model} ===  (${((Date.now() - t) / 1000).toFixed(1)} s)`);
    log(`settings searched ${r.space}; pass ${r.passing.length}; layouts ${r.layouts}; frontier layouts ${r.profiles.length} (${r.frontier.length} settings)` + (r.profiles.length ? `, ${r.profiles[0].bytes} to ${r.profiles.at(-1).bytes} B` : ""));
    log("funnel left: " + r.funnel.map((f) => `${f.key} ${f.left}`).join(", "));
    log(`chosen setting g0 s232: passes ${e.passes}; modelled setup ${setupOf(name, e).toFixed(3)} s, p90 ${e.p90.toFixed(3)} s (mean ${e.regMean.toFixed(3)}); weighted blocks ${(e.work * blocks).toFixed(1)}; on frontier ${r.frontier.some((x) => P.same(x, pick))}; failing: ${e.checks.filter((c) => !c.pass).map((c) => c.key).join(",") || "none"}`);
    log(`  parts s: ${Object.entries(e.regParts).map(([k, v]) => k + " " + v.toFixed(3)).join(", ")}; high-volume setup ${e.custSetup.toFixed(2)} s, p90 ${e.custP90.toFixed(3)} s; reg 2^${e.life.toFixed(2)}, high-volume 2^${e.custLife.toFixed(2)}`);
  }
  if (!r.profiles.length) return res;
  // Everything is measured against the chosen SETTING as specified (grind 0, digit sum 232).
  const ref = { bytes: e.bytes, work: e.work };
  const rk = ranking(P, r, m, ref), at = rk.findIndex((x) => x.id === pickId);
  Object.assign(res, { rank: at < 0 ? null : at + 1, winner: rk[0], second: rk[1], mine: at < 0 ? null : rk[at], beatSetting: rk.filter((x) => x.cost < -1e-12).length });
  // The same rank with the chosen layout's own fewest-hash setting as the reference, as the
  // earlier rerun reported it.
  if (mine) { const k2 = ranking(P, r, m, best(mine)); res.rankOwnRef = k2.findIndex((x) => x.id === pickId) + 1; }
  if (verbose) {
    log(mine ? `chosen layout: rank ${res.rank} of ${rk.length} at 2:1 (rank ${res.rankOwnRef} with its own best setting as reference); its best setting g${res.mine.grind} s${res.mine.sum}: p90 ${res.mine.p90.toFixed(2)} s, work ${pct(res.mine.dw)}, cost ${pct(res.mine.cost)} against g0 s232` : "chosen layout is not on the frontier");
    log(`${res.beatSetting} frontier layouts cost less at 2:1 than the chosen setting as specified. Top of the ranking:`);
    rk.slice(0, Math.max(5, Math.min(at + 1, 10))).forEach((x) => log(row(x)));
    if (at >= 10) log("  ...\n" + row(rk[at]));
    for (const rate of [1, 2, 4, 10]) { const k = ranking(P, r, m, ref, rate); log(`  rate ${rate}:1 winner ${k[0].id} (${k[0].bytes} B, cost ${pct(k[0].cost)}); chosen layout rank ${k.findIndex((x) => x.id === pickId) + 1 || "off frontier"}`); }
  }
  return res;
}

const f5 = (o) => JSON.stringify(Object.fromEntries(Object.entries(o).map(([k, v]) => [k, +v.toPrecision(5)])));
log(`measured run (bonsai 55798eb, BLAKE2s parents): setup median ${measured.setup} s; signing mean ${measured.mean.toFixed(3)}, median ${measured.median.toFixed(3)}, p90 ${measured.p90} s`);
log(`default model for the chosen setting: setup ${base.regSetup.toFixed(3)} s, p90 ${base.p90.toFixed(3)} s -> factors setup a=${a.toFixed(4)}, signing b=${b.toFixed(4)}`);
log(`regression (10 signatures): intercept ${c0.toFixed(4)} ± ${fit.se[0].toFixed(4)} s, per randomizer try ${(g * 1e3).toFixed(4)} ± ${(fit.se[1] * 1e3).toFixed(4)} ms, per counter try ${(c * 1e3).toFixed(5)} ± ${(fit.se[2] * 1e3).toFixed(5)} ms, residual rms ${(fit.rms * 1e3).toFixed(1)} ms`);
log(`hash counts: setup F ${keygen.f}, H ${keygen.h}, T blocks ${keygen.tb}; signing F ${s0.f}, H ${s0.h}, T blocks ${s0.tb}`);
log(`hash-count solve with H priced as F: per short call ${(alpha * 1e6).toFixed(2)} µs, per BLAKE2b block ${(beta * 1e6).toFixed(2)} µs`);
log(`intercept split: lower layers ${lowerS.toFixed(4)} s (half the setup time), leaving ${(c0 - lowerS).toFixed(4)} s for FORS (${leaves} leaves) and the fixed cost`);
for (const [n, o] of Object.entries(fits)) log(`${n}: ${f5(o)}`);

if (process.argv[2] === "limits") {
  const [from, to, stepBy] = [process.argv[3] ?? 9.5, process.argv[4] ?? 15, process.argv[5] ?? 0.5].map(Number);
  const which = process.argv[6] ? process.argv[6].split(",") : ["patched", "unpatched"];
  log(`\n=== signing-limit sweep ${from} to ${to} s by ${stepBy} (15 s setup limit; ranking at 2:1 against the chosen setting g0 s232) ===`);
  for (const model of which)
    for (const [name, o] of Object.entries(fits)) {
      log(`${name} | verifier count ${model}`);
      for (let i = 0; from + i * stepBy <= to + 1e-9; i++) {
        const lim = +(from + i * stepBy).toFixed(4), x = report(model, name, { ...o, regP90Max: lim }, false), w = x.winner;
        log(`  limit ${lim.toFixed(2)} s: pass ${x.passing}, layouts ${x.layouts}, frontier ${x.profiles}; chosen layout rank ${x.rank ?? "off frontier"}${x.rank ? ` (own-ref ${x.rankOwnRef}; best g${x.mine.grind} s${x.mine.sum}, cost ${pct(x.mine.cost)})` : ""}; winner ${w ? `${w.id} ${w.bytes} B g${w.grind} s${w.sum} p90 ${w.p90.toFixed(2)} s, bytes ${pct(w.db)} work ${pct(w.dw)} cost ${pct(w.cost)}` : "none"}${x.second ? `; second ${x.second.id} ${x.second.bytes} B cost ${pct(x.second.cost)}` : ""}`);
      }
    }
  const tag = process.argv[3] ? `-${from}-${to}-${stepBy}` : "";
  fs.writeFileSync(new URL(`out-limits${tag}.txt`, import.meta.url), out.join("\n") + "\n");
} else {
  report("unpatched", "S0 search defaults (30 s / 25 s, SHA-2 fit)", {});
  report("patched", "S0 search defaults (30 s / 25 s, SHA-2 fit)", {});
  for (const model of ["patched", "unpatched"]) for (const [name, o] of Object.entries(fits)) report(model, `${name}, 15 s / 15 s`, o);
  log("\n=== single settings under each fit (15 s / 15 s) ===");
  const rivals = [
    pick, { ...pick, digitSum: 237 }, { ...pick, digitSum: 239 },
    { layers: [16, 8, 9], lowerPrune: [0, 2], chains: 53, trees: 17, height: 10, grind: 1, digitSum: 231 },
    { layers: [16, 9, 9], lowerPrune: [1, 1], chains: 53, trees: 19, height: 9, grind: 0, digitSum: 233 },
    { layers: [16, 7, 8], lowerPrune: [0, 1], chains: 53, trees: 18, height: 10, grind: 2, digitSum: 236 },
  ];
  for (const [name, o] of Object.entries(fits)) {
    log(name);
    for (const l of rivals) {
      const e = P0.evaluate(l, o), m = { ...d, ...o };
      const w = (P) => P.verifierBlocks(l, m);
      log(`  ${P0.settingId(l).padEnd(36)} ${e.bytes} B passes ${e.passes}; setup ${setupOf(name, e).toFixed(2)} s; p90 ${e.p90.toFixed(2)} s (margin ${e.margin.toFixed(2)}); mean ${e.regMean.toFixed(2)}; parts ${Object.entries(e.regParts).map(([k, v]) => k + " " + v.toFixed(2)).join(", ")}; blocks unpatched ${w(models.unpatched).toFixed(1)} patched ${w(models.patched).toFixed(1)}; reg 2^${e.life.toFixed(2)}; high-volume setup ${e.custSetup.toFixed(2)} s p90 ${e.custP90.toFixed(3)} s 2^${e.custLife.toFixed(2)}; tries ${e.tries}; counter odds 1/${Math.round(1 / e.odds)}`);
    }
  }
  fs.writeFileSync(new URL("out.txt", import.meta.url), out.join("\n") + "\n");
}
