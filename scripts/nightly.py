"""Nightly champion vs challenger run.

1. Rebuild the table (scripts/build_table.py): newest known answers, and questions for 7 days ahead.
2. Champion: plain TabPFN-4 fit on every known row of the table, forecasts the questions.
3. Challenger: the latest Autofit session in autofit_sessions/ forecasts the same questions.
4. Append both to results/forecasts.csv; grade every forecast whose target date now has an answer
   (results/graded.csv); then rebuild the page data (scripts/page_data.py).
Use --quote to print the champion's TabPFN credit estimate and stop.
"""
import argparse, datetime as dt, json, os, subprocess, sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT)
ap = argparse.ArgumentParser()
ap.add_argument("--door01", default="/home/user/will_it_snow_for_the_holidays_2026-")
ap.add_argument("--sessions", default="autofit_sessions")
ap.add_argument("--quote", action="store_true")
ap.add_argument("--skip-build", action="store_true")
a = ap.parse_args()
os.environ.setdefault("TABPFN_TOKEN", os.environ.get("TABPFN_ACCESS_TOKEN", ""))
py = sys.executable
if not a.skip_build:
    subprocess.run([py, "scripts/build_table.py", "--door01", a.door01], check=True)
tab = pd.read_csv("data/autofit_train.csv"); q = pd.read_csv("data/questions.csv")
feats = [c for c in tab.columns if c not in ("fold", "y_snow")]
from tabpfn_client import TabPFNClassifier
from tabpfn_client.cost import estimate_cost
import tabpfn_client as tc
cost = float(estimate_cost(tab[feats].astype("float32"), q[feats].astype("float32"), model_version="v4").estimated_cost)
print(f"champion quote: {cost:,.0f} credits")
if a.quote: sys.exit()
target = str(q.t.iloc[0])[:10]
issue = (dt.date.fromisoformat(target) - dt.timedelta(days=7)).isoformat()
fc_path = Path("results/forecasts.csv")
done = pd.read_csv(fc_path) if fc_path.exists() else pd.DataFrame(columns=["issue_date", "target_date", "ID", "model", "p", "session"])
new = []
if not ((done.target_date == target) & (done.model == "tabpfn4")).any():
    m = TabPFNClassifier(random_state=0); m.fit(tab[feats].astype("float32"), tab.y_snow)
    p = m.predict_proba(q[feats].astype("float32"))[:, 1]
    new.append(pd.DataFrame({"issue_date": issue, "target_date": target, "ID": q.ID, "model": "tabpfn4", "p": p, "session": ""}))
    print("champion done;", tc.get_api_usage())
sroot = Path(a.sessions)
sessions = sorted([d for d in sroot.iterdir() if d.is_dir()], key=lambda d: d.stat().st_mtime) if sroot.exists() else []
latest = Path("results/autofit_latest.txt").read_text().strip() if Path("results/autofit_latest.txt").exists() else (sessions[-1].name if sessions else "")
if latest and not ((done.target_date == target) & (done.model == "autofit")).any():
    import gzip, shutil, tempfile
    root = Path(tempfile.mkdtemp(prefix="autofit_sessions_")); sd = root / latest
    shutil.copytree(sroot / latest, sd)
    gz = sd / "train.pkl.gz"
    if gz.exists() and not (sd / "train.pkl").exists():
        with gzip.open(gz) as fi, open(sd / "train.pkl", "wb") as fo: shutil.copyfileobj(fi, fo)
    inp = Path("data/questions.features.csv"); q.drop(columns=["ID", "t"]).to_csv(inp, index=False)
    out = Path("data/questions.autofit.csv")
    subprocess.run(["autofit", "predict", str(inp), "--session-root", str(root), "-s", latest, "-o", str(out)], check=True)
    pr = pd.read_csv(out)
    new.append(pd.DataFrame({"issue_date": issue, "target_date": target, "ID": q.ID, "model": "autofit", "p": pr["proba_1"].values, "session": latest}))
    print(f"challenger done with session {latest}")
elif not latest:
    print("no Autofit session yet: challenger skipped tonight")
if new:
    done = pd.concat([done] + new, ignore_index=True); done.to_csv(fc_path, index=False)
oc = pd.read_csv("data/outcomes.csv"); oc["target_date"] = oc.t.astype(str).str[:10]
g = done.merge(oc[["ID", "target_date", "y_snow"]], on=["ID", "target_date"])
g = g[g.y_snow.notna()]
g.to_csv("results/graded.csv", index=False)
print(f"graded rows: {len(g):,} over {g.target_date.nunique()} target dates")
subprocess.run([py, "scripts/page_data.py"], check=True)
