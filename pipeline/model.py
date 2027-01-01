"""Fit the browser-sized model, test it on 2026, export docs/model.json and docs/results.json.

Two pieces:
  1. record model: P(make) at the weight actually called (probit on lifter and day so far).
     It answers "how often do lifters in this spot make the call they chose?"
  2. slope: how those odds move if the SAME lifter on the SAME day calls something else.
     It comes from causal.py, never from the raw data, and is a range (low/central/high).
  index(w) = record(planned) - slope * (jump(w) - jump(planned))
Train: 2015-2025. Test: 2026, never used for fitting.
"""
import json
import os
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import lightgbm as lgb
import numpy as np
import polars as pl
from scipy.stats import norm
from sklearn.metrics import roc_auc_score

from causal import LIFTS, RANGE, ROOT, wls

KNOTS = (0.1, 0.35, 0.65, 0.9)
VARS = ("rel", "bw", "prior", "open", "jump")
STATES = [(lift, k, m) for lift in LIFTS for k in (2, 3) for m in (True, False)]


def load(lift, k, made_last):
    f = ((pl.col("lift") == lift) & (pl.col("k") == k) & (pl.col("made_last") == made_last)
         & pl.col("last").is_between(*[v * m for v, m in zip(RANGE[lift], (0.4, 1.5))])
         & (pl.col("w") / pl.col("last")).is_between(1, 1.25) & (pl.col("w1") / pl.col("last") > 0.75))
    return pl.scan_parquet(ROOT / "data/attempts.parquet").filter(f).collect()


def raw(d):
    """The five continuous inputs, in percent (log scale). prior is null for a first meet."""
    g = lambda c: d[c].cast(pl.Float64).fill_null(np.nan).to_numpy()
    last = g("last")
    L = lambda r: 100 * np.log(r)
    return dict(rel=L(last / g("BodyweightKg")), bw=L(g("BodyweightKg")), prior=L(last / g("prior")),
                open=L(last / g("w1")), jump=L(g("w") / last))


def basis(u, spec):
    lo, hi, *kn = spec
    u = np.clip(u, lo, hi)
    return np.column_stack([u - lo] + [np.maximum(0, u - q) for q in kn]) / 10


def design(r, d, specs, k, made_last, jump=True):
    new = ~np.isfinite(r["prior"])
    f = (d["Sex"] == "F").to_numpy().astype(float)
    cols = [np.ones(len(d)), f, (d["Equipment"] == "Wraps").to_numpy(), (d["Equipment"] == "Single-ply").to_numpy(), new]
    if k == 3:
        cols += [d["made1"].to_numpy()]
    for v in VARS:
        if v == "jump" and not jump or v == "open" and k == 2:
            continue
        b = basis(np.where(new, specs["prior"][0], r["prior"]) if v == "prior" else r[v], specs[v])
        cols += list(b.T)
        if v == "rel":
            cols.append(b[:, 0] * f)
    if jump and not made_last:
        cols.append(r["jump"] < 0.01)
    return np.column_stack(cols).astype(float)


def probit(x, y, iters=12):
    b = np.zeros(x.shape[1])
    for _ in range(iters):
        eta = np.clip(x @ b, -4, 4)
        p, f = norm.cdf(eta), norm.pdf(eta)
        s = f / np.sqrt(p * (1 - p))
        b = wls(x * s[:, None], s * (eta + (y - p) / f))
    return b


def losses(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p)), (y - p) ** 2


def fit(state):
    lift, k, made_last = state
    d = load(*state)
    yr = d["Date"].dt.year().to_numpy()
    tr, te = yr <= 2025, yr == 2026
    r, y = raw(d), d["made"].to_numpy().astype(float)
    specs = {v: [float(q) for q in np.nanquantile(r[v][tr], (0.005, 0.995) + KNOTS)] for v in VARS}
    x = design(r, d, specs, *state[1:])
    b = probit(x[tr], y[tr])
    bj = wls(design(r, d, specs, k, made_last, False)[tr], r["jump"][tr])
    p = norm.cdf(x[te] @ b)

    # comparison 1: base rate. 2: jump only. 3: boosted trees on everything we have
    base = np.full(te.sum(), y[tr].mean())
    jx = np.c_[np.ones(len(y)), basis(r["jump"], specs["jump"]), r["jump"] < 0.01]
    pj = norm.cdf(jx[te] @ probit(jx[tr], y[tr]))
    num = d.select("Age", "BodyweightKg", "n_prior", "rival_total", "sb", "w", "last", "w1", "best_today", "prior",
                   "form_sq", "form_be", "made1").cast(pl.Float64).fill_null(np.nan).to_numpy()
    cat = d.select((pl.col(c) == v).fill_null(False).cast(pl.Float64).alias(c + v) for c, v in
                   (("Sex", "F"), ("Equipment", "Raw"), ("Equipment", "Wraps"), ("Tested", "Yes"))).to_numpy()
    full = np.c_[num, cat, np.column_stack([r[v] for v in VARS])]
    pick = np.flatnonzero(tr)
    pick = np.random.default_rng(0).choice(pick, min(len(pick), 300_000), replace=False)
    gb = lgb.LGBMClassifier(n_estimators=250, learning_rate=0.05, num_leaves=63, min_child_samples=200, verbose=-1, n_jobs=1)
    gb.fit(full[pick], y[pick])
    pg = gb.predict_proba(full[te])[:, 1]
    yt = y[te]
    out = d.filter(pl.Series(te)).select("Name", "Sex", "Equipment", "Age", "Federation", "last", "w", "made", "best_today", "w1").with_columns(
        pl.Series("p", p), pl.Series("p_base", base), pl.Series("p_jump", pj), pl.Series("p_gbm", pg),
        pl.lit(lift).alias("lift"), pl.lit(k).alias("k"), pl.lit(made_last).alias("made_last"))
    model = dict(specs=specs, beta=b.tolist(), jump=bj.tolist(), n=int(tr.sum()), make=float(y[tr].mean()),
                 max_jump=float(np.quantile(r["jump"][tr], 0.95)))
    return state, model, out


def key(lift, k, made_last):
    return f"{lift}|{k}|{'made' if made_last else 'missed'}"


def main():
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(fit, STATES))
    causal = json.loads((ROOT / "data/causal.json").read_text())
    slope = {}
    for c in causal:
        if c["period"] == "main":  # points per +1% -> probit index per +1%
            dens = 100 * norm.pdf(norm.ppf(c["make"]))
            slope[f"{c['lift']}|{c['k']}"] = {n: -v / dens for n, v in c["range"].items()}
    models = {key(*s): m for s, m, _ in res}
    t = pl.concat([o for _, _, o in res])
    t.write_parquet(ROOT / "data/test2026.parquet")
    (ROOT / "docs/model.json").write_text(json.dumps(dict(slope=slope, models=models), default=lambda v: float(v)))

    rng = np.random.default_rng(1)
    y = t["made"].to_numpy().astype(float)
    who = np.unique(t["Name"].to_numpy(), return_inverse=True)[1]
    boot = rng.poisson(1, (200, who.max() + 1))
    ll = {n: losses(y, t[c].to_numpy()) for n, c in dict(ours="p", base="p_base", jump="p_jump", gbm="p_gbm").items()}
    scores = {n: dict(logloss=v[0].mean(), brier=v[1].mean(), auc=roc_auc_score(y, t[c].to_numpy()))
              for (n, v), c in zip(ll.items(), ("p", "p_base", "p_jump", "p_gbm"))}
    for n in ("base", "jump", "gbm"):
        df = np.bincount(who, ll[n][0] - ll["ours"][0]); m = np.bincount(who)
        scores[n]["logloss_gap_ci"] = np.quantile((boot @ df) / (boot @ m), (0.025, 0.975)).tolist()
    cal = []
    for (lift,), g in t.group_by("lift"):
        q = g.with_columns(pl.col("p").qcut(10, labels=[str(i) for i in range(10)]).alias("b")).group_by("b").agg(
            pl.col("p").mean(), pl.col("made").mean(), pl.len()).sort("p")
        cal.append(dict(lift=lift, p=q["p"].to_list(), made=q["made"].to_list(), n=q["len"].to_list()))
    sub = t.group_by("lift", "k", "made_last").agg(pl.len(), pl.col("made").mean(), pl.col("p").mean()).sort("lift", "k", "made_last")
    grp = t.group_by("Sex", "Equipment").agg(pl.len(), pl.col("made").mean(), pl.col("p").mean()).sort("len", descending=True)
    gap = lambda g: g.agg(pl.len().alias("n"), pl.col("made").mean(), pl.col("p").mean())
    age = gap(t.drop_nulls("Age").group_by((pl.col("Age") // 10 * 10).clip(10, 70).alias("age"))).sort("age")
    fed = gap(t.group_by("Federation")).filter(pl.col("n") >= 4000).with_columns((pl.col("made") - pl.col("p")).alias("gap"))
    fed = dict(n=fed["n"].sum(), lowest=fed["gap"].min(), highest=fed["gap"].max(),
               share_off_3=fed.filter(pl.col("gap").abs() > 0.03)["n"].sum() / fed["n"].sum())
    dec = t.group_by("lift", "k", "made_last", (pl.col("p").rank() * 10 / (pl.len() + 1)).floor().over("lift", "k", "made_last").alias("b"))
    dec = gap(dec).with_columns((pl.col("made") - pl.col("p")).abs().alias("gap")).group_by("made_last").agg(pl.col("gap").max()).sort("made_last")
    (ROOT / "docs/results.json").write_text(json.dumps(dict(
        uneven=dict(age=age.to_dicts(), federation=fed, worst_tenth=dec.to_dicts()), n_test=len(t), lifters_test=int(who.max() + 1), scores=scores, calibration=cal, states=sub.to_dicts(),
        groups=grp.to_dicts(), causal=causal), default=float))
    for n, v in scores.items():
        print(n, {a: np.round(b, 4) for a, b in v.items()})
    print(sub, grp, age, fed, dec)


if __name__ == "__main__":
    main()
