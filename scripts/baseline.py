"""Plain TabPFN-4 on Autofit's exact table: train on fold -1, grade on fold 0, forecast the questions.
Also scores two no-skill yardsticks (snow-on-ground-today persistence, and the training snow rate).
Writes results/baseline_val.csv (per-row probabilities) and results/baseline.json."""
import re
import argparse, json, os, sys
import numpy as np, pandas as pd
from sklearn.metrics import brier_score_loss, log_loss
ap = argparse.ArgumentParser(); ap.add_argument("--quote", action="store_true"); a = ap.parse_args()
os.environ.setdefault("TABPFN_TOKEN", os.environ.get("TABPFN_ACCESS_TOKEN", ""))
from tabpfn_client import TabPFNClassifier
from tabpfn_client.cost import estimate_cost
import tabpfn_client as tc
tab = pd.read_csv("data/autofit_train.csv"); q = pd.read_csv("data/questions.csv")
feats = [c for c in tab.columns if c not in ("fold", "y_snow")]
tr, va = tab[tab.fold == -1], tab[tab.fold == 0]
X_eval = pd.concat([va[feats], q[feats]])
cost = float(estimate_cost(tr[feats].astype("float32"), X_eval.astype("float32"), model_version="v4").estimated_cost)
print(f"quote: {cost:,.0f} credits"); 
if a.quote: sys.exit()
u0 = tc.get_api_usage()
m = TabPFNClassifier(random_state=0); m.fit(tr[feats].astype("float32"), tr.y_snow)
p = m.predict_proba(X_eval.astype("float32"))[:, 1]
pv, pq = p[:len(va)], p[len(va):]
u1 = tc.get_api_usage()
y = va.y_snow.values
pers = (va["snwd_issue"].values >= 25).astype(float) if "snwd_issue" in va else None
used = lambda u: int(re.search(r"used (\d+)", str(u)).group(1))
res = {"rows_train": len(tr), "rows_val": len(va), "credits_quote": cost, "credits_used": used(u1) - used(u0),
       "tabpfn4": {"brier": brier_score_loss(y, pv), "log_loss": log_loss(y, np.clip(pv, 1e-6, 1-1e-6))},
       "base_rate": {"brier": brier_score_loss(y, np.full_like(pv, tr.y_snow.mean()))}}
os.makedirs("results", exist_ok=True)
out = va[["fold", "y_snow"]].copy(); out["p_tabpfn4"] = pv; out.to_csv("results/baseline_val.csv", index=False)
qq = q[["ID", "t"]].copy(); qq["p_tabpfn4"] = pq; qq.to_csv("results/baseline_questions.csv", index=False)
json.dump(res, open("results/baseline.json", "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
