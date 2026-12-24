"""Numbers and picture for the two exams: page/exams.json, rehearsal/results.json and docs/exams.png. No API calls."""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]; os.chdir(ROOT); sys.path.insert(0, "scripts")
from decide import compare, losses
# The recipes in plain words, with their practice-week log loss from Autofit's own leaderboard (session bd7f26).
RECIPES = {"001_baseline": ("Plain TabPFN, no changes", 0.16791), "004_weight_this_winter": ("Older winters count 0.3 as much", 0.17990),
           "005_snow_features": ("Ready-made snow and melt clues", 0.17296), "006_avg_probabilities": ("Average the final chances (more cautious)", 0.17815),
           "007_sharper_temp085": ("Slightly more confident", 0.16814), "008_no_sign_flip": ("More confident, no random sign flips", 0.17596),
           "009_neighbor_clim": ("More confident + what nearby stations usually see", 0.16872), "010_neighbor_this_winter": ("+ nearby snow so far this winter", 0.16360),
           "011_neighbor_recent_days": ("+ nearby snow in the last 4 days", 0.16460), "012_neighbor_winter_anomaly": ("+ is this winter unusual around here", 0.16550)}
NEAR = {"010_neighbor_this_winter", "011_neighbor_recent_days", "012_neighbor_winter_anomaly"}
live, exam = pd.read_csv("rehearsal/live.csv.gz"), pd.read_csv("rehearsal/exam_rehearsed.csv.gz")
score = lambda d, c: {**{k: round(float(v.mean()), 4) for k, v in losses(d.y.values, d[c].values).items()}, "right_pct": round(100 * float(((d[c] >= .5) == d.y).mean()), 1)}
rows = [{"recipe": n, "label": lab, "nearby": n in NEAR, "practice": round(pr, 4), "rehearsal": score(exam, n)["log_loss"],
         "live": score(live, n)["log_loss"], "live_brier": score(live, n)["brier"]} for n, (lab, pr) in RECIPES.items()]
t = pd.DataFrame(rows); rank = lambda d, c: round(float(d[c].corr(d.live, method="spearman")), 2)
vs = lambda a, b: {k: v for k, v in compare(live.assign(plain=live[a], autofit=live[b])).items()}
res = {"recipes": rows, "rank_match_with_live": {"practice week": rank(t, "practice"), "rehearsal": rank(t, "rehearsal"),
       "practice week, without the three nearby-snow recipes": rank(t[~t.nearby], "practice"), "rehearsal, without them": rank(t[~t.nearby], "rehearsal")},
       "live": {"published plain TabPFN-4": score(live, "plain"), "published Autofit": score(live, "autofit"),
                "rehearsed contender": score(live, "rehearsed"), "plain TabPFN-4 on the rehearsal table": score(live, "001_baseline"),
                "plain TabPFN-4 on the nightly mix, cut to the same size and date": score(live, "control")},
       "contender minus published plain": vs("plain", "rehearsed"), "contender minus plain on the rehearsal table": vs("001_baseline", "rehearsed"),
       "rehearsal table minus nightly mix, same size": vs("control", "001_baseline"), "nightly mix cut down minus published plain": vs("plain", "control"),
       "by day": {d: {"stations": len(q), **{c: score(q, c)["log_loss"] for c in ("plain", "autofit", "rehearsed")}} for d, q in live.groupby("t")}}
Path("rehearsal/results.json").write_text(json.dumps(res, indent=1) + "\n")
Path("page/exams.json").write_text(json.dumps({"rows": rows}, indent=1) + "\n")

INK, MUTE, GREEN, RED = "#18382f", "#536762", "#1d604e", "#a32b29"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 12, "text.color": INK, "axes.labelcolor": MUTE, "xtick.color": MUTE, "ytick.color": MUTE})
fig, ax = plt.subplots(1, 2, figsize=(12, 5.6), sharey=True, facecolor="#fffefa")
for x, c, head, sub in [(ax[0], "practice", "Exam 1: last week's weather", f"Rank match with live: {rank(t, 'practice'):+.2f}. The best grades did worst."),
                        (ax[1], "rehearsal", "Exam 2: six past Decembers", f"Rank match with live: {rank(t, 'rehearsal'):+.2f}. The grades held up.")]:
    x.set_facecolor("#fffefa"); x.grid(color="#e4e9e4", lw=.8); x.set_axisbelow(True)
    for s in x.spines.values(): s.set_visible(False)
    for near, col, mk in [(False, GREEN, "o"), (True, RED, "D")]:
        d = t[t.nearby == near]; x.scatter(d[c], d.live, s=110, c=col, marker=mk, edgecolors="#fffefa", linewidths=1.8, zorder=3)
    b = t[t.recipe == "001_baseline"].iloc[0]
    x.annotate("plain TabPFN", (b[c], b.live), xytext=(-14 if c == "practice" else 6, -22), textcoords="offset points", ha="center" if c == "practice" else "left", fontsize=11)
    x.set_title(head + "\n", loc="left", fontsize=15, fontweight="bold"); x.text(0, 1.03, sub, transform=x.transAxes, color=MUTE, fontsize=12)
    x.set_xlabel("exam error (log loss), lower is better"); x.margins(.12); x.tick_params(length=0); x.locator_params(axis="x", nbins=5)
ax[0].set_ylabel("error on the live days, Dec 11 to 18"); ax[0].set_ylim(.25, .46); ax[0].yaxis.set_major_locator(plt.MultipleLocator(.05))
n = t[t.nearby]
ax[0].annotate("recipes with \"nearby snow\nthis winter\" clues", (n.practice.max(), n.live.mean()), xytext=(16, -4), textcoords="offset points", fontsize=11, va="center")
fig.tight_layout(w_pad=3); fig.savefig("docs/exams.png", dpi=160, facecolor=fig.get_facecolor())
print(json.dumps({k: v for k, v in res.items() if k not in ("recipes",)}, indent=1))
