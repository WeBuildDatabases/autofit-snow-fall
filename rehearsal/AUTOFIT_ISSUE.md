# For PriorLabs/autofit: the leaderboard can't tell a lead from luck, and one-week folds make that expensive

*Written against `main` at 5f8f685 (Dec 22, 2026) and seen in sessions run with v0.1.2.*

**What happened.** With one predefined fold, Autofit picks the best score and the best blend on the same rows, and the leaderboard, report and
`final_model.json` give only the point scores. The agent is also told not to call a difference noise (`core/prompt.py`). In our session `bd7f26`, the final
blend beat the baseline by 0.0057 log loss (3.4%). Resampling 2-degree map squares gives a 95% interval of -0.0141 to +0.0041. We deployed it. On two live days
(6,713 rows) it was worse than the baseline by 0.029 (+0.017 to +0.044).

**What we expected.** Some sign that the lead was inside the noise, or that a single fold taken from one stretch of time is a thin exam.

**Repro, no API key needed**

```bash
git clone https://github.com/WeBuildDatabases/autofit-snow-fall && cd autofit-snow-fall
pip install numpy pandas && python scripts/decide.py --session bd7f26
```

`rehearsal/exam_bd7f26.csv.gz` holds the session's out-of-fold chances (baseline and final blend) with the answers.

**Suggestions, smallest first**

1. Show a paired interval next to each score: the bootstrapped difference from the baseline on the same out-of-fold rows, with an optional `group`
   column so related rows are resampled together. Everything needed is already saved in `oof_probas.npy`.
2. When a predefined `fold` column has a single validation fold, say so in the setup message and the report: "one fold: differences below X can't be told apart".
3. In `finish`, keep the baseline (or flag the pick) when the interval of the final blend's gain includes zero.
4. The guidance for the `temperature` step says it "tends to change log loss in the fourth decimal". On data that drifts it can matter much more:
   0.362 to 0.346 on our six-winter exam. Worth a line for time-ordered data.

**A smaller one.** `autofit predict` refuses a session saved by a build whose `core` differs, which is safe, but an unpinned install of `main` then strands a
scheduled job overnight (Dec 10 for us). Printing the exact commit to reinstall in that error would fix it; `model_versions.json` stores only a hash of `core`.
