"""Build the "dress rehearsal" table: Autofit judged on six past Decembers instead of one recent week.

The weekly table (build_table.py) validates on the newest week of this winter. That week was calm, and
the live days that followed were not. Here the validation rows copy the live job six times over:

  fold 0   validation: target dates Dec 11-18 (7 to 14 days after --asof) of winters 2017-18 to 2022-23, 3,000 rows a winter
  fold -1  always train:
             - Nov 15 to Dec 4 of those same six winters (what was known on the issue date of Dec 11)
             - Nov 15 to Dec 31 of winters 2004-05 to 2016-17
             - Nov 15 to Dec 4 of this winter

So each validation winter is seen exactly as this winter is seen live: its early weeks are known, its
Dec 11-18 is not. Nothing from this winter after Dec 4 is in the table.

Also writes data/rehearsal_lookup.csv, every Nov 15 to Dec 4 report of the six validation winters and of this one,
which the "nearby stations this winter" clues are built from (the table itself holds a sample of them),
and data/rehearsal_live.csv: the same station-days the nightly job forecast (results/forecasts.csv),
with features only and no answers, so a model fit on this table can be scored on the same rows.

Needs the Door 01 repo with data/features.parquet (`python src/build_features.py --config config.yaml`).
"""
import argparse, datetime as dt, os, sys
from pathlib import Path
import duckdb, pandas as pd, yaml

ap = argparse.ArgumentParser()
ap.add_argument("--door01", default=os.path.expanduser("~/will_it_snow_for_the_holidays_2026-"))
ap.add_argument("--forecasts", default="results/forecasts.csv", help="the nightly job's forecasts: which station-days to ask")
ap.add_argument("--out", default="data")
ap.add_argument("--asof", default="2026-12-04", help="the last day whose reports the model may learn from (Nov 22 to Dec 23)")
a = ap.parse_args()
HERE = Path(__file__).resolve().parents[1]
os.chdir(HERE)
asked = pd.read_csv(a.forecasts, usecols=["ID", "target_date", "model"]).query("model == 'tabpfn4'")[["ID", "target_date"]].drop_duplicates()
out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
root = Path(a.door01); sys.path.insert(0, str(root / "src")); os.chdir(root)
import daily_forecast as dfc
from run_experiments import FEATURES

cfg = yaml.safe_load(open("config.yaml"))
ASOF = dt.date.fromisoformat(a.asof)   # Dec 4 is the issue date of the first live day, Dec 11
NOW = dfc.winter_start_for(ASOF).year
first, last = ASOF + dt.timedelta(days=7), ASOF + dt.timedelta(days=14)   # the exam: the days a model fit today would forecast
assert dt.date(NOW, 11, 22) <= ASOF <= dt.date(NOW, 12, 23), "the exam must fall inside one November-to-December season"
md = lambda d: d.month * 100 + d.day
if last.year > NOW: last = dt.date(NOW, 12, 31)
con = duckdb.connect(); con.sql("SET memory_limit='6GB'; SET threads=4")
f = ", ".join(FEATURES)
hist = con.sql(f"""
  WITH h AS (SELECT ID, t, winter, {f}, y_snow, month(t) * 100 + day(t) AS md
             FROM '{cfg["paths"]["features"]}' WHERE split = 'train' AND month(t) >= 11),
  p AS (SELECT *, CASE WHEN winter >= 2017 AND md BETWEEN {md(first)} AND {md(last)} THEN 'val'
                       WHEN winter >= 2017 AND md <= {md(ASOF)} THEN 'early'
                       WHEN winter < 2017 THEN 'past' END AS part FROM h),
  r AS (SELECT *, row_number() OVER (PARTITION BY part, winter ORDER BY hash(ID || t::VARCHAR), ID, t) AS k FROM p WHERE part IS NOT NULL)
  SELECT * EXCLUDE (k, md) FROM r
  WHERE k <= CASE part WHEN 'val' THEN 3000 WHEN 'early' THEN 1700 ELSE 1700 END""").df()
ws = dfc.winter_start_for(ASOF)
dfc.daily_table(con, cfg, ws - dt.timedelta(days=40)); dfc.climatology(con, cfg); dfc.eligible(con, cfg, ws, ASOF)
cur = dfc.features(con, cfg, f"""SELECT ID, dt AS t, snwd AS snwd_t FROM daily SEMI JOIN elig USING (ID)
    WHERE snwd IS NOT NULL AND dt BETWEEN DATE '{ws}' AND DATE '{ASOF}'""")
cur = cur.sort_values(["ID", "t"], ignore_index=True); cur["winter"] = NOW
early = con.sql(f"""SELECT ID, t, winter, {f}, y_snow FROM '{cfg["paths"]["features"]}'
    WHERE split = 'train' AND winter >= 2017 AND month(t) >= 11 AND month(t) * 100 + day(t) <= {md(ASOF)} ORDER BY winter, ID, t""").df()
look = pd.concat([early, cur], ignore_index=True)[["winter", "lat", "lon", "doy_sin", "doy_cos", "clim_rate", "y_snow"]]
look.to_csv(out / "rehearsal_lookup.csv", index=False)
cur.assign(this_winter=1)[FEATURES + ["this_winter", "y_snow"]].to_csv(out / "this_winter.csv", index=False)   # for rehearsal_control.py
cur = cur.sample(8000, random_state=0); cur["winter"] = NOW; cur["part"] = "now"
con.register("asked", asked)
live = dfc.features(con, cfg, "SELECT ID, target_date::DATE AS t, NULL::DOUBLE AS snwd_t FROM asked")
live["winter"] = NOW
tab = pd.concat([hist, cur], ignore_index=True).sort_values(["winter", "t", "ID"], ignore_index=True)
tab["fold"] = tab.part.eq("val").map({True: 0, False: -1})
tab["this_winter"] = tab.part.isin(["val", "early", "now"]).astype(int); live["this_winter"] = 1
cols = FEATURES + ["this_winter", "winter"]
tab[cols + ["fold", "y_snow"]].to_csv(out / "rehearsal_train.csv", index=False)
tab[["ID", "t", "part", "winter", "fold"]].to_csv(out / "rehearsal_keys.csv", index=False)
live.sort_values(["t", "ID"])[["ID", "t"] + cols].to_csv(out / "rehearsal_live.csv", index=False)
print(tab.groupby("part").agg(rows=("y_snow", "size"), snow=("y_snow", "mean"), first=("t", "min"), last=("t", "max")))
print(tab[tab.part == "val"].groupby("winter").y_snow.mean().round(3).to_dict())
print(live.groupby("t").size())
