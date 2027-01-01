# What should go on the bar next?

*Live odds for the next powerlifting attempt.*

Try it: https://victor051204.github.io/projet-pour-AQX-Sports/
Code: https://github.com/victor051204/projet-pour-AQX-Sports

## The problem

A powerlifter gets three attempts per lift. After each one, the coach has about
a minute to name the next weight. Too heavy and the attempt is lost. Too light
and kilos stay on the floor. In 2015 to 2026 meets, 35% of third squats, 52% of
third benches and 39% of third deadlifts were missed.

## What it does

Enter the attempts so far. The tool shows:

- the call worth the most kilos on average, and the plates to load;
- the chance of making every nearby weight, with a plausible range;
- the chance of making the weight you need to win.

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

To find the real cost, we used the pull of round numbers. Someone who made
197.5 kg is drawn to 200; someone who made 202.5 is not. Comparing each lifter
with themselves, each extra 1% on a third attempt costs 5 to 7 points of success.
The raw records suggest 1 or 2.

## What we learned

- **The odds are reliable.** On 721,603 attempts from 2026 that the model had
  never seen, predicted and actual success rates stay within about 1.6 points.
- **Many lifters finish too light.** After a made second attempt, a third squat
  or deadlift could usually be a little heavier. The estimated gain is 1.1 kg per
  squat, 0.8 kg per deadlift and 0.2 kg per bench press, in exchange for more misses.

## Real-world impact

Coaches get a second opinion that fits inside the one-minute window. Lifters
without a coach get one at all. The method also applies to other sports where
people take bigger risks when they feel good.

## Limits

The competition gains are estimates, since nobody observed the lifts that were not called.
The round-number comparison is imperfect: 10 of our 27 checks still show a small
effect where there should be none, so we show a range. The tool knows nothing
about pain, fatigue or bar speed, and it stays within 2.5% of the plan, or one
2.5 kg step.

## Built with

Python, Polars, NumPy, SciPy, scikit-learn, LightGBM, JavaScript
