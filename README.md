# Snow Showdown: plain TabPFN-4 vs Autofit

An entry for Prior Labs' Advent of TabPFN "Impress the Grandmaster" door, Track B.

**[Showdown page](https://webuilddatabases.github.io/autofit-snow-fall/)**: the live scoreboard, what Autofit tried, and the city forecasts, updated every night.

Our Door 01 entry ([will_it_snow_for_the_holidays_2026-](https://github.com/WeBuildDatabases/will_it_snow_for_the_holidays_2026-))
issues a forecast every morning: plain TabPFN-4 gives every reporting US and Canadian weather
station a chance of at least 1 inch of snow on the ground 7 days later, and grades each guess
when the day arrives. This repo adds **Autofit as a challenger**: it retrains weekly on the
newest weeks of this winter, both models forecast every night, and a page shows who is
winning, what Autofit changed, and which cities' Christmas odds flipped.

**A separate project from Door 01.** Door 01 asks whether TabPFN-4 forecasts better from
10M past rows than from 100k. This entry asks a different question: night after night,
does Prior Labs' Autofit (an agent that builds and tunes TabPFN pipelines) beat plain
TabPFN-4 on this winter's live data? What is new here is the Autofit challenger, the
nightly head-to-head grading, and the showdown page. What is reused from Door 01 is the
NOAA data download, its 21 features, its 100k history sample and its TabPFN-4 forecaster,
which serves as the champion to beat.

## Status (Dec 13, 2026)

- [x] `scripts/build_table.py`: builds Autofit's training table from the Door 01 pipeline.
- [x] First Autofit session (CLI) on that table: session dc28ac, Dec 7. Validation log loss 0.1191 -> 0.1159, Brier 0.0353 -> 0.0343. Files in `results/autofit_*`.
- [x] Nightly champion vs challenger forecast + scoring (`scripts/nightly.py`, runbook in `NIGHTLY.md`).
- [x] Nightly schedule: a scheduled session follows `NIGHTLY.md` each night (no GitHub Action).
- [x] Showdown page with the "what changed" section (`page/`, data from `scripts/page_data.py`).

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

## The Autofit run command

```bash
export TABPFN_TOKEN=$TABPFN_ACCESS_TOKEN   # same key as Door 01
autofit start data/autofit_train.csv --target y_snow --metric log_loss \
  --max-iterations 12 --max-cost 5 --audience beginner \
  --context "Each row is a weather station on a target date; y_snow = 1 if >= 25 mm of snow is on the ground. Features use only data up to 7 days before. Folds are given: validation is the latest week of this winter; never change them. Lessons from a prior study: winters drift, so this winter's own rows matter more than more history rows; snow that is on the ground tends to stay."
```

Brier score is the Door 01 metric; log loss is the closest built-in proper score.

Cost quotes (free `estimate_cost`): ~54k TabPFN credits per experiment, ~1M per retrain;
~56k per nightly forecast per model.

Interface: Autofit CLI.

## Requirements and data

This repo builds on the public Door 01 repo, so set that up first:

1. Clone https://github.com/WeBuildDatabases/will_it_snow_for_the_holidays_2026- next to this repo
   and `pip install -r requirements.txt` from it.
2. Download the input data with Door 01's `python src/download.py --config config.yaml`. It fetches
   NOAA GHCN-Daily (public domain) from AWS Open Data: https://noaa-ghcn-pds.s3.amazonaws.com
   (about https://registry.opendata.aws/noaa-ghcn/).
3. Install Autofit v0.1.2 from https://github.com/PriorLabs/autofit (see `NIGHTLY.md`, step 1).
4. Build the table: `python scripts/build_table.py --door01 <path to Door 01 repo>`.

Environment variables: `TABPFN_TOKEN` (your Prior Labs API key; `TABPFN_ACCESS_TOKEN` also
works), `ANTHROPIC_API_KEY` (Autofit's agent uses Claude), and optionally
`AUTOFIT_SESSION_ROOT` (where new Autofit sessions are written) and `DOOR01` (path to the Door 01
repo for `scripts/page_data.py`, default `~/will_it_snow_for_the_holidays_2026-`). Keep keys in the environment,
never in files.

The full nightly run (forecast both models, grade past forecasts, weekly retrain, page data) is
written up step by step in [`NIGHTLY.md`](NIGHTLY.md). Results are in `results/`, saved Autofit
sessions in `autofit_sessions/`, and the showdown page in `page/`.

**The public page** (`docs/`, served by GitHub Pages) is a standalone copy of `page/index.html`, built by
`python scripts/build_docs.py`. It loads the nightly run's newest `page/*.json` straight from the
`claude/nightly-data` branch, so it stays current without any extra step in the nightly job;
`docs/data/` is a fallback snapshot. Rerun the build only when `page/index.html` changes.

## License

The code in this repository is licensed under the [Apache License 2.0](LICENSE). The NOAA
GHCN-Daily data is public domain. The page loads the Libre Caslon Text and Pinyon Script fonts,
which are under the SIL Open Font License 1.1. The public page bundles d3 v7 (ISC licence, `docs/vendor/d3-LICENSE.txt`).
