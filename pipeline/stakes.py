"""Two facts for the page, added to docs/results.json as "stakes".

place: how far lifters finish behind the place above. A lifter entered in several
       divisions of a meet counts once, in the division with the most lifters.
after_miss: third attempts after a missed second, same weight against a heavier one.
Run after model.py and before policy.py. Usage: python pipeline/stakes.py [path/to/openpowerlifting.csv]
"""
import glob
import json
import sys

import polars as pl

from prepare import DATA, EQUIPMENT, FIRST_YEAR, LIFTS, ROOT

MEET = ["MeetName", "Date", "Federation", "MeetTown"]
CLASS = MEET + ["Sex", "Equipment", "Division", "WeightClassKg"]


def gaps(d):
    """One row per lifter and meet: kilos behind the place above, in their largest division."""
    d = d.with_columns(pl.col("Place").cast(pl.Int32, strict=False).alias("rank")).filter(
        pl.col("rank").is_not_null() & (pl.col("TotalKg") > 0)).with_columns(pl.len().over(CLASS).alias("entrants"))
    above = d.group_by(CLASS + ["rank"]).agg(pl.col("TotalKg").min().alias("above")).with_columns(pl.col("rank") + 1)
    d = d.sort("entrants", descending=True, maintain_order=True).unique(MEET + ["Name", "Sex"], keep="first", maintain_order=True)
    return (d.join(above, on=CLASS + ["rank"], how="inner", nulls_equal=True)
            .with_columns((pl.col("above") - pl.col("TotalKg")).alias("gap")).filter(pl.col("gap") >= 0))


def after_miss(a):
    a = a.filter((pl.col("k") == 3) & ~pl.col("made_last") & (pl.col("w") >= pl.col("last")))
    return a.group_by("lift", (pl.col("w") > pl.col("last")).alias("heavier")).agg(pl.len().alias("n"), pl.col("made").mean())


def main():
    csv = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(str(DATA / "*/openpowerlifting-*.csv")))[-1]
    d = (pl.scan_csv(csv, infer_schema_length=0).select(["Name", "Event", "Place", "TotalKg", "Deadlift3Kg"] + CLASS)
         .filter((pl.col("Event") == "SBD") & pl.col("Equipment").is_in(EQUIPMENT) & (pl.col("Date") >= str(FIRST_YEAR)))
         .with_columns(pl.col("TotalKg", "Deadlift3Kg").cast(pl.Float64, strict=False)).collect())
    g = gaps(d)
    near = g.filter((pl.col("gap") <= 5) & pl.col("Deadlift3Kg").is_not_null())
    place = dict(n=len(g), within={str(k): float((g["gap"] <= k).mean()) for k in (2.5, 5, 10)}, median=float(g["gap"].median()),
                 podium=float((g.filter(pl.col("rank") <= 4)["gap"] <= 5).mean()), near_n=len(near), near_missed=float((near["Deadlift3Kg"] < 0).mean()))
    m = {(r["lift"], r["heavier"]): r for r in after_miss(pl.read_parquet(DATA / "attempts.parquet")).to_dicts()}
    miss = [dict(lift=l, same=m[l, False]["made"], heavier=m[l, True]["made"], n_same=m[l, False]["n"], n_heavier=m[l, True]["n"]) for l in LIFTS]
    path = ROOT / "docs/results.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "stakes": dict(place=place, after_miss=miss)}))
    print(place, *miss, sep="\n")


if __name__ == "__main__":
    main()
