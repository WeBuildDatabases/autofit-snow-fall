# Autofit snow challenger (work in progress)

An entry for Prior Labs' Advent of TabPFN "Impress the Grandmaster" door, Track B.

Our Door 01 entry ([will_it_snow_for_the_holidays_2026-](https://github.com/WeBuildDatabases/will_it_snow_for_the_holidays_2026-))
issues a forecast every morning: plain TabPFN-4 gives every reporting US and Canadian weather
station a chance of at least 1 inch of snow on the ground 7 days later, and grades each guess
when the day arrives. This repo adds **Autofit as a challenger**: it retrains weekly on the
newest weeks of this winter, both models forecast every night, and a page shows who is
winning, what Autofit changed, and which cities' Christmas odds flipped.

## Status (Dec 7, 2026)

- [x] `scripts/build_table.py`: builds Autofit's training table from the Door 01 pipeline.
- [x] First Autofit session (CLI) on that table: session dc28ac, Dec 7. Validation log loss 0.1191 -> 0.1159, Brier 0.0353 -> 0.0343. Files in `results/autofit_*`.
- [ ] Nightly champion vs challenger forecast + scoring.
- [ ] GitHub Action (nightly schedule + run-now button).
- [ ] "What changed" page section.

## The training table

`python scripts/build_table.py --door01 <path to Door 01 repo>` writes `data/autofit_train.csv`
and `data/questions.csv` (gitignored; rebuilt from NOAA data in a minute or two).

- 100k history rows (winters 2004-05 to 2022-23, Door 01's seed-0 sample) plus this winter's
  station-days with a known outcome. 21 Door 01 features plus `this_winter`.
- `fold` column, read by Autofit as predefined folds: `-1` = always train; `0` = validation,
  the latest 7 target dates. The 7 target dates just before the validation week are dropped,
  so no training answer would have been unknown on a validation row's issue date.
- Dec 7 build: latest target date Dec 4; validation Nov 28 to Dec 4 (28,542 rows, 23% snow);
  training 122,562 rows; 3,608 question rows for Dec 11.

## Planned Autofit run

```bash
export TABPFN_TOKEN=$TABPFN_ACCESS_TOKEN   # same key as Door 01
autofit start data/autofit_train.csv --target y_snow --metric log_loss \
  --max-iterations 12 --max-cost 5 --audience beginner \
  --context "Each row is a weather station on a target date; y_snow = 1 if >= 25 mm of snow is on the ground. Features use only data up to 7 days before. Folds are given: validation is the latest week of this winter; never change them. Lessons from a prior study: winters drift, so this winter's own rows matter more than more history rows; snow that is on the ground tends to stay."
```

Brier score is the Door 01 metric; log loss is the closest built-in proper score.

Cost quotes (free `estimate_cost`): ~54k TabPFN credits per experiment, ~1M per retrain;
~56k per nightly forecast per model. Approved budget: 10M credits through Christmas.

Interface: Autofit CLI.
