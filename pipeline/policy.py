"""Compare calls actually made in 2026 (third attempts after a made second) with other calling rules.

Gains are MODEL ESTIMATES: nobody saw the lift that was not called. Each rule is scored under
all three slopes, so a rule that only looks good under one of them is visible.
Adds "policy" to docs/results.json and bundles everything the page needs in docs/data.js.
"""
import json

import numpy as np
import polars as pl
from scipy.stats import norm

from causal import LIFTS, ROOT

NAMES = ("low", "central", "high")
REACH = 2.5  # the tool never moves more than this many % away from the planned call (same value in docs/engine.js)


def main():
    model = json.loads((ROOT / "docs/model.json").read_text())
    res = json.loads((ROOT / "docs/results.json").read_text())
    t = pl.read_parquet(ROOT / "data/test2026.parquet").filter((pl.col("k") == 3) & pl.col("made_last") & (pl.col("w") > pl.col("last")))
    out = []
    for lift in LIFTS:
        g = t.filter(pl.col("lift") == lift)
        last, w, p = (g[c].to_numpy().astype(float) for c in ("last", "w", "p"))
        jmax, slopes = model["models"][f"{lift}|3|made"]["max_jump"], model["slope"][f"{lift}|3"]
        z, j = norm.ppf(p), 100 * np.log(w / last)
        steps = 2.5 * np.arange(1, 25)
        cand = last[:, None] + steps
        jc = 100 * np.log(cand / last[:, None])
        ok = (jc <= jmax) | (steps == 2.5)
        odds = {n: norm.cdf(z[:, None] - s * (jc - j[:, None])) for n, s in slopes.items()}
        best = {n: np.where(ok, odds[n] * steps, -1).argmax(1) for n in NAMES}
        near = ok & (np.abs(jc - j[:, None]) <= REACH) | (np.abs(cand - w[:, None]) < 1.26)
        best["tool"] = np.where(near, odds["central"] * steps, -1).argmax(1)
        small = np.maximum(1, np.round(last * 0.025 / 2.5)).astype(int) - 1
        row = np.arange(len(g))
        rec = dict(lift=lift, n=len(g), actual=dict(jump=float(np.median(100 * (w / last - 1))), make=float(g["made"].mean()),
                   kilos=float((g["made"].to_numpy() * (w - last)).mean()), model_kilos=float((p * (w - last)).mean())), rules={})
        for name, pick in {**best, "+2.5%": small}.items():
            rec["rules"][name] = dict(
                jump=float(np.median(100 * steps[pick] / last)),
                make={n: float(odds[n][row, pick].mean()) for n in NAMES},
                kilos={n: float((odds[n][row, pick] * steps[pick]).mean()) for n in NAMES},
                at_limit=float((~ok[row, np.minimum(pick + 1, 23)]).mean()))
        d = steps[best["tool"]] - (w - last)
        d = np.where(np.abs(d) < 1.26, 0, d)  # within half a plate step: same call
        rec["vs_actual"] = dict(heavier=float((d > 0).mean()), same=float((d == 0).mean()), lighter=float((d < 0).mean()))
        # For the page's "records mislead" chart: raw make rate by jump, against the same lifters moved by d percent.
        pctj = 100 * (w / last - 1)
        bins = [(a, b) for a, b in zip([1, 2, 3, 4, 5, 6, 7, 8, 10], [2, 3, 4, 5, 6, 7, 8, 10, 13])]
        rec["observed"] = [dict(jump=float(pctj[m].mean()), made=float(g["made"].to_numpy()[m].mean()), n=int(m.sum()))
                           for m in ((pctj > a) & (pctj <= b) for a, b in bins)]
        rec["moved"] = [dict(d=float(d), **{n: float(norm.cdf(z - s * d).mean()) for n, s in slopes.items()})
                        for d in np.arange(-REACH, REACH + 0.01, 0.5)]
        out.append(rec)
        print(lift, len(g), rec["actual"], rec["vs_actual"])
        for n, v in rec["rules"].items():
            print("  ", n, {a: (round(b, 2) if isinstance(b, float) else {c: round(e, 3) for c, e in b.items()}) for a, b in v.items()})
    res["policy"] = out
    (ROOT / "docs/results.json").write_text(json.dumps(res))
    # A plain script, so the page also works when opened straight from disk.
    (ROOT / "docs/data.js").write_text("const DATA = " + json.dumps(dict(model=model, results=res)) + ";\n")


if __name__ == "__main__":
    main()
