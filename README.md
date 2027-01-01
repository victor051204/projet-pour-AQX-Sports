# What should go on the bar next?

In powerlifting, a lifter gets three attempts per lift and the coach has about
a minute to name the next weight. Too heavy and the attempt is lost. Too light
and kilos stay on the floor.

This tool takes the attempts already made and gives the chance of making each
possible next weight, a plausible range, and the call worth the most kilos on
average. If you need a specific weight to win, it gives the chance of that too.

![The tool recommending 200 kg for a third squat attempt](docs/screenshot.png)

The choices and their sources are explained in the [paper](paper/paper.pdf). To
rebuild it, run `python paper/tables.py`, then `latexmk -pdf paper.tex` in `paper/`.

## Try it

**https://victor051204.github.io/projet-pour-AQX-Sports/**

There is nothing to install, and what you type stays on your device. You can also
open `docs/index.html` from a copy of this repository.

There are two tabs:

- **Competition**: the next attempt on squat, bench press or deadlift. This is
  our own analysis, described below.
- **Training**: the weight for your next set on 27 exercises, and an estimate of
  your one-rep max. It applies two published studies.

The **Data and method** button at the top opens the analysis, the tests and the
limits. Photos come from Unsplash, under the
[Unsplash licence](https://unsplash.com/license).

## What we found

Based on 6.2 million second and third attempts since 2015.

**Small margins decide places.** Among lifters below first place, 14% finish
within 2.5 kg of the place above and 20% within 5 kg. Of those within 5 kg, 45%
had missed their last deadlift.

**Raw records make heavy calls look almost free.** Lifters add a lot of weight
on days when the last lift flew up. A model trained directly on the records
learns that habit and recommends absurd jumps.

**The same trap appears after a miss.** Lifters who add weight after a missed
second make their third more often than those who repeat it: 61% against 52% on
squat, 47% against 35% on bench and deadlift. The likelier reason is why they
missed, not the extra weight. The records do not say, so we cannot prove it.

**The real cost is probably much higher.** Lifters are drawn to round
numbers: someone who made 197.5 kg is pulled to 200, someone who made 202.5 is
not. That moves the jump for a reason mostly unrelated to form. Comparing each
lifter with themselves, on third attempts after a made second, each extra 1% of
weight costs:

| Lift | Raw records | Best estimate | Plausible range |
|---|---|---|---|
| Squat | 0.7 points | 5.4 points | 0.7 to 7.0 |
| Bench | 2.2 points | 7.0 points | 2.2 to 8.8 |
| Deadlift | 1.7 points | 5.8 points | 1.7 to 7.0 |

The range covers both chance and the known flaws of the method (see Limits). Its
low end is the raw record: we cannot rule out that the flaws explain the whole
difference.

**For more kilos on average, most squat and deadlift third attempts could be
slightly heavier.** We
replayed the 2026 third attempts that followed a made second, moving each call
by 2.5% at most (or one 2.5 kg step). Average kilos added, with misses counted
as zero:

| Lift | Lifters' own calls | Their call + 2.5 kg | Tool | Tool, across the cost range | Success, lifters → tool |
|---|---|---|---|---|---|
| Squat | 5.7 kg | 6.5 kg | 6.7 kg | 6.4 to 7.7 kg | 68% → 59% |
| Bench | 2.5 kg | 2.6 kg | 2.7 kg | 2.6 to 3.0 kg | 51% → 45% |
| Deadlift | 6.2 kg | 6.9 kg | 7.0 kg | 6.8 to 7.9 kg | 63% → 54% |

- **Simple advice goes a long way.** Adding 2.5 kg to the call captures about
  three quarters of the gain on squat and deadlift, and a third on bench.
- **The advice does not hang on our exact estimate.** It would stop paying only if
  1% cost about 10 to 11 points, above the top of every range.
- **These gains are model estimates.** Nobody observed the lifts that were not
  called, and no coach has tested the tool at a meet yet.

## Does it hold up?

The odds were learned on 2015 to 2025 and tested on 2026: 721,603 attempts by
87,065 lifters.

| Model | Log loss (lower is better) | AUC (higher is better) |
|---|---|---|
| Average for that lift, attempt and last result | 0.5473 | 0.701 |
| Size of the jump only | 0.5443 | 0.708 |
| **This tool** | **0.5341** | **0.726** |
| Boosted trees | 0.5287 | 0.733 |

Predicted and actual success rates stay within about 1.6 points of each other
across tenths of each lift's attempts, all situations pooled. Boosted trees predict slightly better,
but they learn the same trap as the raw records. We kept the simpler model
because its answer to "what if we add 2.5 kg?" can be corrected.

This test covers only the weights lifters really chose. The cost of extra
weight was estimated on data up to 2024 and re-estimated on 2025 and 2026 alone.
The direction was the same in all six cases (three lifts, second and third
attempts), though the second bench attempt is not significant on its own.

## The Training tab

Competition records cover three lifts only, so this tab relies on published work.
We did not validate it ourselves.

- **Best estimate:** loading tables from
  [Nuzzo et al. (2024)](https://doi.org/10.1007/s40279-023-01937-7), a review of
  269 studies in which people's real max was measured. It has curves for the
  bench press and leg press, and an average curve that we use for the other 25
  exercises.
- **Range:** people one standard deviation either side of the average, plus the
  formula from [Marzagao (2026)](https://arxiv.org/abs/2603.17495), fitted on
  303,494 logged sets across 388 exercises. That study is a preprint by an
  employee of the app that supplied the data, and no max was measured.

The range is narrow when the next set is close to the last one and wide when it
is not. We assume a person stays equally enduring, compared with others, from
one set to the next. If not, the true range is wider, especially for the leg
press. Fatigue, pain and technique are not taken into account.

## Limits of the Competition tab

- **The round-number comparison is imperfect.** We checked it against 15 results
  already decided before the nudged attempt (the opener and earlier lifts), which
  it cannot affect. 12 still show an effect. None of 12 results decided later do.
  Our first version, which pooled all lifters, failed too, so we switched to
  comparing each lifter with themselves. The failures all have the same sign as
  the cost, so they probably exaggerate it. The low end of the range subtracts
  the largest one, with its sampling error.
- **The odds are uneven.** They run about 2 points too high for lifters in their
  50s and 60s and 4 points past 70. After a miss, they can be off by 5 points.
  About a fifth of attempts are in federations where they are off by more than 3.
- **The plan moves the odds a lot**, because real plans say how a lifter looks
  that day. Enter the call you would make without the tool, not its own advice.
- **After a miss, the cost cannot be measured**, because most lifters repeat the
  weight. The tool borrows the cost measured after a made attempt.
- **The tool stays close to the plan.** It never moves a call by more than 2.5%
  or one 2.5 kg step.
- **The records do not include** bar speed, pain, fatigue or injury. A heavier
  call means more misses. If a safe lift secures the placing, take it.
- It covers raw, wraps and single-ply lifting with kilo plates.

## Rebuild everything

You need Python 3.13, and Node.js for the tests. The data is a 172 MB download,
and the pipeline takes about two minutes on a 4-core machine.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p data
curl -L -o data/opl.zip https://openpowerlifting.gitlab.io/opl-csv/files/openpowerlifting-latest.zip
unzip data/opl.zip -d data
export OPENBLAS_NUM_THREADS=1
.venv/bin/python pipeline/prepare.py   # one row per attempt
.venv/bin/python pipeline/causal.py    # cost of extra weight, and its checks
.venv/bin/python pipeline/model.py     # odds, and the 2026 test
.venv/bin/python pipeline/stakes.py    # gaps between places, and calls after a miss
.venv/bin/python pipeline/policy.py    # replay of 2026, and the site's data
.venv/bin/python -m pytest
```

We used the 26 December 2026 release. A later one will give slightly different
numbers. The tests do not need the data. They check that the browser and Python
agree, that every accepted input gets an answer, that the
cost method recovers a known cost in simulated data, and that no attempt's result
leaks into the information used to predict it.

| Folder | Contents |
|---|---|
| `docs/` | The website, the fitted model and all results |
| `pipeline/` | Data preparation, cost estimate, model and replay |
| `tests/` | Tests |

## Data and licence

This project uses data from the OpenPowerlifting project,
https://www.openpowerlifting.org. You may download a copy of the data at
https://gitlab.com/openpowerlifting/opl-data. The data is in the public domain.
No lifter names are published here.

The Training tab uses figures 2 to 4 of Nuzzo et al. and the formula of Marzagao,
both under CC BY 4.0.

The code is under the [MIT licence](LICENSE).
