"""Grade the three sealed Christmas Eve forecasts (and the two for Christmas Day) once NOAA has the answers.

Reads rehearsal/christmas_forecasts.csv, sealed Dec 24 before either day was posted, and data/outcomes.csv from the
nightly build. For a day the bulk files can't answer yet, it uses the answers scripts/grade_station_files.py saved
from NOAA's station-by-station files, and labels the station count so the page shows which source was used.
Writes page/christmas.json, which the page shows. No API calls. Called by page_data.py each night.
"""
import json, os
from pathlib import Path
import numpy as np, pandas as pd

os.chdir(Path(__file__).resolve().parents[1])
f = pd.read_csv("rehearsal/christmas_forecasts.csv")
y = pd.read_csv("data/outcomes.csv", usecols=["ID", "t", "y_snow"]).dropna()
y["target_date"] = y.t.astype(str).str[:10]
d = f.merge(y[["ID", "target_date", "y_snow"]], on=["ID", "target_date"]).assign(source="bulk"); rows = []
sf, info = Path("results/station_file_answers.csv"), Path("results/station_file_days.json")
if sf.exists() and info.exists():
    ready = {r["date"] for r in json.loads(info.read_text()) if r["graded"]}
    s = pd.read_csv(sf).dropna(subset=["y_snow"])
    s = s[s.target_date.isin(ready) & (s.target_date > y.target_date.max())]   # bulk answers always win
    if len(s): d = pd.concat([d, f.merge(s[["ID", "target_date", "y_snow"]], on=["ID", "target_date"]).assign(source="station files")], ignore_index=True)
for day, g in d.groupby("target_date"):
    if len(g) < 1000: continue          # wait for a real day's worth of reports
    for m in ("plain", "autofit", "rehearsed"):
        if g[m].isna().any(): continue  # Autofit made no Christmas Day forecast
        p, q = g[m].values, g[m].clip(1e-7, 1 - 1e-7).values; s = g.y_snow.values
        rows.append({"date": day, "model": m, "source": g.source.iloc[0],
                     "stations": len(g) if g.source.iloc[0] == "bulk" else f"{len(g):,} (station files)", "right_pct": round(100 * float(((p >= .5) == s).mean()), 1),
                     "brier": round(float(((p - s) ** 2).mean()), 4), "log_loss": round(float(-(s * np.log(q) + (1 - s) * np.log(1 - q)).mean()), 4)})
Path("page/christmas.json").write_text(json.dumps({"rows": rows}, indent=1) + "\n")
print("Christmas grades:", rows or "no answers yet")
