"""Grade forecasts from NOAA's station-by-station files when its bulk files are stuck. No TabPFN or Autofit calls.

The nightly build reads GHCN-Daily's bulk year files. From Dec 22, 2026 those stopped updating while the
per-station .dly files of the same dataset kept going. For each forecast day the bulk data can't answer yet,
this reads every forecast station's own file and saves, apart from the bulk-file results:
  results/station_file_answers.csv  each station's reading and answer (snwd_mm blank = no usable report yet)
  results/graded_station_files.csv  the forecasts joined to those answers, for days that are full enough
  results/station_file_days.json    how many forecast stations each day covers, and the scores
results/graded.csv and the scoreboard's scores stay bulk-file only. Once the bulk files answer a day, this
regrades it from them and prints what changed. A day is graded only when 80% of its forecast stations have
reported, the same share the nightly build asks for.
Only the end of each file is downloaded (rows run in date order), so a run takes a few minutes.
"""
import argparse, datetime as dt, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd

URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/{}.dly"
THRESHOLD_MM, MIN_SHARE, TAIL_BYTES = 25, 0.8, 16384
os.chdir(Path(__file__).resolve().parents[1])
ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
ANS, GRADED, DAYS = (Path("results") / f for f in ("station_file_answers.csv", "graded_station_files.csv", "station_file_days.json"))


def parse(text, day):
    """Snow depth in mm on `day` (YYYY-MM-DD) from .dly text: None if missing or flagged by NOAA's quality checks."""
    key, k = day[:4] + day[5:7] + "SNWD", int(day[8:]) - 1
    for line in text.splitlines():
        if line[11:21] == key:
            cell = line[21 + 8 * k: 29 + 8 * k]      # value(5) mflag qflag sflag
            v = int(cell[:5])
            return None if v == -9999 or cell[6:7].strip() else v
    return None


def fetch(station):
    r = subprocess.run(["curl", "-sSf", "--retry", "4", "-m", "60", "-r", f"-{TAIL_BYTES}", URL.format(station)], capture_output=True, text=True)
    return station, (r.stdout if r.returncode == 0 else None)


def score(g):
    return {m: {"right_pct": round(100 * float(((x.p >= .5) == (x.y_snow == 1)).mean()), 1),
                "brier": round(float(((x.p - x.y_snow) ** 2).mean()), 4)} for m, x in g.groupby("model")}


fc = pd.read_csv("results/forecasts.csv")
bulk = pd.read_csv("data/outcomes.csv", usecols=["ID", "t", "y_snow"]).dropna()
bulk["target_date"] = bulk.t.astype(str).str[:10]
newest = bulk.target_date.max(); today = dt.date.today().isoformat()
saved = pd.read_csv(ANS) if ANS.exists() else pd.DataFrame(columns=["ID", "target_date", "snwd_mm", "y_snow"])
pending = sorted(d for d in fc.target_date.unique() if newest < d < today)

if pending:
    ids = sorted(fc[fc.target_date.isin(pending)].ID.unique())
    with ThreadPoolExecutor(a.workers) as ex: files = dict(ex.map(fetch, ids))
    failed = [i for i, t in files.items() if t is None]
    print(f"station files: {len(ids):,} read for {', '.join(pending)}; {len(failed)} failed")
    if len(failed) > 0.02 * len(ids): sys.exit("too many downloads failed: keeping the saved answers")
    rows = []
    for d in pending:
        for i in sorted(fc[fc.target_date == d].ID.unique()):
            v = parse(files[i], d) if files[i] else None
            rows.append({"ID": i, "target_date": d, "snwd_mm": v, "y_snow": None if v is None else int(v >= THRESHOLD_MM)})
    new = pd.DataFrame(rows).astype({"snwd_mm": "Int64", "y_snow": "Int64"})
    keep = saved[~saved.target_date.isin(pending)].astype({"snwd_mm": "Int64", "y_snow": "Int64"})
    saved = pd.concat([keep, new], ignore_index=True) if len(keep) else new
    saved.to_csv(ANS, index=False)

days, graded = [], []
for d, s in saved.groupby("target_date"):
    s = s[s.y_snow.notna()]; f = fc[fc.target_date == d]; n = int(f.ID.nunique())
    g = f.merge(s[["ID", "target_date", "snwd_mm", "y_snow"]], on=["ID", "target_date"])
    full = len(s) >= MIN_SHARE * n
    rec = {"date": d, "source": "NOAA station-by-station files", "forecast_stations": n, "reported": len(s), "missing": n - len(s),
           "graded": full, "scores": score(g) if full else {}}
    if full: graded.append(g)
    b = f.merge(bulk[["ID", "target_date", "y_snow"]], on=["ID", "target_date"])
    if d <= newest and len(b):
        both = s.merge(bulk, on=["ID", "target_date"], suffixes=("_station", "_bulk"))
        rec["bulk_check"] = {"stations": int(b.ID.nunique()), "scores": score(b), "answers_changed": int((both.y_snow_station != both.y_snow_bulk).sum())}
    days.append(rec)
if graded: pd.concat(graded).to_csv(GRADED, index=False)
DAYS.write_text(json.dumps(days, indent=1) + "\n")
print(json.dumps(days, indent=1))
