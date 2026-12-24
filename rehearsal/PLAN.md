# Dress rehearsal: the plan, written before the run

Written Dec 24, 2026, before the session was started. The commit time is the proof.

## What we saw

In practice, Autofit's two improved models beat plain TabPFN on log loss by 2.7% and 3.4%. On the live days
they lost. Both models are far too sure of themselves on the live days: practice log loss was 0.12 to 0.17,
and live log loss for Dec 11 to 18 is 0.37. The practice weeks were calm. The live days had storms. On the
calm weeks a slightly *sharper* model scored better, so Autofit kept one in both improved models
(temperature 0.9 and 0.85). On the live days the best single temperature is about 2, in the other direction.

## The question

Autofit can only be as good as the exam we set it. If the exam looks like the job, does it pick better?

## What changes

One thing: the validation rows. Instead of the newest week of this winter, Autofit is scored on Dec 11 to 18
of six past winters (2017-18 to 2022-23), each seen as this winter is seen live: Nov 15 to Dec 4 known, the
rest hidden. `scripts/build_rehearsal.py` builds the table. A `winter` column replaces `this_winter`, because
there are now several "this winters". The training rows are fewer (about 40,000, was about 123,000 to 149,000) to stay
inside our API allowance, and we allow 10 experiments, not 12.

Same Autofit build, agent model, metric (log loss) and the same two lessons in `--context`.

## What we expect

1. Plain TabPFN's rehearsal log loss is closer to its live 0.37 than the practice weeks' 0.12 to 0.17 were.
2. Autofit does not keep a temperature below 1.
3. Autofit's new model beats the plain TabPFN-4 forecasts we already published, on the same 17,304 live station-days.

## How it is judged

- Log loss and Brier score on the same station-days as the scoreboard. A win counts only if the 95% interval of the
  difference excludes zero, resampling whole 2-degree map squares, because neighbouring stations share weather.
- Plain TabPFN on the same rehearsal table is scored too, so we can tell the table's effect from Autofit's.
- We report the result whichever way it goes.

## What this is not

Dec 11 to 18 is a backtest. We had already seen those answers when we designed this, although neither the table
nor the agent has them. The blind test is Dec 24 and Dec 25: the new model's forecasts for both days are
committed today, before NOAA has posted either day.
