/* Attempt calculator. Mirrors pipeline/model.py; tests/test_engine.py checks that they agree.
 *
 * index(w) = record(planned) - slope * (jump(w) - jump(planned)),  P(make) = Phi(index)
 * record : how often lifters in this spot make the call they chose
 * slope  : what one more percent costs the same lifter (low / central / high)
 */
const Engine = (() => {
  const SHARE = { Squat: 0.36, Bench: 0.23, Deadlift: 0.41 }; // typical share of the total
  const REACH = 2.5;  // never suggest a call further than this (in %) from the planned one
  const STEP = 2.5;   // kg
  const SLOPES = ["low", "central", "high"];
  const EPS = 1e-9;

  function cdf(x) { // Abramowitz & Stegun 7.1.26 on erf, error < 1.5e-7
    const z = Math.abs(x) / Math.SQRT2, t = 1 / (1 + 0.3275911 * z);
    const e = 1 - t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * Math.exp(-z * z);
    return x < 0 ? (1 - e) / 2 : (1 + e) / 2;
  }
  const pct = (a, b) => 100 * Math.log(a / b);

  function basis(u, [lo, hi, ...knots]) {
    u = Math.min(hi, Math.max(lo, u));
    return [u - lo, ...knots.map(q => Math.max(0, u - q))].map(v => v / 10);
  }

  // s: {lift, k, sex, equipment, bw, prior|null, w1, made1, last, madeLast}
  function row(m, s, jump) {
    const f = s.sex === "F" ? 1 : 0, isNew = !(s.prior > 0);
    const x = [1, f, +(s.equipment === "Wraps"), +(s.equipment === "Single-ply"), +isNew];
    if (s.k === 3) x.push(+s.made1);
    const rel = basis(pct(s.last, s.bw), m.specs.rel);
    x.push(...rel, rel[0] * f, ...basis(100 * Math.log(s.bw), m.specs.bw),
      ...basis(isNew ? m.specs.prior[0] : pct(s.last, s.prior), m.specs.prior));
    if (s.k === 3) x.push(...basis(pct(s.last, s.w1), m.specs.open));
    if (jump !== null) {
      x.push(...basis(jump, m.specs.jump));
      if (!s.madeLast) x.push(+(jump < 0.01));
    }
    return x;
  }
  const dot = (a, b) => a.reduce((t, v, i) => t + v * b[i], 0);
  const stateModel = (model, s) => model.models[`${s.lift}|${s.k}|${s.madeLast ? "made" : "missed"}`];
  const record = (model, s, w) => { const m = stateModel(model, s); return dot(row(m, s, pct(w, s.last)), m.beta); };
  const typicalJump = (model, s) => { const m = stateModel(model, s); return dot(row(m, s, null), m.jump); };

  // Every weight on the 2.5 kg grid that the rules and the data allow
  function grid(model, s) {
    const max = stateModel(model, s).max_jump, out = s.madeLast ? [] : [s.last];
    for (let w = (Math.floor(s.last / STEP + EPS) + 1) * STEP; !out.length || pct(w, s.last) <= max; w += STEP) out.push(w);
    return out;
  }
  function typicalCall(model, s) {
    if (!s.madeLast) return s.last;
    const aim = s.last * Math.exp(typicalJump(model, s) / 100);
    return grid(model, s).reduce((a, b) => Math.abs(b - aim) < Math.abs(a - aim) ? b : a);
  }
  function odds(model, s, planned, w, slope = "central") {
    return cdf(record(model, s, planned) - model.slope[`${s.lift}|${s.k}`][slope] * pct(w, planned));
  }

  // Expected kilos (on this lift, or on the whole total while the lifter has no good lift yet)
  function value(model, s, planned, w, slope, best) {
    const p = odds(model, s, planned, w, slope);
    const bank = b => b > 0 ? b : 0;
    const rest = s.last * (1 - SHARE[s.lift]) / SHARE[s.lift];   // lost if the lifter bombs out
    const good = b => best > 0 ? b : b + rest;
    if (s.k === 3) return p * good(w) + (1 - p) * bank(best);
    const then = (made, b) => {
      const n = { ...s, k: 3, w1: s.last, made1: s.madeLast, last: w, madeLast: made };
      const v = choose(model, n, typicalCall(model, n), slope, b).value;
      return v;
    };
    const bestAfter = Math.max(w, best);
    return p * (then(true, bestAfter) + (best > 0 ? 0 : rest)) + (1 - p) * then(false, best);
  }
  // Weights close enough to the plan to advise; if none can be loaded that close, the nearest one
  function reachable(all, planned) {
    const near = all.filter(w => Math.abs(pct(w, planned)) <= REACH + EPS || Math.abs(w - planned) <= STEP / 2 + 0.01);
    return near.length ? near : [all.reduce((a, b) => Math.abs(b - planned) < Math.abs(a - planned) ? b : a)];
  }
  function choose(model, s, planned, slope, best) {
    let top = null;
    for (const w of reachable(grid(model, s), planned)) {
      const v = value(model, s, planned, w, slope, best);
      if (!top || v > top.value + EPS) top = { w, value: v };
    }
    return top;
  }

  function advise(model, input) {
    const s = { ...input }, best = Math.max(s.made1 ? s.w1 : 0, s.madeLast ? s.last : 0);
    const typical = typicalCall(model, s), planned = s.planned > 0 ? s.planned : typical;
    const calls = Object.fromEntries(SLOPES.map(n => [n, choose(model, s, planned, n, best).w]));
    const all = grid(model, s), near = reachable(all, planned);
    const at = w => ({
      w, p: odds(model, s, planned, w), lo: odds(model, s, planned, w, w >= planned ? "high" : "low"),
      hi: odds(model, s, planned, w, w >= planned ? "low" : "high"),
      value: value(model, s, planned, w, "central", best),
      near: near.includes(w),
    });
    return { state: s, best, typical, planned, calls, call: calls.central, at, grid: all, max: all[all.length - 1], rows: all.map(at) };
  }
  return { cdf, record, typicalJump, typicalCall, odds, advise, grid, REACH, STEP };
})();
if (typeof module !== "undefined") module.exports = Engine;
