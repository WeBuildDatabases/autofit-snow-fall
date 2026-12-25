"""Give Autofit's saved recipes a harder exam, and check both exams against reality.

For each recipe: run the train.py that Autofit's agent wrote (unchanged), fit it once on the rehearsal table's
training rows, and forecast the rehearsal rows and the live station-days in the same call. Then let Autofit's own
code pick from the rehearsal scores (greedy ensemble, then its `temperature` step).

Run it with Autofit's own Python, after scripts/build_rehearsal.py:
    ~/.local/share/uv/tools/autofit/bin/python scripts/rehearse.py --sessions autofit_sessions
Costs about 22,000 TabPFN tokens per recipe. Finished recipes are saved in rehearsal/ and never paid for twice.
"""
import argparse, json, os
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT)
ap = argparse.ArgumentParser()
ap.add_argument("--session", default="bd7f26"); ap.add_argument("--sessions", default="autofit_sessions")
ap.add_argument("--only", nargs="*"); a = ap.parse_args()
os.environ.setdefault("TABPFN_TOKEN", os.environ.get("TABPFN_ACCESS_TOKEN", ""))
import autofit.core as core
from autofit.core.ensemble import _greedy_select
from autofit.core.postprocess import _temperature_fit, _temperature_transform
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.metrics import log_loss

SKIP = {"002_portfolio_preprocess", "003_portfolio_autocat"}   # Autofit's templates, not the agent's ideas
OUT = Path("rehearsal/chances"); OUT.mkdir(parents=True, exist_ok=True)
tab, live = pd.read_csv("data/rehearsal_train.csv"), pd.read_csv("data/rehearsal_live.csv")
look = pd.read_csv("data/rehearsal_lookup.csv")
feats = [c for c in tab.columns if c not in ("winter", "fold", "y_snow")]
train, val = tab[tab.fold == -1], tab[tab.fold == 0]
ask = pd.concat([val, live], ignore_index=True)


class EachWinter(BaseEstimator, TransformerMixin):
    """Run a recipe's "this winter's neighbours" step once per winter, on that winter's own early reports.
    Rows of older winters, which have no early reports here, get this winter's, as in the original run."""

    def __init__(self, step, winter):
        self.step, self.winter = step, winter

    def fit(self, X, y=None):
        from sklearn.base import clone
        self.fitted_ = {w: clone(self.step).fit(g.assign(this_winter=1), g.y_snow.values) for w, g in look.groupby("winter")}
        return self

    def transform(self, X):
        w = self.winter.loc[X.index].where(lambda s: s.isin(list(self.fitted_)), 2026)
        return pd.concat([self.fitted_[k].transform(g) for k, g in X.groupby(w)]).loc[X.index]


def recipe(path):
    """The pipeline a saved train.py hands to Autofit's evaluate()."""
    got = {}
    real, core.evaluate = core.evaluate, lambda pipeline, **kw: got.update(pipeline=pipeline)
    try:
        exec(compile(path.read_text(), str(path), "exec"), {"__name__": "recipe"})
    finally:
        core.evaluate = real
    return got["pipeline"]


def frame(rows, offset):
    X = rows[feats].copy(); X.index = np.arange(len(rows)) + offset
    return X


exp = next(Path(a.sessions, a.session, "work").glob("experiments_*"))
Xt, Xa = frame(train, 0), frame(ask, len(train))
winter = pd.Series(np.r_[train.winter.values, ask.winter.values], index=np.r_[Xt.index, Xa.index])
names = [d.name for d in sorted(exp.glob("0*")) if d.name not in SKIP]
for n in names:
    f = OUT / f"{n}.npy"
    if f.exists() or (a.only and n not in a.only):
        continue
    if n == "001_baseline":
        from sklearn.pipeline import Pipeline
        pipe = Pipeline([("model", core.get_model("tabpfn"))])
    else:
        pipe = recipe(exp / n / "train.py")
    pipe.steps = [(k, EachWinter(s, winter) if type(s).__name__ == "NeighborThisWinter" else s) for k, s in pipe.steps]
    p = pipe.fit(Xt, train.y_snow.values).predict_proba(Xa)[:, 1]
    np.save(f, p.astype("float32")); print(n, "rehearsal log loss", round(log_loss(val.y_snow, p[:len(val)]), 4), flush=True)

if all((OUT / f"{n}.npy").exists() for n in names):
    P = {n: np.load(OUT / f"{n}.npy").astype(float) for n in names}
    y, k = val.y_snow.values, len(val)
    picked = _greedy_select({n: p[:k] for n, p in P.items()}, lambda q: log_loss(y, q), lower_is_better=True, max_size=20)
    weights = {n: picked.count(n) for n in dict.fromkeys(picked)}
    blend = sum(P[n] * w for n, w in weights.items()) / len(picked)
    two = lambda q: np.c_[1 - q, q]
    step = _temperature_fit(y, None, two(blend[:k]))
    final = _temperature_transform(step, None, two(blend))[1][:, 1]
    out = live[["ID", "t"]].copy(); out["p"] = final[k:].round(6)
    out.rename(columns={"t": "target_date"}).to_csv("rehearsal/forecasts.csv", index=False)
    json.dump({"session": a.session, "weights": weights, "temperature_scale": round(step["scale"], 4),
               "rehearsal_log_loss": {**{n: round(log_loss(y, p[:k]), 5) for n, p in P.items()},
                                      "blend": round(log_loss(y, blend[:k]), 5), "blend_softened": round(log_loss(y, final[:k]), 5)}},
              open("rehearsal/model.json", "w"), indent=1)
    print(open("rehearsal/model.json").read())
