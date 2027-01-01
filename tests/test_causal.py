"""The cost range must cover sampling error and the worst placebo. Synthetic data with a known cost."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from causal import bounds, tsls  # noqa: E402


def est(pp, se, naive=-1.0):
    return dict(pp=pp, se=se, naive=naive)


def test_range_covers_sampling_error_and_bias():
    r = bounds(est(-6, 0.5), est(-5, 0.3), {"Opener": est(-2, 0.3), "Squat_2": est(1, 0.3)})
    assert r["high"] == pytest.approx(-6 - 1.96 * 0.5)
    assert r["low"] == pytest.approx(-4 + 1.96 * np.hypot(0.5, 0.3))
    assert bounds(est(-6, 0.5), est(-9, 0.3), {"Opener": est(-2, 0.3)})["high"] == -9


def test_low_end_never_goes_below_the_raw_slope():
    assert bounds(est(-2, 0.8), est(-2, 0.3), {"Opener": est(-2, 0.3)})["low"] == -1


def test_instrument_recovers_a_known_cost_when_form_is_hidden():
    rng = np.random.default_rng(0)
    people, days = 20_000, 4
    c = np.repeat(np.arange(people), days)
    form, pull = rng.normal(size=len(c)), rng.integers(0, 2, len(c)).astype(float)
    jump = 4 + form + pull + rng.normal(size=len(c))                 # lifters go big on good days
    made = (rng.random(len(c)) < 0.7 + 0.12 * form - 0.05 * (jump - 4)).astype(float)
    r = tsls(made, jump, rng.normal(size=(len(c), 1)), pull[:, None], c, True)
    assert abs(r["pp"] + 5) < 3 * r["se"] + 0.3
    assert r["naive"] > -2, "the raw slope should look nearly free"
