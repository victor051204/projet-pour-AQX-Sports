"""Turn the OpenPowerlifting CSV into one row per attempt 2 / attempt 3.

Every feature is knowable when the attempt is called: history uses strictly
earlier dates, and same-day information only uses lifts already performed.

Usage: python pipeline/prepare.py [path/to/openpowerlifting.csv]
"""
import glob
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LIFTS = ["Squat", "Bench", "Deadlift"]
EQUIPMENT = ["Raw", "Wraps", "Single-ply"]
FIRST_YEAR = 2015


def load(csv):
    num = [f"{l}{i}Kg" for l in LIFTS for i in (1, 2, 3)]
    num += [f"Best3{l}Kg" for l in LIFTS] + ["Age", "BodyweightKg"]
    text = ["Name", "Sex", "Event", "Equipment", "Division", "WeightClassKg", "Tested",
            "Federation", "Date", "MeetName", "MeetTown", "MeetCountry", "Place", "Sanctioned"]
    return (
        pl.scan_csv(csv, infer_schema_length=0)
        .select(text + num)
        .filter(pl.col("Equipment").is_in(EQUIPMENT) & pl.col("Sex").is_in(["M", "F"]))
        .with_columns(pl.col(num).cast(pl.Float64, strict=False),
                      pl.col("Date").str.to_date("%Y-%m-%d", strict=False))
        .drop_nulls(["Date", "Name"])
        .collect()
    )


def add_history(df, full):
    """Attach each lifter's record before the meet date, same equipment."""
    keys = ["Name", "Sex", "Equipment"]
    daily = full.group_by(keys + ["Date"]).agg(
        *[pl.col(f"Best3{l}Kg").max().alias(f"day_{l}") for l in LIFTS]
    ).sort(keys + ["Date"])
    # cum_max over a shifted column = best on strictly earlier dates
    daily = daily.with_columns(
        *[pl.col(f"day_{l}").clip(lower_bound=0).shift(1).cum_max().forward_fill()
          .over(keys, order_by="Date").alias(f"prior_{l}") for l in LIFTS],
        pl.col("Date").shift(1).over(keys, order_by="Date").alias("prev_date"),
        (pl.int_range(pl.len()).over(keys, order_by="Date")).alias("n_prior"),
    ).drop([f"day_{l}" for l in LIFTS])
    return df.join(daily, on=keys + ["Date"], how="left")


def add_rival(df):
    """Deadlift needed on attempt 3 to pass the next lifter above, after round 2."""
    grp = ["MeetName", "Date", "Federation", "MeetTown", "Sex", "Equipment", "Division", "WeightClassKg"]
    best = lambda l, k: pl.max_horizontal(*[pl.col(f"{l}{i}Kg") for i in range(1, k + 1)]).clip(lower_bound=0)
    d = df.with_columns(sb=best("Squat", 3) + best("Bench", 3), sq=best("Squat", 3),
                        be=best("Bench", 3), dl2=best("Deadlift", 2))
    d = d.with_columns(cur=pl.when((pl.col("sq") > 0) & (pl.col("be") > 0) & (pl.col("dl2") > 0))
                       .then(pl.col("sb") + pl.col("dl2")))
    alive = d.filter(pl.col("cur").is_not_null()).select(grp + ["cur", "Name"]).unique(grp + ["Name"])
    nxt = alive.group_by(grp).agg(pl.col("cur").sort())
    d = d.join(nxt, on=grp, how="left", suffix="_all", nulls_equal=True)
    d = d.with_columns(
        rival=pl.col("cur_all").list.eval(pl.element()).list.drop_nulls())
    above = (d.select("rid", "cur", "rival").explode("rival").filter(pl.col("rival") > pl.col("cur"))
             .group_by("rid").agg(pl.col("rival").min().alias("rival_total")))
    d = d.drop("rival", "cur_all").join(above, on="rid", how="left")
    return d.with_columns(
        need_dl=((pl.col("rival_total") - pl.col("sb")) / 2.5).floor() * 2.5 + 2.5)


def attempts(df):
    out = []
    df = df.with_columns(*[pl.when(pl.col(f"prior_{l}") > 0).then(pl.col(f"prior_{l}")).alias(f"prior_{l}") for l in LIFTS])
    ratio = lambda l: (pl.max_horizontal(*[pl.col(f"{l}{i}Kg") for i in (1, 2, 3)]).clip(lower_bound=0)
                       / pl.col(f"prior_{l}")).alias(f"form_{l}")
    base = ["rid", "Name", "Sex", "Equipment", "Age", "BodyweightKg", "Tested", "Federation", "Date",
            "MeetName", "MeetTown", "n_prior", "prev_date", "rival_total", "need_dl", "sb"]
    d = df.with_columns(ratio("Squat"), ratio("Bench"))
    for l in LIFTS:
        for k in (2, 3):
            w1, w2, w = pl.col(f"{l}1Kg"), pl.col(f"{l}2Kg"), pl.col(f"{l}{k}Kg")
            last = pl.col(f"{l}{k-1}Kg")
            q = d.filter(w1.is_not_null() & last.is_not_null() & w.is_not_null()
                         & (w1 != 0) & (w.abs() >= last.abs()) & (last.abs() >= w1.abs()))
            out.append(q.select(
                *base,
                pl.lit(l).alias("lift"), pl.lit(k).alias("k"),
                w.abs().alias("w"), (w > 0).alias("made"),
                last.abs().alias("last"), (last > 0).alias("made_last"),
                w1.abs().alias("w1"), (w1 > 0).alias("made1"),
                pl.max_horizontal(w1, last).clip(lower_bound=0).alias("best_today"),
                pl.col(f"prior_{l}").alias("prior"),
                (pl.col("form_Squat") if l != "Squat" else pl.lit(None, pl.Float64)).alias("form_sq"),
                (pl.col("form_Bench") if l == "Deadlift" else pl.lit(None, pl.Float64)).alias("form_be"),
            ))
    # The subtotal is known once squat and bench are over. The rival is found from
    # totals after deadlift 2, so it would reveal the result of that attempt.
    deadlift = pl.col("lift") == "Deadlift"
    return pl.concat(out).with_columns(
        pl.when(deadlift).then(pl.col("sb")).alias("sb"),
        *[pl.when(deadlift & (pl.col("k") == 3)).then(pl.col(c)).alias(c) for c in ("rival_total", "need_dl")])


def main():
    csv = sys.argv[1] if len(sys.argv) > 1 else sorted(glob.glob(str(DATA / "*/openpowerlifting-*.csv")))[-1]
    full = load(csv)
    att = [f"{l}{i}Kg" for l in LIFTS for i in (1, 2, 3)]
    sbd = (full.filter((pl.col("Event") == "SBD") & (pl.col("Date").dt.year() >= FIRST_YEAR)
                       & (pl.col("Sanctioned") == "Yes") & (pl.col("BodyweightKg") > 25))
           .with_row_index("rid"))
    sbd = add_rival(sbd)
    # Lifters entered in several divisions appear once per division: keep one copy.
    sbd = sbd.sort("rival_total", nulls_last=True).unique(["Name", "Date", "Equipment"] + att, keep="first", maintain_order=True)
    sbd = add_history(sbd, full)
    a = attempts(sbd)
    DATA.mkdir(exist_ok=True)
    a.write_parquet(DATA / "attempts.parquet")
    print(f"{len(sbd):,} lifter-days, {len(a):,} attempts, {a['Name'].n_unique():,} lifters, "
          f"{a['Date'].min()} to {a['Date'].max()}")


if __name__ == "__main__":
    main()
