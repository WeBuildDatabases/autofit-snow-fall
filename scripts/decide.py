"""The promotion gate: should this Autofit model replace plain TabPFN-4?

Autofit ranks experiments by one number. It does not say whether the winner's lead is bigger than the luck
of the week it was tested on. This script asks that, and gives a yes or no a nightly job can act on.

A model is promoted only if all three hold on its validation rows, against plain TabPFN on the same exam:
  1. its log loss is lower;
  2. the 95% interval of the difference is below zero (resampling whole 2-degree map squares, because
     neighbouring stations share weather);
  3. the exam covers at least 3 separate winters. One week of one winter is one draw of the weather,
     however many stations it has.

    python scripts/decide.py                      # every saved session, plus how each did on live days
    python scripts/decide.py --session bd7f26     # one session; exit code 0 = promote, 3 = keep plain TabPFN

No TabPFN or Claude calls. Writes rehearsal/decisions.json.
"""
import argparse, json, os, sys
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT)
SQUARE, DRAWS, MIN_WINTERS = 2.0, 4000, 3


def losses(y, p):
    q = np.clip(p, 1e-7, 1 - 1e-7)
    return {"log_loss": -(y * np.log(q) + (1 - y) * np.log(1 - q)), "brier": (p - y) ** 2}


def interval(diff, lat, lon, seed=0):
    """Mean difference and its 95% interval, resampling map squares with replacement."""
    sq = pd.factorize(pd.Series((lat // SQUARE).astype(int).astype(str) + "_" + (lon // SQUARE).astype(int).astype(str)))[0]
    total, n = np.bincount(sq, diff), np.bincount(sq)
    pick = np.random.default_rng(seed).integers(0, len(n), (DRAWS, len(n)))
    means = total[pick].sum(1) / n[pick].sum(1)
    lo, hi = np.quantile(means, [0.025, 0.975])
    return {"diff": round(float(diff.mean()), 5), "low": round(float(lo), 5), "high": round(float(hi), 5)}


def compare(d):
    """d: lat, lon, y, plain, autofit. Negative differences mean Autofit is better."""
    a, b = losses(d.y.values, d.autofit.values), losses(d.y.values, d.plain.values)
    return {"rows": len(d), **{m: {"plain": round(float(b[m].mean()), 4), "autofit": round(float(a[m].mean()), 4),
                                  **interval(a[m] - b[m], d.lat.values, d.lon.values)} for m in a}}


def practice(sid):
    """The session's validation rows, with its plain baseline's and its final model's chances."""
    return pd.read_csv(f"rehearsal/exam_{sid}.csv.gz")


def judge(sid):
    d = practice(sid); r = compare(d); ll = r["log_loss"]
    t = pd.to_datetime(d.t); winters = int((t.dt.year - (t.dt.month < 7)).nunique())
    if (d.plain == d.autofit).all():
        verdict, why = "keep plain", "Autofit found nothing better, so its final model is the plain recipe"
    elif ll["diff"] >= 0 or ll["high"] >= 0:
        verdict, why = "keep plain", "the lead is inside the noise of its own exam"
    elif winters < MIN_WINTERS:
        verdict, why = "keep plain", f"the lead is real for that week, but the exam covers {winters} winter and the rule needs {MIN_WINTERS}"
    else:
        verdict, why = "promote", f"the lead is outside the noise on an exam of {winters} winters"
    return {"session": sid, "exam": f"{t.min():%Y-%m-%d} to {t.max():%Y-%m-%d}", "winters": winters, "practice": r, "verdict": verdict, "why": why}


def live():
    """How each model did on the graded live days, against the plain TabPFN-4 forecasts published at the time."""
    d = pd.read_csv("rehearsal/live.csv.gz", dtype={"session": str})
    out = {sid: {"days": sorted(x.t.unique()), **compare(x)} for sid, x in d.groupby("session")}
    out["rehearsed"] = {"days": sorted(d.t.unique()), **compare(d.assign(autofit=d.rehearsed))}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--session"); args = ap.parse_args()
    ids = [args.session] if args.session else sorted((p.name[5:-7] for p in Path("rehearsal").glob("exam_*.csv.gz")), key=lambda s: (["dc28ac", "321056", "bd7f26", "rehearsed"] + [s]).index(s))
    out, seen = [judge(s) for s in ids], live()
    for r in out:
        r["live"] = seen.get(r["session"])
        ll = r["practice"]["log_loss"]
        print(f"{r['session']}  {r['verdict'].upper()}: {r['why']}\n  practice log loss {ll['plain']} -> {ll['autofit']}  (difference {ll['diff']:+.4f}, 95% {ll['low']:+.4f} to {ll['high']:+.4f})")
        if r["live"]:
            v = r["live"]["log_loss"]; print(f"  live     log loss {v['plain']} -> {v['autofit']}  (difference {v['diff']:+.4f}, 95% {v['low']:+.4f} to {v['high']:+.4f})")
    if not args.session:
        Path("rehearsal/decisions.json").write_text(json.dumps(out, indent=1) + "\n")
    elif out[0]["verdict"] != "promote":
        sys.exit(3)
