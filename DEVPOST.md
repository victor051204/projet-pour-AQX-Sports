# What should go on the bar next?

*Live odds for the next powerlifting attempt.*

Try it: https://victor051204.github.io/projet-pour-AQX-Sports/
Code: https://github.com/victor051204/projet-pour-AQX-Sports
Paper, with sources: `paper/paper.pdf` in the code repository

## The problem

A powerlifter gets three attempts per lift. After each one, the coach has about
a minute to name the next weight. Too heavy and the attempt is lost. Too light
and kilos stay on the floor. In 2015 to 2026 meets, 35% of third squats, 52% of
third benches and 39% of third deadlifts were missed.

It matters for the ranking: among lifters below first place, one in five finishes
within 5 kg of the place above, and 45% of those had missed their last deadlift.

## What it does

Enter the attempts so far. The tool shows:

- the call worth the most kilos on average, and the plates to load;
- the chance of making every nearby weight, with a plausible range;
- the chance of making the weight you need to win.

Example: a lifter has squatted 180 and 190 kg. The usual next call is 197.5 kg,
made 72% of the time. The tool suggests 200 kg: 65% make it, and it is worth 1.1 kg
more on average.

A second tab covers training: enter a set on any of 27 exercises and get the
weight for the next one, with a range. It applies two published studies, which we
have not validated ourselves.

It runs in a browser, with no account or installation.

## How we built it

We used 6.2 million second and third attempts by 391,000 lifters, from the
public-domain OpenPowerlifting records.

The hard part was a trap in the data. Lifters who make big jumps succeed about
as often as those who make small ones, because they only go big on good days. A
model trained on that says weight is almost free.

The same trap shows after a miss. On bench, lifters who add weight after a missed
second make their third 47% of the time, against 35% for those who repeat it. Taken
as advice, that would mean loading more after every miss. More likely, they missed
for different reasons.

To find the real cost, we used the pull of round numbers. Someone who made
197.5 kg is drawn to 200; someone who made 202.5 is not. Comparing each lifter
with themselves, our best estimate is that each extra 1% on a third attempt costs
5 to 7 points of success, depending on the lift. The raw records suggest 1 to 2.
Allowing for the method's flaws and for chance, the range runs from the raw
records up to 9 points.

Other calculators show how often a weight or a jump is made. We found none that
corrects for lifters going heavy on their good days.

## What we learned

- **The odds match reality for the weights lifters choose.** On 721,603 attempts
  from 2026 that the model had never seen, predicted and actual success rates stay
  within about 1.6 points. This does not test weights nobody called.
- **For more kilos on average, many lifters could go a little heavier.** After a
  made second attempt, the estimated gain is 1.1 kg per squat, 0.8 kg per deadlift
  and 0.2 kg per bench press. The price is more misses: squat success falls from
  68% to 59%.
- **A simple rule gets most of it.** Adding 2.5 kg to the planned call captures
  about three quarters of the gain on squat and deadlift, but only a third on bench.
- **The advice is robust.** It would stop paying only if 1% cost about 10 points or
  more, above the top of our range.

## Real-world impact

Coaches get a second opinion that fits inside the one-minute window. Lifters
without a coach get one at all. It has not been tested at a meet yet: that is the
next step, starting with a small trial with coaches.

## Limits

The competition gains are estimates, since nobody observed the lifts that were not called.
The round-number comparison is imperfect: 12 of 15 checks on results decided
before the attempt still show an effect where there should be none. They probably
exaggerate the cost, so we show a wide range. The odds are slightly too high for
lifters over 50. The tool knows nothing
about pain, fatigue or bar speed, and it stays within 2.5% of the plan, or one
2.5 kg step.

## Data

This project uses data from the OpenPowerlifting project,
https://www.openpowerlifting.org. You may download a copy of the data at
https://gitlab.com/openpowerlifting/opl-data.

## Built with

Python, Polars, NumPy, SciPy, scikit-learn, LightGBM, JavaScript
