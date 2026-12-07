# Saved Autofit sessions

`dc28ac` is the first Autofit session (Dec 7, 2026). It is enough to run `autofit predict` without retraining:

```bash
mkdir -p /tmp/autofit_sessions && cp -r autofit_sessions/dc28ac /tmp/autofit_sessions/
gunzip /tmp/autofit_sessions/dc28ac/train.pkl.gz    # required: predict reads train.pkl
autofit predict questions_features.csv --session-root /tmp/autofit_sessions -s dc28ac -o preds.csv
```

The input CSV has the training columns only (drop `ID` and `t` from `data/questions.csv`). `proba_1` is the snow probability.

Left out: `work/train.csv` (28 MB copy of `data/autofit_train.csv`; not needed by predict), `host.sock`, `host.lock`.
`train.pkl` (29 MB, the training rows the model conditions on) is stored gzipped (4.4 MB).
Tested: a copy prepared this way reproduced the Dec 11 predictions exactly.
