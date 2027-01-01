"""Write paper/generated.tex (tables and figure data) from docs/results.json, so the paper matches the site."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "docs/results.json").read_text())
LIFTS = ["Squat", "Bench", "Deadlift"]
NAME = {"Squat": "Squat", "Bench": "Bench press", "Deadlift": "Deadlift"}
main = {(c["lift"], c["k"]): c for c in R["causal"] if c["period"] == "main"}
rep = {(c["lift"], c["k"]): c for c in R["causal"] if c["period"] != "main"}
pol = {p["lift"]: p for p in R["policy"]}
out = []


def define(name, body):
    out.append(f"\\newcommand{{\\{name}}}{{%\n{body}}}\n")


def rows(name, lines):
    define(name, "".join(" & ".join(x) + " \\\\\n" if x else "\\addlinespace\n" for x in lines))


rows("costrows", [x for k in (2, 3) for x in [[
    "Second" if k == 2 else "Third", NAME[l], f"{-c['within']['naive']:.1f}", f"{-c['within']['pp']:.1f} ({c['within']['se']:.1f})",
    f"{-c['range']['low']:.1f}--{-c['range']['high']:.1f}", f"{c['within']['F']:.0f}", f"{c['within']['n']:,}",
    f"{-rep[l, k]['within']['pp']:.1f} ({rep[l, k]['within']['se']:.1f})"] for l in LIFTS for c in [main[l, k]]] + ([[]] if k == 2 else [])])

names = {"Opener": "opener", "Squat_2": "squat 2", "Squat_3": "squat 3", "Bench_2": "bench 2", "Bench_3": "bench 3"}
before = [(k, l, n, v) for k in (2, 3) for l in LIFTS for n, v in main[l, k]["placebo"].items() if v["before"]]
after = [v for c in main.values() for v in c["placebo"].values() if not v["before"]]
text = lambda v: f"${v['pp']:.1f}$ ({v['se']:.1f})" + ("*" if v["fails"] else "")
rows("placeborows", [["Second" if k == 2 else "Third", NAME[l]] + [next((text(v) for a, b, n, v in before if (a, b, n) == (k, l, m)), "--") for m in names]
                     for k, l in [(2, "Bench"), (2, "Deadlift"), (3, "Squat"), (3, "Bench"), (3, "Deadlift")]])
define("nbefore", str(len(before))); define("nbeforefail", str(sum(v["fails"] for *_, v in before)))
define("nafter", str(len(after))); define("nafterfail", str(sum(v["fails"] for v in after)))

label = dict(base="Average for that lift, attempt and last result", jump="Jump only", ours="This model", gbm="Boosted trees, more inputs")
rows("scorerows", [[label[n], f"{R['scores'][n]['logloss']:.4f}", f"{R['scores'][n]['brier']:.4f}", f"{R['scores'][n]['auc']:.3f}"] for n in label])

k3 = lambda r, n="central": f"{r['kilos'][n]:.1f}"
rows("policyrows", [[NAME[l], f"{p['actual']['model_kilos']:.1f}", k3(p["rules"]["+2.5%"]), k3(p["rules"]["call+2.5kg"]), k3(p["rules"]["tool"]),
                     f"{k3(p['rules']['tool'], 'high')}--{k3(p['rules']['tool'], 'low')}",
                     f"{100 * p['actual']['make']:.0f} to {100 * p['rules']['tool']['make']['central']:.0f}", f"{p['breakeven']:.1f}"] for l, p in pol.items()])

xy = lambda pts: " ".join(f"({x:.2f},{y:.2f})" for x, y in pts)
for l in LIFTS:
    p = pol[l]
    define("obs" + l, xy((o["jump"], 100 * o["made"]) for o in p["observed"]))
    for n in ("low", "central", "high"):
        define(f"moved{l}{n}", xy((p["actual"]["jump"] + m["d"], 100 * m[n]) for m in p["moved"]))
    c = next(c for c in R["calibration"] if c["lift"] == l)
    define("cal" + l, xy(zip([100 * v for v in c["p"]], [100 * v for v in c["made"]])))
(ROOT / "paper/generated.tex").write_text("% Written by paper/tables.py from docs/results.json. Do not edit.\n" + "".join(out))
