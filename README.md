# Snow Showdown: we changed Autofit's exam, and it changed which recipes win

An entry for Prior Labs' Advent of TabPFN, "Impress the Grandmaster", Track B.
**[Live page](https://webuilddatabases.github.io/autofit-snow-fall/)** · **[Video](https://youtu.be/ov4EV5HlH3A)** · **[Autofit's session report](https://webuilddatabases.github.io/autofit-snow-fall/reports/bd7f26.html)**

Will there be an inch of snow on the ground a week from now? A scheduled job had Autofit retrain on this winter's newest
NOAA data and race plain TabPFN-4 at thousands of US and Canadian weather stations. Every forecast was saved
before the answer was known, then graded against the station's own report.

**The race was a tie. The reason why is the useful part.** Autofit's improved models were 3% better in validation and no better
on live days. So we took ten recipes and gave them a second exam:

![Two charts. On exam 1, one week of this winter, the recipes with the best grades did worst on live days, rank match -0.68. On exam 2, six past Decembers, grades and live results line up, rank match +0.96.](docs/exams.png)

- **Exam 1, the one we had used:** the newest week of this winter. 29,027 rows, but only one week of weather. It ranked the recipes
  *almost backwards* (Spearman -0.68 with live log loss).
- **Exam 2, a dress rehearsal:** the same calendar days in six past winters, each seen as we see this one, with early weeks known and the
  rest hidden. It ranked them *almost exactly* as the live days did (+0.96).
- **A forecaster picked on exam 2** cuts live log loss from 0.370 to 0.275 on the same 17,304 station-days, and has sealed
  forecasts for Christmas Eve and Christmas Day waiting for NOAA's answers.

**If you use Autofit on data that drifts:** a fold with many rows from one week is one draw of the weather. Build the exam to look like the job,
several times over, before you let an agent optimise against it.

## Track B at a glance

| | |
|---|---|
| **What it does** | A scheduled retrain with a judge. Autofit builds a model, a gate decides if it may replace plain TabPFN-4, a nightly job forecasts and grades, and the page reports it. |
| **Run it without Claude Code** | `scripts/retrain.py` (exam, Autofit, verdict), `scripts/cron_nightly.sh` (forecast, grade, publish), or press **Run workflow** on [the gate](https://github.com/WeBuildDatabases/autofit-snow-fall/actions/workflows/gate.yml) in a fork: no keys needed. |
| **Autofit interface** | The CLI, v0.1.2: `autofit start`, `wait`, `predict`. |
| **Autofit's own work** | Three sessions of 12 experiments (Dec 7, 9, 13). Reports: [dc28ac](https://webuilddatabases.github.io/autofit-snow-fall/reports/dc28ac.html), [bd7f26](https://webuilddatabases.github.io/autofit-snow-fall/reports/bd7f26.html). |
| **What ran live** | Head-to-head forecasts for 8 days, Dec 11 to 24. Forecasting ended Dec 21; grading runs through Dec 29. |
| **Found in Autofit** | A leaderboard that can't tell a lead from luck: [issue write-up with a repro](rehearsal/AUTOFIT_ISSUE.md). |

## The gate: may this model go live?

Autofit ranks experiments by one number. `scripts/decide.py` asks whether the winner's lead is bigger than luck, and answers yes or no.
To be promoted, a model must beat plain TabPFN on the same exam, by more than the noise (95% interval, resampling whole map
squares because neighbours share weather), on an exam that covers at least three winters.

```
$ python scripts/decide.py        # shortened
dc28ac     KEEP PLAIN: the lead is real for that week, but the exam covers 1 winter and the rule needs 3
321056     KEEP PLAIN: Autofit found nothing better, so its final model is the plain recipe
bd7f26     KEEP PLAIN: the lead is inside the noise of its own exam      (live: worse by 0.029 log loss)
rehearsed  PROMOTE:    the lead is outside the noise on an exam of 6 winters
```

`bd7f26` is the case for having one. We put it live on Dec 13 because it was 3.4% better. It was then worse than plain TabPFN-4 on
both days it was graded, and cost about three times as much to run. We wrote the gate after seeing that, so it has yet to face a new session.

```bash
python scripts/retrain.py --asof 2026-12-14   # build the exam, run Autofit, judge it; exit 0 = promoted, 3 = kept
```

If the verdict is yes, the session is filed and the nightly job uses it that night. If not, nothing changes. Verdicts are kept in
`results/promotions.jsonl`.

## The dress rehearsal in detail

[The plan](rehearsal/PLAN.md) was committed before the run, and [every number](rehearsal/results.json) is rebuilt by `scripts/rehearsal_figure.py`.

| On the 17,304 live station-days | Log loss | Brier | Right |
|---|---|---|---|
| Plain TabPFN-4, as published | 0.370 | 0.0863 | 89.6% |
| Autofit, as published | 0.365 | 0.0865 | 89.6% |
| Plain TabPFN-4 on the nightly mix, cut to 40,300 rows ending Dec 4 (control) | 0.308 | 0.0834 | 89.9% |
| Plain TabPFN-4 on the rehearsal table (40,300 rows) | **0.273** | **0.0807** | 89.8% |
| Rehearsed forecaster: Autofit's blend and temperature step, chosen on exam 2 | 0.275 | 0.0813 | 89.9% |

**What we expected, and what happened**

| Written before the run | Result |
|---|---|
| Plain TabPFN's exam 2 error is closer to its live 0.37 than exam 1's 0.12 to 0.17 | Yes: 0.36 |
| Autofit does not end up sharper than plain | Yes: its temperature step softens (scale 0.71) |
| The new forecaster beats the published TabPFN-4 | On log loss, yes: -0.095 (95% -0.181 to -0.026). On Brier, not proven: -0.005 (-0.012 to +0.001) |
| Exam 2 ranks the recipes more like live than exam 1 did | Yes: +0.96 against -0.68 |

**Read these before you quote us**
- **The table earned the gain, not the tuning.** Plain TabPFN-4 on the rehearsal table is as good as Autofit's pick. The control says about two thirds of
  the gain came from fewer, older rows and one third from rows shaped like the job. More fresh rows had made the model too sure that calm weather would last.
- **It loses on calm days.** The rehearsed forecaster was worse on Dec 11, 12 and 14 and better on Dec 15 to 18.
- **Dec 11 to 18 is a backtest.** Neither the table nor the model has those answers, but we had seen them when we designed it. The blind
  test is Dec 24 and 25: [sealed in this commit](https://github.com/WeBuildDatabases/autofit-snow-fall/commit/c810a1e) before NOAA posted either day, graded by the nightly job around Dec 27.
- **Three of the ten recipes drive much of the -0.68.** They share one clue, nearby snow this winter. Without them exam 1 scores -0.18 and exam 2 +0.89.
- **Exam 2 and the live column score the same fitted models;** exam 1 grades are Autofit's own, on its Dec 13 table. Seven live days in one December is
  a small sample of weather, and our intervals cover stations, not weeks.
- **The recipes are Autofit's; this session was not.** Autofit's agent could not start on Dec 24 (its Anthropic key was refused by a network policy where we run it), so we
  re-scored recipes its agent wrote on Dec 13. Their code is unchanged. A wrapper points the "this winter" clue at each row's own winter.

**Run it again** (about 235,000 TabPFN tokens; the results are in the repo, so everything after `rehearse.py` is free)

```bash
(cd <Door 01> && python src/build_features.py --config config.yaml)     # 19 winters of features, about 5 minutes
python scripts/build_rehearsal.py --door01 <Door 01> --forecasts <nightly-data>/results/forecasts.csv
AF=~/.local/share/uv/tools/autofit/bin/python
$AF scripts/rehearse.py --sessions <nightly-data>/autofit_sessions && $AF scripts/rehearsal_control.py --door01 <Door 01>
python scripts/rehearsal_export.py --nightly <nightly-data> && python scripts/decide.py && python scripts/rehearsal_figure.py
```

`<nightly-data>` is a checkout of this repo's `claude/nightly-data` branch.

## The live race, day by day

Head-to-head forecasts made a week ahead, for the days NOAA has answers for (as of Dec 22). "Right" means
the forecast was on the correct side of 50%. A lower Brier score is better.

| Day | Stations graded | Autofit session | TabPFN-4 right | Autofit right | TabPFN-4 Brier | Autofit Brier |
|---|---|---|---|---|---|---|
| Dec 11 | 3,293 | dc28ac | 96.2% | 96.1% | 0.0278 | 0.0278 |
| Dec 12 | 2,613 | dc28ac | 95.0% | 94.9% | 0.0344 | 0.0350 |
| Dec 14 | 1,598 | 321056 | 93.9% | 93.9% | 0.0456 | 0.0456 |
| Dec 15 | 1,598 | 321056 | 86.7% | 87.0% | 0.1174 | 0.1164 |
| Dec 16 | 3,535 | bd7f26 | 87.6% | 87.7% | 0.1031 | 0.1051 |
| Dec 17 | 1,489 | 321056 | 77.9% | 77.8% | 0.2012 | 0.1930 |
| Dec 18 | 3,178 | bd7f26 | 85.5% | 85.3% | 0.1216 | 0.1244 |
| **All** | **17,304** | | **89.6%** | **89.6%** | **0.0863** | **0.0865** |

A no-skill guess (the same chance everywhere) is right 69.2% of the time, with a Brier score of 0.2134.

- **They rarely disagree.** The two were on different sides of 50% at only 121 of these 17,304 forecasts,
  and Autofit was right in 58 of them.
- **Autofit's validation gains did not carry over.** Its two improved models (dc28ac and bd7f26) did not
  beat plain TabPFN-4's Brier score on any graded day. Session 321056 is the plain recipe (see below), so its days compare
  the same recipe with older and newer training rows.
- **Still to come:** Christmas Eve is the last head-to-head. The two disagree at 108 of 3,511 stations. NOAA's
  full reports arrive about 3 days late, so we expect the answers around Dec 27.

The [page](https://webuilddatabases.github.io/autofit-snow-fall/) has the current score. The full forecast
history and every graded row are on the `claude/nightly-data` branch, in
[`results/`](https://github.com/WeBuildDatabases/autofit-snow-fall/tree/claude/nightly-data/results).

## What Autofit found in each session

Each retrain has 12 experiments. Scores are on a held-out validation week of this winter (lower is better).

| Session | Validation week | Plain TabPFN (Autofit's baseline) | Autofit's final blend | Gain | What it kept |
|---|---|---|---|---|---|
| dc28ac (Dec 7) | Nov 28 to Dec 4 | log loss 0.1191, Brier 0.0352 | 0.1159, Brier 0.0343 | 2.7% | an "is this winter unusual around here" clue from stations in about 200 km squares, plus averaged probabilities and slightly sharper answers |
| 321056 (Dec 9) | Dec 1 to Dec 7 | log loss 0.1528, Brier 0.0466 | the same | none | nothing beat the baseline in 11 tries, so the final model is plain TabPFN (a mid-week retrain, see below) |
| bd7f26 (Dec 13) | Dec 3 to Dec 9 | log loss 0.1679, Brier 0.0507 | 0.1622, Brier 0.0497 | 3.4% | snow at the nearest stations this winter and over the last 4 days, blended with the plain baseline |

The gains are small. Door 01's TabPFN-4 is already a strong forecaster, and a validation week
is one week of weather. The live, out-of-sample answer is the score above.

**Steering, before and after.** We gave Autofit two lessons from Door 01 in `--context`
(see the run command below): "this winter's own rows matter more than more history rows" and
"snow that is on the ground tends to stay". Autofit turned both into experiments in both
sessions we have reports for: it weighted this winter's rows more, and it built snow-on-the-ground clues. Neither
idea made the final model: weighting this winter's rows lost both times (0.1193 vs 0.1191, and
0.1799 vs 0.1679), and the snow clues won a little in the first session (0.1176) but were beaten
by a better idea and lost in the second (0.1730). What won was Autofit's own idea in a direction
we had pointed it to: local, this-winter information from nearby stations. We have not run a
session without the context, so there is no clean A/B on those hints. The steering that did matter was the exam itself (above).

**What didn't work or surprised us.**
- Most experiments made things worse: 7 of 11 on Dec 7, all 11 on Dec 9 and 8 of 11 on Dec 13. On Dec 9 Autofit
  kept the plain baseline rather than force a change. The reports show every experiment.
- A session saved by Autofit 0.1.1 (dc28ac) would not load in 0.1.2, so the Dec 9 night had to retrain
  mid-week. A saved model loads only with the exact Autofit source that made it, so the nightly script now
  pins Autofit to one commit.
- `autofit predict` refits each member of the saved ensemble on the TabPFN API, so the challenger
  costs about 3 times the champion each night.
- NOAA posts the newest day only partly, so a day is forecast only once it has enough stations, and
  some nights have nothing new to forecast. Coverage is 1,700 to 3,900 stations a day, not every station,
  and Dec 13 and Dec 19 to 23 have no head-to-head forecast.

## Run the night from cron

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

`scripts/nightly.py --grade-only` grades the forecasts already made and never calls TabPFN or Autofit.
Our own job has used it since Dec 22.

`scripts/nightly.py --quote` prints the night's TabPFN credit estimate first. Our own nightly run
is a scheduled session that follows `NIGHTLY.md` and adds the retrain and a short report.

## How it relates to our Door 01 entry

[Door 01](https://github.com/WeBuildDatabases/will_it_snow_for_the_holidays_2026-) asked whether TabPFN-4 forecasts better from 10M past rows than from
100k. This entry asks whether Autofit beats plain TabPFN-4 on live data, and when to believe it. New here: the Autofit challenger, the head-to-head
grading, the page, the rehearsal and the gate. Reused: the NOAA download, 21 features, the 100k history sample and the TabPFN-4 forecaster.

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
written up step by step in [`NIGHTLY.md`](NIGHTLY.md). The newest results and all three saved Autofit
sessions are on the `claude/nightly-data` branch, in `results/` and `autofit_sessions/`; `main` holds the
code, the first session and the first day's forecasts. The showdown page is in `page/`.

**The public page** (`docs/`, served by GitHub Pages) is a standalone copy of `page/index.html`, built by
`python scripts/build_docs.py`. It loads the nightly run's newest `page/*.json` straight from the
`claude/nightly-data` branch, so it stays current without any extra step in the nightly job;
`docs/data/` holds a fallback snapshot and the Christmas Eve map and table, which are final. Rerun the build only when `page/index.html` changes.

## License

The code in this repository is licensed under the [Apache License 2.0](LICENSE). The NOAA
GHCN-Daily data is public domain. The page loads the Libre Caslon Text and Pinyon Script fonts,
which are under the SIL Open Font License 1.1. The public page bundles d3 v7 (ISC licence, `docs/vendor/d3-LICENSE.txt`).
