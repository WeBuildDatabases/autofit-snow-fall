# Nightly run (runbook for the scheduled session)

> **Dec 22 to Dec 29, 2026: grading only.** No TabPFN-4 or Autofit calls and no retrain. Skip steps 0
> and 2, and skip the Autofit install in step 1. In place of step 3 run
> `~/venv/bin/python scripts/nightly.py --skip-build --grade-only --door01 ~/will_it_snow_for_the_holidays_2026-`
> (never run `scripts/nightly.py` without `--grade-only`: it would make a new forecast). Then do steps 4 to 6.
> The job runs through Dec 29 (Dan's choice on Dec 22) so Dec 24 and Dec 25 can be graded; NOAA's
> full days arrive about 3 days late. Dec 25 has a TabPFN-4 forecast only, so it is graded in
> `results/graded.csv` but does not enter the two-model scoreboard. Report its score in the summary.

Each night a fresh Claude Code session follows these steps. State lives on the branch
`claude/nightly-data` (forecast history, Autofit sessions, page data); `main` holds the code.

## 0. Budget guard
Stop and report, spending nothing, if the account's TabPFN usage is already above **69M** credits.
Check with `python -c "import tabpfn_client as tc; print(tc.get_api_usage())"`.
Typical costs: ~58k per nightly champion forecast, ~174k per Autofit predict (it refits each of the
saved ensemble's 3 members on the API, so about 3x the champion), ~230k a night in all, ~1M per weekly
retrain. `scripts/nightly.py --quote` prints tonight's estimate; the script also enforces the 69M stop
and prints the credits each step used, so the report can quote them.

## 1. Setup
```bash
cd ~ && for r in autofit-snow-fall will_it_snow_for_the_holidays_2026-; do
  [ -d $r ] || git clone https://github.com/WeBuildDatabases/$r.git; done
cd ~/autofit-snow-fall && git fetch origin && git checkout -B claude/nightly-data origin/claude/nightly-data \
  && git merge --no-edit origin/main
python3 -m venv ~/venv && ~/venv/bin/pip install -q -r ~/will_it_snow_for_the_holidays_2026-/requirements.txt
~/venv/bin/python scripts/nightly.py --ensure-autofit   # installs the pinned Autofit commit
export TABPFN_TOKEN=$TABPFN_ACCESS_TOKEN ANTHROPIC_API_KEY=$AUTOFIT_ANTHROPIC_KEY
export AUTOFIT_SESSION_ROOT=/tmp/autofit_live   # new sessions run here; saved copies live in autofit_sessions/
(cd ~/will_it_snow_for_the_holidays_2026- && ~/venv/bin/python src/download.py --config config.yaml)
~/venv/bin/python scripts/build_table.py --door01 ~/will_it_snow_for_the_holidays_2026-
```
`scripts/nightly.py` checks the installed Autofit before any spend and reinstalls the pinned
commit (945cab6, v0.1.2 with core hash f0d905541551) if it is missing or a different build, so a
change in Autofit's repo can't break the night. A saved model loads only with the exact `core` source
that saved it (see the session's `model_versions.json`): Dec 10's run failed because a fresh install
of `main` had moved on. To move to a newer Autofit, change `AUTOFIT_COMMIT` and `AUTOFIT_CORE_HASH`
there and retrain the same night.
(`ANTHROPIC_API_KEY` itself is hidden from cloud shells, so the key is saved as `AUTOFIT_ANTHROPIC_KEY`.)

## 1b. Christmas grades (Dec 27 to 29)
The grading step also grades the forecasts sealed on Dec 24 (`rehearsal/christmas_forecasts.csv`, never edit it) and writes
`page/christmas.json`, which the page's "The exam" tab shows. In the summary, report the three Christmas Eve scores.

**When the bulk files are stuck** (they stopped updating on Dec 21, 2026, ET), run
`~/venv/bin/python scripts/grade_station_files.py` after `build_table.py` and before `scripts/nightly.py --grade-only`.
It takes about 5 minutes and makes no TabPFN calls. It reads NOAA's station-by-station files for each forecast day the
bulk files can't answer yet, and grades a day once 80% of its forecast stations have reported. These grades stay apart
from the bulk-file grades: `results/station_file_answers.csv`, `results/graded_station_files.csv` and
`results/station_file_days.json`. The page labels them as station-file grades, and `results/graded.csv` and the
scoreboard's scores never include them. Run it on nights the bulk files have moved on too: it then compares the two
sources (`bulk_check` in `station_file_days.json`), and the page switches to the bulk-file grades by itself.
In the summary, give each day's station count, how many forecast stations are missing, and any change.

## 2. Weekly Autofit retrain (Sundays, or when there is no usable session)
From the next retrain on, use `scripts/retrain.py --asof <newest full day>`: it sets the six-winter exam, runs Autofit and
promotes the model only if `scripts/decide.py` says yes. The steps below are how the three December sessions were made.

Run `~/venv/bin/python scripts/nightly.py --ensure-autofit` (so the new session is made by the pinned
release that later nights predict with), `autofit doctor`, then the `autofit start` command in README.md (session root above), then
`autofit wait --timeout 3000` until the fit ends. Afterwards:
- `echo <session id> > results/autofit_latest.txt`
- `autofit predict` on the fold-0 rows of `data/autofit_train.csv` and write `results/autofit_val.csv`
  with columns `ID, t, fold, y_snow, p_autofit` (keys from `data/val_keys.csv`, same row order).
- Write `results/autofit_log.json`: `{"session", "date", "rows": [{"step", "idea", "score", "brier", "kept"}]}`,
  one row per experiment; `idea` in plain words a non-expert understands, `score` = validation log loss,
  `brier` = validation Brier, `kept` = part of the final model.
- Save the session for later nights as autofit_sessions/README.md describes: copy it to
  `autofit_sessions/<id>`, gzip `train.pkl` to `train.pkl.gz`, leave out `work/train.csv`, `host.sock`, `host.lock`.
  `scripts/nightly.py` unpacks it itself before `autofit predict`.
If `autofit predict` fails on a stored session on a weekday, run the retrain instead.

## 3. Forecast, grade, page data
`~/venv/bin/python scripts/nightly.py --skip-build --door01 ~/will_it_snow_for_the_holidays_2026-`
It adds tonight's champion (plain TabPFN-4) and challenger (Autofit) forecasts to `results/forecasts.csv`,
grades every forecast whose day now has an answer (`results/graded.csv`) and rewrites `page/*.json`.

A night with no new issue date is normal. NOAA refreshes the GHCN-Daily bucket once a day, around
00:30 UTC, and the newest day in each refresh is only partly in (on Dec 11 it held Dec 9 with 1,966
US+CA snow-depth reports, against about 4,900 on a full day). A day counts only once it has 2,000
reports and 80% of the usual daily count (`MIN_STATIONS`, `MIN_SHARE` in the Door 01 repo's
`src/daily_forecast.py`), so a half-posted day is left for the next night and the newest usable day
is usually 3 days before the run. A forecast for day D can be graded from about D+3.

## 4. Save
Commit `results/`, `page/`, `autofit_sessions/` and push `claude/nightly-data`.

## 5. Update the results page
Artifact slug `bf29cbc2-4af6-4858-a5b3-754558652059` (Dashboard type). Upload `page/scoreboard.json`,
`page/cities.json` and `page/autofit_log.json` as assets, then `db_write` `update` on
`datasets/scoreboard`, `datasets/cities` and `datasets/autofit_log` setting `source.url` to the new
`/_blob/...` url and `updated: {at: <now, ISO UTC>, by: "Claude"}` (read each with `db_get` first for `ifVersion`).

The page's HTML is the store document `files/index.html`, a copy of `page/index.html` in this repo. The
nightly run does not touch it. When the pipeline changes (data rule, lessons, models, retrain plan,
grading, pages), update the "How it works" tab (`<section id="how">` in `page/index.html`) in the same
change and write the new file to `files/index.html` (`db_get` first for `ifVersion`).
The page has three tabs (`<section id="race">` Scoreboard, `<section id="city">` City forecasts,
`<section id="how">` How it works). Its cover picture is the uploaded asset the stylesheet names
(`/_blob/685d30b4d31c1a4e8b048de954d5f571`); `page/winter.webp` is the same picture, kept here as the source.

## 6. Report
One short line per night. Call out any city whose two forecasts land on different sides of 50% (a flip),
anything that failed, and credits used tonight and in total since Dec 7.
