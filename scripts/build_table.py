"""Build the table Autofit learns from: this winter's matured station-days + 100k history rows.

fold column (Autofit's predefined folds; negative = always train):
  -1  history rows (winters 2004-05..2022-23) and this-winter rows with target date
      more than 7 days before the validation block
   0  validation: this-winter rows whose target date is in the latest VAL_DAYS days
Rows whose target date falls in the 7-day gap just before the validation block are dropped,
so no training answer would have been unknown on a validation row's issue date.
"""
import argparse, datetime as dt, os, sys
from pathlib import Path
import duckdb, pandas as pd, yaml

ap = argparse.ArgumentParser()
ap.add_argument("--door01", default=os.path.expanduser("~/will_it_snow_for_the_holidays_2026-"))
ap.add_argument("--out", default="data/autofit_train.csv")
ap.add_argument("--questions", default="data/questions.csv")
ap.add_argument("--val-days", type=int, default=7)
a = ap.parse_args()
root = Path(a.door01); sys.path.insert(0, str(root / "src"))
import os; os.chdir(root)
import daily_forecast as dfc
from run_experiments import FEATURES

cfg = yaml.safe_load(open("config.yaml"))
lead = int(cfg["task"]["lead_days"])
con = duckdb.connect(); con.sql("SET memory_limit='6GB'")
today = dt.date.today(); ws = dfc.winter_start_for(today)
dfc.daily_table(con, cfg, ws - dt.timedelta(days=40)); dfc.climatology(con, cfg)
D = dfc.latest_issue_date(con)          # newest day with enough reports = newest known target date
dfc.eligible(con, cfg, ws, D)
cur = dfc.features(con, cfg, f"""SELECT ID, dt AS t, snwd AS snwd_t FROM daily SEMI JOIN elig USING (ID)
    WHERE snwd IS NOT NULL AND dt BETWEEN DATE '{ws}' AND DATE '{D}'""")
q = dfc.features(con, cfg, f"""SELECT ID, DATE '{D + dt.timedelta(days=lead)}' AS t, NULL::DOUBLE AS snwd_t
    FROM daily SEMI JOIN elig USING (ID) WHERE dt = DATE '{D}' AND snwd IS NOT NULL""")
outcomes = cur[["ID", "t", "y_snow"]].copy()  # every known this-winter answer, for grading forecasts
vstart = D - dt.timedelta(days=a.val_days - 1)
gap_lo = vstart - dt.timedelta(days=lead)
t = pd.to_datetime(cur.t).dt.date
cur["fold"] = -1
cur.loc[t >= vstart, "fold"] = 0
cur = cur[(t < gap_lo) | (t >= vstart)].copy()
cur["this_winter"] = 1
hist = dfc.history(cfg); hist["fold"] = -1; hist["this_winter"] = 0
cols = FEATURES + ["this_winter", "fold", "y_snow"]
tab = pd.concat([cur[cols], hist[cols]], ignore_index=True)
keys = cur.loc[cur.fold == 0, ["ID", "t"]].reset_index(drop=True)  # same order as fold-0 rows of tab
os.chdir(Path(__file__).resolve().parents[1])
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
tab.to_csv(a.out, index=False)
keys.to_csv(Path(a.out).with_name("val_keys.csv"), index=False)
outcomes.to_csv(Path(a.out).with_name("outcomes.csv"), index=False)
q["this_winter"] = 1
q[["ID", "t"] + FEATURES + ["this_winter"]].to_csv(a.questions, index=False)
print(f"latest target date {D}; val {vstart}..{D}; gap {gap_lo}..{vstart - dt.timedelta(days=1)} dropped")
print(tab.groupby("fold").agg(rows=("y_snow", "size"), snow=("y_snow", "mean")))
print(f"questions for {D + dt.timedelta(days=lead)}: {len(q):,}")
