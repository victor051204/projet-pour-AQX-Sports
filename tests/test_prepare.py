"""No feature may reveal the result of the attempt it describes. Synthetic lifters only."""
import sys
from datetime import date
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from prepare import LIFTS, add_history, add_rival, attempts  # noqa: E402

ATTEMPTS = [(l, i) for l in LIFTS for i in (1, 2, 3)]
TODAY = {"Squat": (200, 210, 215), "Bench": (130, 135, 140), "Deadlift": (240, 250, 260)}


def lifter(name, day, shift=0, flip=()):
    row = dict(Name=name, Sex="M", Event="SBD", Equipment="Raw", Division="Open", WeightClassKg="93", Tested="Yes",
               Federation="F", Date=day, MeetName="Meet", MeetTown="Town", Age=25.0, BodyweightKg=92.0)
    for l, i in ATTEMPTS:
        row[f"{l}{i}Kg"] = float(TODAY[l][i - 1] + shift) * (-1 if (l, i) in flip else 1)
    for l in LIFTS:
        row[f"Best3{l}Kg"] = max(row[f"{l}{i}Kg"] for i in (1, 2, 3))
    return row


def table(flip=()):
    now = date(2024, 5, 1)
    rows = [lifter("A", date(2023, 5, 1), -20), lifter("A", now, 0, flip)]
    rows += [lifter(f"R{s}", now, s) for s in (-10, -5, -2, -1, 1, 2, 5, 10)]  # close enough for one miss to change the next rival
    full = pl.DataFrame(rows)
    meet = full.filter(pl.col("Date") == now).with_row_index("rid")
    return attempts(add_history(add_rival(meet), full)).filter(pl.col("Name") == "A")


def order(lift, k):
    return ATTEMPTS.index((lift, k))


@pytest.mark.parametrize("lift,k", [(l, k) for l in LIFTS for k in (2, 3)])
def test_features_ignore_this_attempt_and_later_ones(lift, k):
    pick = lambda t: t.filter((pl.col("lift") == lift) & (pl.col("k") == k)).drop("made").to_dicts()
    plain = pick(table())
    assert len(plain) == 1
    for later in ATTEMPTS[order(lift, k):]:
        assert pick(table({later})) == plain, f"{lift} {k} reveals the result of {later}"


def test_history_uses_earlier_meets_only():
    t = table()
    assert t.filter(pl.col("lift") == "Squat")["prior"].to_list() == [195.0, 195.0]
    assert t["n_prior"].unique().to_list() == [1]
