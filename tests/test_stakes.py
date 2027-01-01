"""Gaps between places and calls after a miss, on made-up lifters."""
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from stakes import after_miss, gaps  # noqa: E402


def entry(name, place, total, division="Open"):
    return dict(Name=name, Place=place, TotalKg=total, Division=division, MeetName="M", Date="2020-01-01", Federation="F",
                MeetTown=None, Sex="M", Equipment="Raw", WeightClassKg="83")


def test_gap_to_the_place_above_counts_each_lifter_once():
    d = pl.DataFrame([entry("A", "1", 600.0), entry("B", "2", 595.0), entry("C", "3", 580.0), entry("X", "DQ", None),
                      entry("C", "1", 580.0, "Junior"), entry("B", "2", 500.0, "Junior")])
    g = gaps(d)
    assert dict(zip(g["Name"], g["gap"])) == {"B": 5.0, "C": 15.0}


def test_after_miss_splits_same_and_heavier():
    a = pl.DataFrame(dict(lift=["Squat"] * 5, k=[3, 3, 3, 2, 3], made_last=[False, False, False, False, True],
                          last=[100.0] * 5, w=[100.0, 100.0, 105.0, 105.0, 105.0], made=[True, False, True, False, False]))
    got = {r["heavier"]: (r["n"], r["made"]) for r in after_miss(a).to_dicts()}
    assert got == {False: (2, 0.5), True: (1, 1.0)}
