import { positions, pruned } from "./profiles.js";

export const maxModeledLifetime = 2 ** 40;

// Classical reuse of one FORS key, with uniform independent accepted digests.
// Evaluate two occupancy moments. The second includes randomness in the actual
// leaves revealed at a given position, in addition to the number of visits.
const cache = new Map();
export function security(p, lifetime, coverage) {
  if (
    !Number.isSafeInteger(lifetime) ||
    lifetime < 1 ||
    lifetime > maxModeledLifetime ||
    !(coverage > 0 && coverage < 1)
  )
    throw Error(
      "Lifetime must be 1–2⁴⁰, with coverage strictly between 0 and 100%.",
    );
  const sites = positions(p),
    leaves = 2 ** p.height,
    filter = p.grind + pruned(p);
  const id = [sites, p.height, p.trees, lifetime].join("/");
  let moments = cache.get(id);
  if (!moments) {
    const probability = 1 / sites,
      mode = Math.floor((lifetime + 1) * probability);
    if (mode > 10000)
      return {
        floor: filter,
        method: "Universal digest-filter floor (dense reuse)",
      };
    // Use relative binomial weights around the mode to avoid p(0) underflow.
    let mass = 0,
      first = 0,
      second = 0,
      missing = 0;
    function add(r, w) {
      const hit = -Math.expm1(r * Math.log1p(-1 / leaves));
      // Two draws from the same tree can select the same leaf.
      const both =
        r === 0
          ? 0
          : Math.max(0, 2 * hit + Math.expm1(r * Math.log1p(-2 / leaves)));
      mass += w;
      first += w * hit ** p.trees;
      second += w * (hit / leaves + (1 - 1 / leaves) * both) ** p.trees;
    }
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
    moments = {
      lower: first / (mass + missing),
      upper: (first + missing) / mass,
      second: (second + missing) / mass,
    };
    if (cache.size > 15000) cache.clear();
    cache.set(id, moments);
  }
  const variance = Math.max(0, moments.second - moments.lower ** 2) / sites;
  const upper =
    moments.upper + Math.sqrt((variance * coverage) / (1 - coverage));
  return {
    floor: filter - Math.log2(Math.min(1, upper)),
    method: "Single-key FORS · Cantelli floor",
  };
}

// Largest supported lifetime whose conservative bound meets the target.
export function modeledLifetime(p, floor, coverage) {
  const passes = (q) => security(p, q, coverage).floor >= floor;
  const limit = maxModeledLifetime;
  if (!passes(1)) return 0;
  let lo = 1,
    hi = 2;
  while (hi < limit && passes(hi)) {
    lo = hi;
    hi *= 2;
  }
  if (hi === limit && passes(hi)) return hi;
  while (hi - lo > 1) {
    const mid = Math.floor((lo + hi) / 2);
    if (passes(mid)) lo = mid;
    else hi = mid;
  }
  return lo;
}
