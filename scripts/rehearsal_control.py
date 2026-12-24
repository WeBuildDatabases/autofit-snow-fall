"""Control for the rehearsal: the nightly job's own mix of lessons, cut to the same size and the same date.

The rehearsal table differs from the nightly table in what it holds, how many rows it has and when it stops.
This fits plain TabPFN-4 on the nightly mix (Door 01's 100,000 history rows and this winter so far, in the same
proportions) with this winter stopped at Dec 4 and the total cut to the rehearsal's 40,300 rows. If this one is
overconfident too, the mix is the cause, not the row count, the date or late-arriving reports.

    ~/.local/share/uv/tools/autofit/bin/python scripts/rehearsal_control.py --door01 <path>     (about 17,000 TabPFN tokens)
"""
import argparse, os
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT)
ap = argparse.ArgumentParser(); ap.add_argument("--door01", default=os.path.expanduser("~/will_it_snow_for_the_holidays_2026-")); a = ap.parse_args()
os.environ.setdefault("TABPFN_TOKEN", os.environ.get("TABPFN_ACCESS_TOKEN", ""))
from autofit.core import get_model
live, now = pd.read_csv("data/rehearsal_live.csv"), pd.read_csv("data/this_winter.csv")
feats = [c for c in live.columns if c not in ("ID", "t", "winter")]
hist = pd.read_parquet(Path(a.door01) / "results/scorecard/cache/hist100k_seed0.parquet").assign(this_winter=0)
size = 40_300; n_now = round(size * len(now) / (len(now) + len(hist)))
tab = pd.concat([now.sample(n_now, random_state=0), hist.sample(size - n_now, random_state=0)], ignore_index=True)
print(f"{n_now:,} rows of this winter to Dec 4, {size - n_now:,} history rows; snow rate {tab.y_snow.mean():.3f}")
p = get_model("tabpfn").fit(tab[feats], tab.y_snow.values).predict_proba(live[feats])[:, 1]
np.save("rehearsal/chances/control_nightly_mix.npy", p.astype("float32"))
