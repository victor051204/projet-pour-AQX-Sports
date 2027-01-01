"""What does adding weight really cost?

Lifters take bigger jumps on days they feel strong, so raw make rates barely
fall with heavier calls. Lifters are also drawn to round numbers: from 190 kg
they tend to call 200, from 187.5 they tend to call 195. The position of the
last weight between round numbers therefore nudges the next call. We use that
nudge as an instrument, comparing each lifter with themselves across meets.

The nudge is NOT perfectly clean. We run it against the day's other results.
Those decided BEFORE the nudged call (opener, earlier lifts) are true placebos,
and most of them fail. Those decided after it could in principle be affected.
So we report a range that covers bias and sampling error, not a single number:
  central = within-lifter estimate
  high    = the larger of the pooled estimate and the 95% limit of central
  low     = central minus the largest same-sign placebo effect, minus 1.96
            standard errors of that difference (treated as independent),
            never below the raw slope
Output: data/causal.json. Usage: python pipeline/causal.py
"""
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
import polars as pl
from sklearn.preprocessing import SplineTransformer

ROOT = Path(__file__).resolve().parents[1]
RANGE = {"Squat": (90, 300), "Bench": (60, 200), "Deadlift": (90, 300)}
LIFTS = list(RANGE)
MAIN, REPLICATION = (2015, 2024), (2025, 2026)


def spline(x, knots):
    x = x.astype(float).copy()
    na = ~np.isfinite(x)
    x[na] = np.median(x[~na])
    x = np.clip(x, *np.quantile(x, [0.005, 0.995]))
    b = SplineTransformer(n_knots=knots, degree=3, knots="quantile", include_bias=False).fit_transform(x[:, None])
    return np.c_[b, na] if na.any() else b


def sample(lift, k, years):
    """Kilo-loaded attempts that followed a made attempt, plus that day's other results."""
    a = pl.scan_parquet(ROOT / "data/attempts.parquet")
    kg = (pl.col("w") % 2.5 == 0) & (pl.col("last") % 2.5 == 0) & (pl.col("w1") % 2.5 == 0)
    d = a.filter(kg & (pl.col("lift") == lift) & (pl.col("k") == k) & pl.col("made_last")
                 & pl.col("last").is_between(*RANGE[lift]) & (pl.col("w") / pl.col("last") < 1.25)
                 & (pl.col("w1") / pl.col("last") > 0.75) & pl.col("Date").dt.year().is_between(*years))
    for other in LIFTS:
        for j in (2, 3):
            if other != lift:
                o = a.filter((pl.col("lift") == other) & (pl.col("k") == j))
                d = d.join(o.select("rid", pl.col("made").cast(pl.Float64).alias(f"{other}_{j}")), on="rid", how="left")
    return d.collect()


def controls(d, lift, skip=()):
    g = lambda c: d[c].cast(pl.Float64).fill_null(np.nan).to_numpy()
    last, w1, prior = g("last"), g("w1"), g("prior")
    has = np.isfinite(prior)
    cols = {
        "last": spline(np.log(last), 12), "open": spline(np.log(last / w1), 7),
        "prior": spline(np.log(last / prior), 7), "bw": spline(np.log(g("BodyweightKg")), 7),
        "age": spline(g("Age"), 5), "n_prior": np.log1p(g("n_prior")), "made1": g("made1"),
        "sex": (d["Sex"] == "F").to_numpy(), "raw": (d["Equipment"] == "Raw").to_numpy(),
        "wraps": (d["Equipment"] == "Wraps").to_numpy(),
        "tested": (d["Tested"] == "Yes").fill_null(False).to_numpy(), "year": d["Date"].dt.year().to_numpy() - 2020.0,
        "repeat": last == w1,
        "record": np.c_[has & (last == prior), has & (last > prior), has & (prior % 10 == 0),
                        has & (prior % 50 == 0), has & (prior % 10 == 5)],
        "round_opener": np.c_[w1 % 10 == 0, w1 % 50 == 0, w1 % 10 == 5],
    }
    if lift != "Squat":
        cols["form_sq"] = spline(g("form_sq"), 5)
    if lift == "Deadlift":
        cols["form_be"] = spline(g("form_be"), 5)
    return np.column_stack([v for n, v in cols.items() if n not in skip]).astype(float)


def nudge(last):
    pos = last % 50
    return (pos[:, None] == np.unique(pos)[1:]).astype(float)


def wls(x, y):
    a = x.T @ x
    return np.linalg.solve(a + 1e-9 * np.trace(a) / len(a) * np.eye(len(a)), x.T @ y)


def demean(m, c):
    n = np.bincount(c)
    return np.column_stack([v - (np.bincount(c, v) / n)[c] for v in m.T])


def tsls(y, t, x, z, c, within):
    """Two-stage least squares, standard errors clustered by lifter. Points per +1% weight."""
    ok = np.isfinite(y)
    if within:
        ok &= np.bincount(c[ok], minlength=c.max() + 1)[c] > 1
    y, t, x, z = y[ok], t[ok], x[ok], z[ok]
    c = np.unique(c[ok], return_inverse=True)[1]
    group = c if within else np.zeros(len(c), int)
    y, t, x, z = (demean(m.reshape(len(c), -1), group) for m in (y, t, x, z))
    y, t = y[:, 0], t[:, 0]
    x = x[:, x.std(0) > 1e-6]
    xz = np.c_[x, z]
    that = xz @ wls(xz, t)
    b = wls(np.c_[that, x], y)
    u, r = y - np.c_[t, x] @ b, that - x @ wls(x, that)
    s = np.bincount(c, r * u)
    r0, r1 = t - x @ wls(x, t), t - that
    return dict(pp=100 * b[0], se=100 * np.sqrt(s @ s) / (r @ r), n=len(y),
                naive=100 * wls(np.c_[t, x], y)[0],
                F=((r0 @ r0 - r1 @ r1) / z.shape[1]) / (r1 @ r1 / (len(y) - xz.shape[1])))


def bounds(within, pooled, placebo):
    """Points per +1% weight (negative). Placebos count whatever their p-value, if they look like the main effect."""
    central, se = within["pp"], within["se"]
    worst = min(placebo.values(), key=lambda v: v["pp"])
    bias, bias_se = (worst["pp"], worst["se"]) if worst["pp"] < 0 else (0.0, 0.0)
    low = central - bias + 1.96 * np.hypot(se, bias_se)
    return dict(low=min(low, within["naive"]), central=central, high=min(central - 1.96 * se, pooled["pp"]))


def job(args):
    lift, k, period = args
    d = sample(lift, k, MAIN if period == "main" else REPLICATION)
    last = d["last"].to_numpy()
    t, z = 100 * np.log(d["w"].to_numpy() / last), nudge(last)
    c = np.unique(d["Name"].to_numpy(), return_inverse=True)[1]
    # before attempt 2 the last weight IS the opener: controlling for a round opener would remove the nudge
    skip = ("round_opener",) if k == 2 else ()
    x, num = controls(d, lift, skip), lambda n: d[n].cast(pl.Float64).fill_null(np.nan).to_numpy()
    out = dict(lift=lift, k=k, period=period, make=float(d["made"].mean()),
               within=tsls(num("made"), t, x, z, c, True), pooled=tsls(num("made"), t, x, z, c, False))
    if period == "main":
        # form_sq and form_be are built from the earlier lifts' results: never control for the outcome being tested
        xp = controls(d, lift, skip + ("form_sq", "form_be"))
        p = {n: tsls(num(n), t, xp, z, c, True) for n in d.columns if n[-2:] in ("_2", "_3")}
        if k == 3:
            p["Opener"] = tsls(num("made1"), t, controls(d, lift, ("made1",)), z, c, True)
        for n, v in p.items():
            v["before"] = n == "Opener" or LIFTS.index(n[:-2]) < LIFTS.index(lift)
            v["fails"] = bool(abs(v["pp"]) > 1.96 * v["se"])
        out["placebo"] = p
        out["range"] = bounds(out["within"], out["pooled"], p)
    return out


def main():
    jobs = [(lift, k, p) for p in ("main", "replication") for k in (2, 3) for lift in LIFTS]
    with ProcessPoolExecutor(3) as ex:
        res = list(ex.map(job, jobs))
    (ROOT / "data/causal.json").write_text(json.dumps(res, indent=1, default=float))
    for r in res:
        w, q = r["within"], r["pooled"]
        print(f"{r['lift']:9s}k={r['k']} {r['period']:12s}within {w['pp']:6.2f}±{w['se']:.2f} F={w['F']:.0f} "
              f"n={w['n']} | pooled {q['pp']:6.2f}±{q['se']:.2f} | naive {w['naive']:5.2f}", r.get("range", ""))
        for n, v in r.get("placebo", {}).items():
            print(f"      {n:12s}{v['pp']:6.2f}±{v['se']:.2f}{'  FAILS' if v['fails'] else ''}{'' if v['before'] else '  (after)'}")


if __name__ == "__main__":
    main()
