// Calibration inputs: the BLAKE2s-parents device run (bonsai 55798eb) (input/) joined with the reference signer's
// try counts and hash-call counts for the same ten signatures (tries.csv, from tries/).
import fs from "node:fs";
const here = (p) => new URL(p, import.meta.url);
const csv = (p) => { const [h, ...r] = fs.readFileSync(p, "utf8").trim().split("\n").filter((l) => !l.startsWith("#")); const k = h.split(","); return r.map((l) => Object.fromEntries(l.split(",").map((v, i) => [k[i], v]))); };
const dev = csv(here("input/ledger-parents-blake2s-stream.csv"));
const setups = csv(here("input/ledger-parents-blake2s-setups.csv")).map((r) => +r.setup_s).sort((a, b) => a - b);
const tr = csv(here("tries.csv"));
export const rows = dev.map((d) => { const t = tr.find((x) => x.message === d.message); if (t.match !== "true") throw Error("vector mismatch"); return { msg: +d.message, sign: +d.sign_s, rand: +t.rand_tries, wots: +t.w0 + +t.w1 + +t.w2, f: +t.sign_f, h: +t.sign_h, tb: +t.sign_tblocks }; });
const s = rows.map((r) => r.sign).sort((a, b) => a - b), n = s.length;
export const measured = { setup: setups[1], mean: s.reduce((a, b) => a + b) / n, median: (s[4] + s[5]) / 2, p90: s[Math.ceil(0.9 * n) - 1], min: s[0], max: s[n - 1] };
const kg = /f=(\d+) h=(\d+) t=\d+ t_blocks=(\d+)/.exec(fs.readFileSync(here("tries.csv"), "utf8"));
export const keygen = { f: +kg[1], h: +kg[2], tb: +kg[3] };
// Ordinary least squares, sign_s = c0 + g * randomizer tries + c * counter tries.
function ols(X, y) {
  const p = X[0].length, A = Array.from({ length: p }, () => new Array(p + 1).fill(0));
  X.forEach((x, i) => { for (let a = 0; a < p; a++) { for (let b = 0; b < p; b++) A[a][b] += x[a] * x[b]; A[a][p] += x[a] * y[i]; } });
  const inv = A.map((r, i) => [...r.slice(0, p), ...r.slice(0, p).map((_, j) => +(i === j))]);
  for (let i = 0; i < p; i++) { const d = inv[i][i]; inv[i] = inv[i].map((v) => v / d); for (let k = 0; k < p; k++) if (k !== i) { const f = inv[k][i]; inv[k] = inv[k].map((v, j) => v - f * inv[i][j]); } }
  const XtXi = inv.map((r) => r.slice(p));
  const beta = XtXi.map((r) => r.reduce((a, v, j) => a + v * A[j][p], 0));
  const res = y.map((v, i) => v - X[i].reduce((a, x, j) => a + x * beta[j], 0));
  const s2 = res.reduce((a, r) => a + r * r, 0) / (y.length - p);
  return { beta, se: XtXi.map((r, i) => Math.sqrt(s2 * r[i])), rms: Math.sqrt(s2), res };
}
export const fit = ols(rows.map((r) => [1, r.rand, r.wots]), rows.map((r) => r.sign));
if (import.meta.url === `file://${process.argv[1]}`) {
  console.log("measured", measured, "keygen counts", keygen);
  console.table(rows);
  console.log("OLS sign_s = c0 + g*rand + c*wots:", fit.beta.map((b, i) => `${b.toPrecision(5)} ± ${fit.se[i].toPrecision(3)}`), "residual rms s", fit.rms.toFixed(4));
  console.log("mean rand tries", rows.reduce((a, r) => a + r.rand, 0) / 10, "(expected 512); mean counter tries", rows.reduce((a, r) => a + r.wots, 0) / 10, "(expected 3*4141=12423)");
}
