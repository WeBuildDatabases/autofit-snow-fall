# Snow Showdown: plain TabPFN-4 vs Autofit

An entry for Prior Labs' Advent of TabPFN "Impress the Grandmaster" door, Track B.

**[Showdown page](https://webuilddatabases.github.io/autofit-snow-fall/)**: the live scoreboard, what Autofit tried, and the city forecasts. Forecasts ended Dec 21; grading runs nightly through Dec 29.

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

## Track B at a glance

- **What it does:** a scheduled retrain. Autofit retrains every week on the newest weeks of this
  winter; every night both models forecast the same stations 7 days ahead, every forecast is graded
  once its day has an answer, and the [Showdown page](https://webuilddatabases.github.io/autofit-snow-fall/)
  reports the score, what Autofit changed, and which cities' Christmas odds flipped.
- **Autofit interface:** the Autofit CLI (`autofit start`, `autofit wait`, `autofit predict`), v0.1.2.
- **Trigger without Claude Code:** the nightly forecast, grading and page data are one Python command
  (`scripts/nightly.py`, see [Run it from cron](#run-it-from-cron)). The page reads the results
  straight from the `claude/nightly-data` branch, so anyone can open it with no tools at all.
- **Autofit's session reports:** [Dec 7, session dc28ac](https://webuilddatabases.github.io/autofit-snow-fall/reports/dc28ac.html)
  and [Dec 13, session bd7f26](https://webuilddatabases.github.io/autofit-snow-fall/reports/bd7f26.html)
  (copies in `docs/reports/`; the saved sessions are in `autofit_sessions/` here and on `claude/nightly-data`).

## What Autofit found, honestly

Each retrain has 12 experiments. Scores are on a held-out validation week of this winter (lower is better).

| Session | Validation week | Plain TabPFN (Autofit's baseline) | Autofit's final blend | Gain | What it kept |
|---|---|---|---|---|---|
| dc28ac (Dec 7) | Nov 28 to Dec 4 | log loss 0.1191, Brier 0.0352 | 0.1159, Brier 0.0343 | 2.7% | an "is this winter unusual around here" clue from stations in about 200 km squares, plus averaged probabilities and slightly sharper answers |
| 321056 (Dec 9) | Dec 1 to Dec 7 | log loss 0.1528, Brier 0.0466 | the same | none | nothing beat the baseline in 11 tries, so the final model is plain TabPFN (a mid-week retrain, see below) |
| bd7f26 (Dec 13) | Dec 3 to Dec 9 | log loss 0.1679, Brier 0.0507 | 0.1622, Brier 0.0497 | 3.4% | snow at the nearest stations this winter and over the last 4 days, blended with the plain baseline |

The gains are small. Door 01's TabPFN-4 is already a strong forecaster, and a validation week
is one week of weather. The live, out-of-sample answer is the nightly grading on the page; the
first forecasts get their answers from about Dec 14.

**Steering, before and after.** We gave Autofit two lessons from Door 01 in `--context`
(see the run command below): "this winter's own rows matter more than more history rows" and
"snow that is on the ground tends to stay". Autofit turned both into experiments in both
sessions we have reports for: it weighted this winter's rows more, and it built snow-on-the-ground clues. Neither
idea made the final model: weighting this winter's rows lost both times (0.1193 vs 0.1191, and
0.1799 vs 0.1679), and the snow clues won a little in the first session (0.1176) but were beaten
by a better idea and lost in the second (0.1730). What won was Autofit's own idea in a direction
we had pointed it to: local, this-winter information from nearby stations. We have not run a
session without the context, so there is no clean A/B on the steering itself.

**What didn't work or surprised us.**
- Most experiments made things worse: 7 of 11 on Dec 7, all 11 on Dec 9 and 8 of 11 on Dec 13. On Dec 9 Autofit
  kept the plain baseline rather than force a change. The reports show every experiment.
- A session saved by Autofit 0.1.1 (dc28ac) would not load in 0.1.2, so the Dec 9 night had to retrain
  mid-week. The nightly script now pins Autofit to a release tag.
- `autofit predict` refits each member of the saved ensemble on the TabPFN API, so the challenger
  costs about 3 times the champion each night.
- NOAA posts the newest day only partly, so a day is forecast only once it has enough stations, and
  some nights have nothing new to forecast. Nightly coverage is 1,700 to 3,900 stations, not every station.

## Run it from cron

After the setup in [`NIGHTLY.md`](NIGHTLY.md) (steps 1 and 2), `scripts/cron_nightly.sh` runs the
whole night with no Claude Code session: it downloads the newest NOAA data, rebuilds the table,
forecasts both models, grades past forecasts, rewrites `page/*.json`, and commits and pushes them
to `claude/nightly-data`. The push is what updates the public page.

```bash
# crontab -e: 06:00 UTC each night, with TABPFN_TOKEN set in the cron environment
0 6 * * * TABPFN_TOKEN=... ~/autofit-snow-fall/scripts/cron_nightly.sh >> ~/showdown-cron.log 2>&1
```

A night with nothing new to forecast spends no credits and commits nothing. Tested Dec 13 on a
fresh copy: setup, download, table build, Autofit install and page data ran in about 80 seconds;
that day's forecasts already existed, so it used 0 credits.

`scripts/nightly.py --quote` prints the night's TabPFN credit estimate first. Our own nightly run
is a scheduled session that follows `NIGHTLY.md` and adds the weekly retrain and a short report.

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
