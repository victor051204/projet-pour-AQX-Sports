"""Training tab: published tables copied correctly, and sane advice. Needs node."""
import json
import math
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# 95% confidence limits of the mean, same figures as the means. The study models log reps, so mean = sqrt(low * high).
CI = {
    "general": [(2.66, 4.04), (4.35, 5.61), (6.69, 7.65), (9.32, 10.20), (11.87, 12.88), (14.23, 15.40), (16.36, 17.90), (18.52, 20.59), (21.22, 23.71), (24.54, 27.53), (28.22, 32.68), (31.97, 39.98)],
    "bench": [(1.71, 3.92), (3.19, 5.28), (5.34, 7.26), (7.72, 10.08), (10.13, 13.08), (12.38, 16.01), (14.28, 19.28), (16.33, 22.91), (19.16, 27.11), (21.80, 34.06), (22.86, 47.66), (22.43, 72.96)],
    "legpress": [(1.67, 29.75), (3.71, 20.39), (6.98, 16.37), (9.78, 17.41), (11.71, 21.30), (14.14, 25.43), (16.24, 31.41), (17.60, 40.62), (19.00, 52.15), (20.09, 67.63), (19.78, 93.30), (17.61, 141.26)],
}


def js(expr):
    code = f"const T=require({json.dumps(str(ROOT / 'docs/training.js'))});console.log(JSON.stringify({expr}))"
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize("curve", CI)
def test_tables_match_the_study(curve):
    t = js("T.LAB")[curve]
    assert len(t["mean"]) == len(t["sd"]) == len(js("T.LOAD")) == len(CI[curve])
    for mean, (lo, hi) in zip(t["mean"], CI[curve]):
        assert mean == pytest.approx(math.sqrt(lo * hi), rel=0.01)
    steps = [b / a for a, b in zip(t["sd"], t["sd"][1:])]  # log-linear in load
    assert max(steps) - min(steps) < 0.02


def test_logs_formula_matches_the_examples_in_the_paper():
    assert js("T.logsMax(13,10)") == pytest.approx(22, abs=0.5)
    assert js("T.logsMax(12,15)") == pytest.approx(25, abs=0.5)
    assert js("T.logsWeight(T.logsMax(40,9),9)") == pytest.approx(40, abs=1e-6)


@pytest.mark.parametrize("curve", CI)
def test_advice_is_sane_everywhere(curve):
    bad = js("""(()=>{const bad=[];for(const w of [5,8,14,40,100,300])for(let reps=1;reps<=20;reps++)for(let left=0;left<=4&&reps+left<=20;left++)for(const keep of [0,2,4]){
      const s={curve:%s,w,reps,left,target:5,keep},a=T.advise(s),id=[w,reps,left,keep];
      a.rows.forEach((r,i)=>{if(![r.w,r.lo,r.hi].every(x=>Number.isFinite(x)&&x>0)||r.lo>r.w+1e-9||r.hi<r.w-1e-9)bad.push(['range',...id,r]);
        if(i&&r.w>a.rows[i-1].w+1e-9)bad.push(['more reps, more weight',...id,r])});
      const same=T.weight(s,reps,left);if(Math.abs(same.w-w)>1e-9)bad.push(['same set',...id,same.w]);
      if(!left&&same.hi-same.lo>1e-6)bad.push(['same set range',...id]);
      if(a.max.w<w-1e-9)bad.push(['max below set',...id])}return bad.slice(0,5)})()""" % json.dumps(curve))
    assert bad == []


def test_rounding_never_goes_above_the_range():
    assert js("[T.loadable({w:103,hi:103.4},5),T.loadable({w:54,hi:55.6},2.5),T.loadable({w:51,hi:60},5)]") == [100, 55, 50]
