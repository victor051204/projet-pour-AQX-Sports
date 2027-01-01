"""The page must give the same odds as the Python model. Synthetic lifters only; needs node."""
import json
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from model import STATES, design, key, raw  # noqa: E402

MODEL = json.loads((ROOT / "docs/model.json").read_text())


def js(expr, data):
    code = (f"const E=require({json.dumps(str(ROOT / 'docs/engine.js'))}),M=require({json.dumps(str(ROOT / 'docs/model.json'))});"
            f"const D=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(D.map(s=>{expr})))")
    return json.loads(subprocess.run(["node", "-e", code], input=json.dumps(data), capture_output=True, text=True, check=True).stdout)


def lifters(lift, k, made, n=60):
    rng = random.Random(f"{lift}{k}{made}")
    out = []
    for _ in range(n):
        w1 = 2.5 * rng.randint(24, 100)
        last = w1 if k == 2 else w1 + 2.5 * rng.randint(0, 5)
        out.append(dict(lift=lift, k=k, sex=rng.choice("MF"), equipment=rng.choice(["Raw", "Wraps", "Single-ply"]),
                        bw=rng.uniform(45, 140), prior=rng.choice([None, last * rng.uniform(0.8, 1.2)]),
                        w1=w1, made1=made if k == 2 else rng.random() < 0.8, last=last, madeLast=made,
                        w=last + 2.5 * rng.randint(0 if not made else 1, 6)))
    return out


@pytest.mark.parametrize("state", STATES)
def test_same_odds_as_python(state):
    rows = lifters(*state)
    d = pl.DataFrame(rows, infer_schema_length=None).rename(dict(sex="Sex", equipment="Equipment", bw="BodyweightKg"))
    m = MODEL["models"][key(*state)]
    r = raw(d)
    want = norm.cdf(design(r, d, m["specs"], *state[1:]) @ np.array(m["beta"]))
    jump = design(r, d, m["specs"], *state[1:], False) @ np.array(m["jump"])
    got = js("[E.cdf(E.record(M,s,s.w)),E.typicalJump(M,s)]", rows)
    np.testing.assert_allclose([g[0] for g in got], want, atol=1e-6)
    np.testing.assert_allclose([g[1] for g in got], jump, atol=1e-9)


@pytest.mark.parametrize("state", STATES)
def test_advice_is_legal_and_sane(state):
    for a in js("{const a=E.advise(M,s);return{...a,at:0,last:s.last,made:s.madeLast}}".join(["(()=>", ")()"]), lifters(*state)):
        assert a["call"] >= a["last"] and (not a["made"] or a["call"] > a["last"])
        assert a["call"] in a["grid"]
        p = [r["p"] for r in a["rows"]]
        assert all(x > y for x, y in zip(p, p[1:])), "a heavier bar is never easier"
        assert all(r["lo"] <= r["p"] + 1e-9 and r["p"] <= r["hi"] + 1e-9 for r in a["rows"])
        assert abs(100 * np.log(a["call"] / a["planned"])) <= 2.5 or abs(a["call"] - a["planned"]) <= 2.5


def test_bombing_out_makes_the_call_lighter():
    """Same bar, same plan: with no good lift yet, never go heavier than with one in the bank."""
    base = dict(lift="Squat", k=3, sex="M", equipment="Raw", bw=83, prior=200, w1=180, last=190, madeLast=False, planned=190)
    safe, risky = js("E.advise(M,s).call", [{**base, "made1": True}, {**base, "made1": False}])
    assert risky <= safe


def test_every_plan_the_form_accepts_gets_an_answer():
    """Light weights: no 2.5 kg step may fall close to the plan. The tool must still answer."""
    bad = js("""(()=>{const bad=[];for(const lift of ['Squat','Bench','Deadlift'])for(const k of [2,3])for(const made of [true,false])
      for(let last=25;last<=120;last+=2.5)for(let up=made?0.5:0;up<=6;up+=0.5){
        const s={lift,k,sex:'F',equipment:'Raw',bw:60,prior:null,w1:k===2?last:last-2.5,made1:k===2?made:true,last,madeLast:made,planned:last+up};
        if(s.planned>E.grid(M,s).pop())continue;
        try{const a=E.advise(M,s);if(!a.rows.some(r=>r.near&&r.w===a.call)||!(a.at(a.call).p>0))bad.push([lift,k,made,last,up])}catch(e){bad.push([lift,k,made,last,up,e.message])}
      }return bad.slice(0,5)})()""", [0])[0]
    assert bad == []
