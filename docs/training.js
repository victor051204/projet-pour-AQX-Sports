/* Weight for the next training set, from a set just done. Two published sources, both CC BY 4.0:
   - lab tests: Nuzzo et al. 2024, doi.org/10.1007/s40279-023-01937-7 (figures 2 to 4): reps to failure at a share of a measured max
   - workout logs: Marzagao 2026, arxiv.org/abs/2603.17495: formula fitted on near-failure sets, no measured max */
const Training = (() => {
  const LOAD = [95, 90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40];
  const LAB = {
    general: { mean: [3.28, 4.94, 7.15, 9.75, 12.37, 14.80, 17.11, 19.53, 22.43, 25.99, 30.37, 35.75], sd: [1.66, 1.90, 2.19, 2.51, 2.88, 3.31, 3.80, 4.37, 5.02, 5.76, 6.61, 7.60] },
    bench: { mean: [2.59, 4.11, 6.23, 8.82, 11.51, 14.08, 16.59, 19.34, 22.79, 27.25, 33.01, 40.45], sd: [1.25, 1.46, 1.71, 1.99, 2.33, 2.72, 3.17, 3.70, 4.31, 5.03, 5.87, 6.86] },
    legpress: { mean: [7.04, 8.69, 10.69, 13.05, 15.79, 18.96, 22.59, 26.74, 31.47, 36.86, 42.96, 49.87], sd: [2.63, 3.08, 3.62, 4.24, 4.98, 5.84, 6.85, 8.03, 9.42, 11.05, 12.96, 15.21] },
  };
  const MAX_REPS = 20, MIN_KG = 5;

  /* share of the max someone can lift `reps` times; z places them among people (0 average, 1 more enduring) */
  function share(curve, reps, z = 0) {
    const c = LAB[curve], pts = [[1, 100], ...LOAD.map((p, i) => [c.mean[i] + z * c.sd[i], p])];
    if (reps <= 1) return 1;
    const i = pts.findIndex(p => p[0] >= reps), [r0, p0] = pts[i - 1], [r1, p1] = pts[i];
    return (p0 + (p1 - p0) * Math.log(reps / r0) / Math.log(r1 / r0)) / 100;
  }
  const logsMax = (w, reps) => w * (1 + Math.max(0, reps - 1) ** 0.85 / Math.max(0.5, -2.55 + 4.58 * Math.log(w)));
  function logsWeight(max, reps) {
    let lo = 1, hi = max;
    for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2; if (logsMax(m, reps) < max) lo = m; else hi = m; }
    return (lo + hi) / 2;
  }

  /* s: curve, w, reps done, left (reps still possible), target reps, keep (reps to leave next time) */
  function weight(s, target, keep) {
    const done = s.reps + s.left, next = target + keep;
    const guesses = s.left ? [done - 1, done, done + 1] : [done], all = [];
    for (const r of guesses) {
      for (const z of [-1, 0, 1]) all.push(s.w * share(s.curve, next, z) / share(s.curve, r, z));
      all.push(logsWeight(logsMax(s.w, r), next));
    }
    return { reps: target, w: s.w * share(s.curve, next) / share(s.curve, done), lo: Math.min(...all), hi: Math.max(...all) };
  }
  /* nearest loadable weight, or the one below when the nearest is heavier than the range */
  function loadable(x, step) {
    const near = Math.round(x.w / step) * step;
    return Math.max(step, near > x.hi + 1e-9 ? near - step : near);
  }
  const advise = s => ({
    next: weight(s, s.target, s.keep), max: weight(s, 1, 0),
    rows: Array.from({ length: MAX_REPS - s.keep }, (_, i) => weight(s, i + 1, s.keep)),
  });
  return { LAB, LOAD, MAX_REPS, MIN_KG, share, logsMax, logsWeight, weight, loadable, advise };
})();
if (typeof module !== "undefined") module.exports = Training;
