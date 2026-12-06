// Layer order is always top to bottom.
export const heights = [11, 6, 6, 6];
const sum = values => values.reduce((a, b) => a + b, 0);
export const fullHeights = p => p.fullHeights === undefined ? heights : p.fullHeights;
export const sameLayout = (a, b) => a.length === b.length && a.every((height, i) => height === b[i]);
export const standardLayout = p => sameLayout(fullHeights(p), heights);
// Each measured family fixes both the Winternitz width and its constant-sum target.
export const wotsWidth = (p, layer = 1) => (layer === 0 ? p.topWotsWidth : undefined) ?? p.wotsWidth ?? 8;
export const nodeBytes = p => p.nodeBytes ?? 20;
export const wotsChains = (p, layer) => Math.ceil(8 * nodeBytes(p) / Math.log2(wotsWidth(p, layer)));
export const hybridTop = p => wotsWidth(p, 0) !== wotsWidth(p);
export const calibrationLayout = p => nodeBytes(p) === 20 && standardLayout(p) && wotsWidth(p) === 8 && !hybridTop(p);
export const retainedHeights = p => fullHeights(p).map((height, i) => height - p.prune[i]);

export function validateLayout(layout) {
  if (!Array.isArray(layout) || layout.length !== 4 ||
      !Array.from(layout).every(h => Number.isInteger(h) && h > 0) || sum(layout) > 32)
    throw Error("Enter four positive full layer heights totaling at most 32 address bits.");
}
export const calibration = "mixed-sha2/combined-thumb2/cached-paths";
export const ledgerOptimizations = p => nodeBytes(p) === 19 ? "ZPQ-SHA2-152/Thumb-2/paged-top-leaves/companion-cache" : calibration;
export const device = "Ledger Nano S Plus";
export function validateProfile(p) {
  const layout = fullHeights(p ?? {});
  validateLayout(layout);
  if (p && (![19, 20].includes(nodeBytes(p)) ||
      (nodeBytes(p) === 19 && (wotsWidth(p) !== 8 || hybridTop(p)))))
    throw Error("The 19-byte profile uses WOTS+C width 8 with digit sum 219 throughout.");
  if (![8, 16].includes(wotsWidth(p ?? {}))) throw Error("Select WOTS width 8 or 16.");
  if (p && hybridTop(p) && !(wotsWidth(p, 0) === 16 && wotsWidth(p) === 8))
    throw Error("Select width 16 on top and 8 below for a hybrid profile.");
  if (
    !p ||
    !Number.isInteger(p.trees) ||
    p.trees < 1 ||
    p.trees > 21 ||
    !Number.isInteger(p.height) ||
    p.height < 1 ||
    p.height > 16 ||
    !Number.isInteger(p.grind) ||
    p.grind < 0 ||
    p.grind > 16 ||
    !Array.isArray(p.prune) ||
    p.prune.length !== 4 ||
    p.prune.some((v, i) => !Number.isInteger(v) || v < 0 || v >= layout[i])
  ) {
    throw Error(
      "Enter valid FORS and pruning parameters. Each layer must retain at least one level.",
    );
  }
  if (p.trees * p.height + p.grind + sum(layout) > 248)
    throw Error("The selections exceed the 248-bit message digest.");
  if (p.grind + pruned(p) > 24)
    throw Error("This research grid supports up to 24 total search bits.");
  return {
    ...(wotsWidth(p) === 16 ? { wotsWidth: 16 } : {}),
    ...(hybridTop(p) ? { topWotsWidth: 16 } : {}),
    ...(nodeBytes(p) === 19 ? { nodeBytes: 19 } : {}),
    trees: p.trees,
    height: p.height,
    grind: p.grind,
    prune: [...p.prune],
    // Omit the original layout to preserve previously committed record identities and contents.
    ...(standardLayout(p) ? {} : { fullHeights: [...layout] }),
  };
}
export function key(p) {
  const id = [p.trees, p.height, p.grind, ...p.prune].join("-");
  const layoutId = standardLayout(p) ? id : id + "-h" + fullHeights(p).join("-");
  if (nodeBytes(p) === 19) return layoutId + "-n19-w8-s219";
  if (hybridTop(p)) return layoutId + "-top-w16-s370";
  return wotsWidth(p) === 8 ? layoutId : layoutId + "-w16-s370";
}
export const pruned = (p) => p.prune.reduce((a, b) => a + b, 0);
export const attempts = (p) => 2 ** (p.grind + pruned(p));
export const positions = (p) => 2 ** (sum(fullHeights(p)) - pruned(p));
export const title = (p) =>
  (nodeBytes(p) === 19 ? "ZPQ-SHA2-152 · " : "") + p.trees +
  "×" +
  p.height +
  (pruned(p) ? " pruned" : " unpruned") +
  " · g" +
  p.grind + (nodeBytes(p) === 19 ? " · WOTS width 8 (sum 219)" : hybridTop(p) ? " · WOTS width 16 on top, 8 below" : wotsWidth(p) === 16 ? " · WOTS width 16 (sum 370)" : "");
export function quantile(a, q) {
  const s = a.toSorted((x, y) => x - y);
  if (q === 0.5 && s.length % 2 === 0)
    return (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
  return s[Math.ceil(s.length * q) - 1];
}
export function stats(rows) {
  const times = rows.map((r) => r.sign_s);
  return {
    median: quantile(times, 0.5),
    p90: quantile(times, 0.9),
    setup: null,
  };
}
// Runs of the same layout and device can use different hash functions.
// Keep unlabelled historical acquisitions in their own group.
export function timingsBySuite(runs) {
  const groups = new Map();
  for (const run of runs) {
    const suite = run.hashSuite ?? "";
    if (!groups.has(suite)) groups.set(suite, []);
    groups.get(suite).push(run);
  }
  return Array.from(groups, ([suite, group]) => {
    const setups = group.map(r => r.setup).filter(t => t != null);
    const samples = group.flatMap(r => r.rows);
    return {
      suite, count: group.length,
      setup: setups.length ? quantile(setups, 0.5) : null,
      p90: samples.length ? stats(samples).p90 : null,
    };
  });
}

export function distance(p, b) {
  return (
    Math.abs(p.trees - b.trees) / 3 +
    Math.abs(p.height - b.height) +
    Math.abs(p.grind - b.grind) / 4 +
    p.prune.reduce((s, v, i) => s + Math.abs(v - b.prune[i]), 0)
  );
}
export function closest(p, runs) {
  return [...runs].sort(
    (a, b) =>
      distance(p, a.profile) - distance(p, b.profile) ||
      a.id.localeCompare(b.id),
  )[0];
}

export const bytes = (p) => nodeBytes(p) * (1 + sum(fullHeights(p)) + p.trees * (p.height + 1)) +
  sum(fullHeights(p).map((_, layer) => 4 + nodeBytes(p) * wotsChains(p, layer)));
