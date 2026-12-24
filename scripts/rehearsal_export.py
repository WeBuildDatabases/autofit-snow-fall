"""Turn the rehearsal run into the small files the gate, the page and the README read (no API calls).

  rehearsal/exam_<session>.csv.gz   each weekly session's own validation week: plain baseline and final blend
  rehearsal/exam_rehearsed.csv.gz   the six past Decembers: every recipe, plain, and the contender Autofit's code picked
  rehearsal/live.csv.gz             the 17,304 graded live station-days: published forecasts, every recipe, the contender
  rehearsal/christmas_forecasts.csv Dec 24 and 25, sealed Dec 24 (this script refuses to change it)

Needs data/ from build_rehearsal.py, rehearsal/chances/ from rehearse.py and rehearsal_control.py, and a checkout of the
claude/nightly-data branch for the published forecasts and saved sessions (--nightly).
"""
import argparse, json, os
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT)
ap = argparse.ArgumentParser(); ap.add_argument("--nightly", default=".", help="checkout of claude/nightly-data"); N = Path(ap.parse_args().nightly)
OUT = Path("rehearsal")

# 1. The weekly sessions' own exams.
for sid, f in [("dc28ac", "autofit_val.csv"), ("321056", "autofit_val_321056.csv"), ("bd7f26", "autofit_val_bd7f26.csv")]:
    exp = next((N / "autofit_sessions" / sid / "work").glob("experiments_*"))
    X, y = pd.read_pickle(N / "autofit_sessions" / sid / "train.pkl.gz"); q = X[X.fold == 0]
    v = pd.read_csv(N / "results" / f); assert (np.asarray(y)[X.fold == 0] == v.y_snow).all()
    v["lat"], v["lon"] = q.lat.values, q.lon.values
    v["plain"], v["autofit"] = np.load(exp / "001_baseline/oof_probas.npy")[0, :, 1].round(5), v.p_autofit.round(5)
    v.rename(columns={"y_snow": "y"})[["ID", "t", "lat", "lon", "y", "plain", "autofit"]].to_csv(OUT / f"exam_{sid}.csv.gz", index=False)

# 2. The rehearsal, and 3. the live days.
P = {p.stem: np.load(p).astype(float) for p in sorted((OUT / "chances").glob("0*.npy"))}
m = json.loads((OUT / "model.json").read_text()); w, b = m["weights"], m["temperature_scale"]
blend = np.clip(sum(P[n] * k for n, k in w.items()) / sum(w.values()), 1e-15, 1 - 1e-15)
contender = blend ** b / (blend ** b + (1 - blend) ** b)      # Autofit's temperature step, for two classes
tab, keys, live = pd.read_csv("data/rehearsal_train.csv"), pd.read_csv("data/rehearsal_keys.csv"), pd.read_csv("data/rehearsal_live.csv")
val = tab.fold == 0; k = int(val.sum())
e = keys[val][["ID", "t"]].assign(lat=tab[val].lat, lon=tab[val].lon, y=tab[val].y_snow, plain=P["001_baseline"][:k].round(5), autofit=contender[:k].round(5))
for n, p in P.items(): e[n] = p[:k].round(5)
e.to_csv(OUT / "exam_rehearsed.csv.gz", index=False)

live["t"] = live.t.astype(str).str[:10]
f = live[["ID", "t", "lat", "lon"]].assign(rehearsed=contender[k:].round(5), control=np.load(OUT / "chances/control_nightly_mix.npy").round(5))
for n, p in P.items(): f[n] = p[k:].round(5)
g = pd.read_csv(N / "results/graded.csv").rename(columns={"target_date": "t", "y_snow": "y"}); a = g[g.model == "autofit"]
pub = g[g.model == "tabpfn4"][["ID", "t", "y", "p"]].rename(columns={"p": "plain"}).merge(a[["ID", "t", "p", "session"]].rename(columns={"p": "autofit"}), on=["ID", "t"])
o = pub.round(5).merge(f, on=["ID", "t"]); assert len(o) == len(pub)
o.sort_values(["t", "ID"])[["ID", "t", "lat", "lon", "y", "session", "plain", "autofit", "rehearsed", "control", *P]].to_csv(OUT / "live.csv.gz", index=False)
sealed = pd.read_csv(OUT / "christmas_forecasts.csv").rename(columns={"target_date": "t"}).merge(f, on=["ID", "t"], suffixes=("", "_now"))
print("sealed Christmas forecasts unchanged:", bool(np.allclose(sealed.rehearsed, sealed.rehearsed_now, atol=2e-5)), len(sealed))
