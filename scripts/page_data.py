"""Write the page's data files (page/*.json) from results/: scoreboard, city forecasts, Autofit log."""
import json, datetime as dt, math, os
from pathlib import Path
import numpy as np, pandas as pd
R = Path("results"); P = Path("page"); P.mkdir(exist_ok=True)
DOOR = Path(os.environ.get("DOOR01", "/home/user/will_it_snow_for_the_holidays_2026-"))
now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
val = pd.read_csv(R / "baseline_val.csv")
models = [("tabpfn4", "Plain TabPFN-4", "p_tabpfn4")]
if (R / "autofit_val.csv").exists():
    models.append(("autofit", "Autofit", "p_autofit"))
# Autofit's file is in its own row order, so each model is graded against the answers in its own file.
frames = {"p_tabpfn4": val, "p_autofit": pd.read_csv(R / "autofit_val.csv") if len(models) > 1 else None}
y = val.y_snow.values
rows = []
for key, label, col in models:
    f = frames[col]; p = f[col].values; yy = f.y_snow.values
    rows.append({"model": key, "label": label, "status": "graded",
                 "right_pct": round(100 * float(((p >= .5) == (yy == 1)).mean()), 1),
                 "brier": round(float(((p - yy) ** 2).mean()), 4)})
if len(models) == 1:
    rows.append({"model": "autofit", "label": "Autofit", "status": "not run yet", "right_pct": None, "brier": None})
base = float(pd.read_csv("data/autofit_train.csv", usecols=["fold", "y_snow"]).query("fold == -1").y_snow.mean())
rows.append({"model": "guess", "label": "Same guess everywhere", "status": "graded",
             "right_pct": round(100 * float(((base >= .5) == (y == 1)).mean()), 1),
             "brier": round(float(((base - y) ** 2).mean()), 4)})
json.dump({"rows": rows, "meta": [{"label": "Graded week", "value": "Nov 28 - Dec 4, 2026"},
           {"label": "Stations x days graded", "value": str(len(val))}]}, open(P / "scoreboard.json", "w"), indent=1)
# cities: nearest question station to each city, within 40 km
CITIES = [("Anchorage, AK", 61.22, -149.90), ("Minneapolis, MN", 44.98, -93.27), ("Chicago, IL", 41.88, -87.63),
  ("Detroit, MI", 42.33, -83.05), ("Buffalo, NY", 42.89, -78.88), ("Boston, MA", 42.36, -71.06), ("New York, NY", 40.71, -74.01),
  ("Denver, CO", 39.74, -104.99), ("Salt Lake City, UT", 40.76, -111.89), ("Milwaukee, WI", 43.04, -87.91),
  ("Burlington, VT", 44.48, -73.21), ("Portland, ME", 43.66, -70.26), ("Fargo, ND", 46.88, -96.79), ("Duluth, MN", 46.79, -92.10),
  ("Cleveland, OH", 41.50, -81.69), ("Pittsburgh, PA", 40.44, -79.99), ("Des Moines, IA", 41.59, -93.62), ("Omaha, NE", 41.26, -95.93),
  ("Billings, MT", 45.78, -108.50), ("Boise, ID", 43.62, -116.20), ("Spokane, WA", 47.66, -117.43), ("Washington, DC", 38.91, -77.04),
  ("Toronto, ON", 43.65, -79.38), ("Montreal, QC", 45.50, -73.57), ("Winnipeg, MB", 49.90, -97.14), ("Calgary, AB", 51.05, -114.07),
  ("Ottawa, ON", 45.42, -75.70), ("Quebec City, QC", 46.81, -71.21), ("Edmonton, AB", 53.55, -113.49), ("Halifax, NS", 44.65, -63.58)]
q = pd.read_csv(R / "baseline_questions.csv").merge(pd.read_csv("data/questions.csv")[["ID", "lat", "lon"]], on="ID")
af = R / "autofit_questions.csv"
if af.exists(): q = q.merge(pd.read_csv(af)[["ID", "p_autofit"]], on="ID", how="left")
names = {}
for line in open(DOOR / "data/raw/ghcnd-stations.txt"):
    names[line[:11]] = line[41:71].strip().title()
out = []
for city, la, lo in CITIES:
    d = 6371 * np.sqrt((np.radians(q.lat - la)) ** 2 + (np.cos(math.radians(la)) * np.radians(q.lon - lo)) ** 2)
    i = int(d.idxmin())
    if d[i] > 40: continue
    r = q.loc[i]
    pa = r.get("p_autofit")
    out.append({"city": city, "station": names.get(r.ID, r.ID), "km": round(float(d[i]), 1),
                "tabpfn4_pct": round(100 * float(r.p_tabpfn4)),
                "autofit_pct": None if pa is None or pd.isna(pa) else round(100 * float(pa)), "date": str(r.t)[:10]})
json.dump({"rows": out, "meta": [{"label": "Station picked", "value": "nearest reporting station within 40 km of the city centre"}]},
          open(P / "cities.json", "w"), indent=1)
log = {"rows": []}
if (R / "autofit_log.json").exists():
    raw = json.load(open(R / "autofit_log.json"))
    log = {"rows": [{"step": r["step"], "idea": r["idea"], "score": r.get("brier"), "kept": bool(r.get("kept"))} for r in raw["rows"]],
           "meta": [{"label": "Autofit session", "value": raw.get("session", "")}, {"label": "score", "value": "average miss (Brier) on the graded week"}]}
json.dump(log, open(P / "autofit_log.json", "w"), indent=1)
print(json.dumps(rows, indent=1)); print(len(out), "cities"); print(now)
