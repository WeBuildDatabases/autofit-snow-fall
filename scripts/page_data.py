"""Write the page's data files (page/*.json) from results/.

Scoreboard: once nightly forecasts have been graded (results/graded.csv, target dates both models forecast),
it scores those; until then it scores the validation week (baseline_val.csv / autofit_val.csv).
Cities: the latest target date in results/forecasts.csv. Log: results/autofit_log.json in plain words.
"""
import json, datetime as dt, math, os
from pathlib import Path
import numpy as np, pandas as pd
R = Path("results"); P = Path("page"); P.mkdir(exist_ok=True)
DOOR = Path(os.environ.get("DOOR01", os.path.expanduser("~/will_it_snow_for_the_holidays_2026-")))
LABEL = {"tabpfn4": "Plain TabPFN-4", "autofit": "Autofit"}
fmt = lambda d: dt.date.fromisoformat(d).strftime("%b %-d")

def score(p, y):
    return {"right_pct": round(100 * float(((p >= .5) == (y == 1)).mean()), 1), "brier": round(float(((p - y) ** 2).mean()), 4)}

rows = []; period = None; phase = "nightly"
g = pd.read_csv(R / "graded.csv") if (R / "graded.csv").exists() else pd.DataFrame()
if len(g):
    both = g.pivot_table(index=["ID", "target_date"], columns="model", values="p").dropna()
    both = both.join(g.drop_duplicates(["ID", "target_date"]).set_index(["ID", "target_date"]).y_snow)
    if len(both) and {"tabpfn4", "autofit"} <= set(both.columns):
        days = sorted(both.index.get_level_values(1).unique())
        period = f"nightly forecasts for {fmt(days[0])}" + (f" to {fmt(days[-1])}" if len(days) > 1 else "") + f", {len(both):,} station-days"
        for m in ("tabpfn4", "autofit"):
            rows.append({"model": m, "label": LABEL[m], "status": "graded", **score(both[m].values, both.y_snow.values)})
        ytrain = both.y_snow.values
if period is None:
    val = pd.read_csv(R / "baseline_val.csv")
    rows.append({"model": "tabpfn4", "label": LABEL["tabpfn4"], "status": "graded", **score(val.p_tabpfn4.values, val.y_snow.values)})
    if (R / "autofit_val.csv").exists():
        av = pd.read_csv(R / "autofit_val.csv")  # its own row order: graded against its own answers
        rows.append({"model": "autofit", "label": LABEL["autofit"], "status": "graded", **score(av.p_autofit.values, av.y_snow.values)})
    else:
        rows.append({"model": "autofit", "label": "Autofit", "status": "not run yet", "right_pct": None, "brier": None})
    period = f"a practice week, Nov 28 to Dec 4 ({len(val):,} station-days); no nightly forecast has an answer yet"
    phase = "practice"   # Autofit's bar here is its first model (dc28ac), which chose its recipe on this same week
    ytrain = val.y_snow.values
base = float(pd.read_csv("data/autofit_train.csv", usecols=["fold", "y_snow"]).query("fold == -1").y_snow.mean())
rows.append({"model": "guess", "label": "Same guess everywhere", "status": "graded", **score(np.full(len(ytrain), base), ytrain)})
fc = pd.read_csv(R / "forecasts.csv")
tgt = fc.target_date.max()
# Plain-words facts the page shows next to the scoreboard, so its text can't drift from the data.
n_last = int(fc[fc.target_date == tgt].ID.nunique()); n_days = int(fc.target_date.nunique())
coverage = f"The latest run forecast {n_last:,} stations for {fmt(tgt)}. A full day is about 3,600; {n_days} days have been forecast so far."
# Days graded from NOAA's station-by-station files because the bulk files were stuck: say so wherever coverage shows.
if (R / "station_file_days.json").exists():
    newest = pd.read_csv("data/outcomes.csv", usecols=["t"]).t.astype(str).str[:10].max()
    for r in json.load(open(R / "station_file_days.json")):
        if not r["graded"] or r["date"] <= newest: continue
        who = " and ".join(f"{LABEL[m]} was right {s['right_pct']}% of the time" for m, s in sorted(r["scores"].items(), reverse=True))
        coverage += (f" NOAA's bulk files, our usual source, stopped updating, so {fmt(r['date'])} is graded from NOAA's station-by-station files instead: "
                     f"{who} at the {r['reported']:,} of {r['forecast_stations']:,} forecast stations that have reported. That day is not in the scoreboard above.")
autofit_now = ""
if (R / "autofit_log.json").exists():
    raw = json.load(open(R / "autofit_log.json"))
    kept = [r for r in raw["rows"] if r.get("kept")]
    when = fmt(raw["date"]) if raw.get("date") else "its last retrain"
    if [r["step"] for r in kept] == [1]:
        autofit_now = (f"Autofit's current model, trained {when}, is the plain recipe: none of its {len(raw['rows']) - 1} experiments "
                       "beat it that week. Until the next retrain the two forecasters differ only in how fresh their lessons are.")
    else:
        autofit_now = f"Autofit's current model, trained {when}, blends {len(kept)} of the {len(raw['rows'])} recipes it tried."
for r in rows: r.update(period=period, phase=phase, coverage=coverage, autofit_now=autofit_now)
json.dump({"rows": rows}, open(P / "scoreboard.json", "w"), indent=1)

CITIES = [("Anchorage, AK", 61.22, -149.90), ("Minneapolis, MN", 44.98, -93.27), ("Chicago, IL", 41.88, -87.63),
  ("Detroit, MI", 42.33, -83.05), ("Buffalo, NY", 42.89, -78.88), ("Boston, MA", 42.36, -71.06), ("New York, NY", 40.71, -74.01),
  ("Denver, CO", 39.74, -104.99), ("Salt Lake City, UT", 40.76, -111.89), ("Milwaukee, WI", 43.04, -87.91),
  ("Burlington, VT", 44.48, -73.21), ("Portland, ME", 43.66, -70.26), ("Fargo, ND", 46.88, -96.79), ("Duluth, MN", 46.79, -92.10),
  ("Cleveland, OH", 41.50, -81.69), ("Pittsburgh, PA", 40.44, -79.99), ("Des Moines, IA", 41.59, -93.62), ("Omaha, NE", 41.26, -95.93),
  ("Billings, MT", 45.78, -108.50), ("Boise, ID", 43.62, -116.20), ("Spokane, WA", 47.66, -117.43), ("Washington, DC", 38.91, -77.04),
  ("Toronto, ON", 43.65, -79.38), ("Montreal, QC", 45.50, -73.57), ("Winnipeg, MB", 49.90, -97.14), ("Calgary, AB", 51.05, -114.07),
  ("Ottawa, ON", 45.42, -75.70), ("Quebec City, QC", 46.81, -71.21), ("Edmonton, AB", 53.55, -113.49), ("Halifax, NS", 44.65, -63.58)]
w = fc[fc.target_date == tgt].pivot_table(index="ID", columns="model", values="p").reset_index()
st = {}
for line in open(DOOR / "data/raw/ghcnd-stations.txt"):
    st[line[:11]] = (float(line[12:20]), float(line[21:30]), line[41:71].strip().title())
w["lat"] = w.ID.map(lambda i: st[i][0]); w["lon"] = w.ID.map(lambda i: st[i][1])
out = []
for city, la, lo in CITIES:
    d = 6371 * np.sqrt(np.radians(w.lat - la) ** 2 + (math.cos(math.radians(la)) * np.radians(w.lon - lo)) ** 2)
    i = int(d.idxmin())
    if d[i] > 40: continue
    r = w.loc[i]
    pct = lambda k: None if k not in r or pd.isna(r[k]) else int(round(100 * float(r[k])))
    out.append({"city": city, "station": st[r.ID][2], "km": round(float(d[i]), 1),
                "tabpfn4_pct": pct("tabpfn4"), "autofit_pct": pct("autofit"), "date": tgt})
json.dump({"rows": out}, open(P / "cities.json", "w"), indent=1)

log = {"rows": []}
if (R / "autofit_log.json").exists():
    raw = json.load(open(R / "autofit_log.json"))
    log = {"rows": [{"step": r["step"], "idea": r["idea"], "score": r.get("brier"), "kept": bool(r.get("kept"))} for r in raw["rows"]]}
json.dump(log, open(P / "autofit_log.json", "w"), indent=1)
print(json.dumps(rows, indent=1)); print(len(out), "cities for", tgt)

# The forecasts sealed on Dec 24 for Christmas Eve and Christmas Day: page/christmas.json. Never blocks the night.
import subprocess, sys
if Path("data/outcomes.csv").exists():
    subprocess.run([sys.executable, "scripts/grade_christmas.py"], check=False)
