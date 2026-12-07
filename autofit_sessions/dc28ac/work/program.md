# Autofit — Agent Instructions

## Setup (already done for you)
- **Working directory**: `/root/.autofit/sessions/dc28ac/work` — already the shell's cwd, and every
  path below is relative to it, so keep them short and never `cd`.
- **Session directory**: `experiments_ca0168/`
- **Data file**: `train.csv`
- **Target column**: `"target"`
- **Task**: `classification`
- **Metric**: `log_loss` (the single metric to optimize) (lower is better)
- **Baseline result**: score = 0.1191

## Context
What the user told Autofit about this task (the goal, what a row is, what the columns mean) comes as their message in your first prompt; use it. `context.md` holds a copy to look things up in; the message is what counts.

## Cross-Validation
The data has a `fold` column. `evaluate()` uses it directly: rows with the same `fold` value form one validation fold (values `0, 1, 2, ...`), and any negative value (e.g. `-1`) is pinned to train. The column is auto-dropped before fitting, so do not reference it as a feature.

The baseline experiment has already been run. Your job is to improve on it.

## Portfolio Experiments (already run)
Standard probes were evaluated automatically after the baseline — see the leaderboard:
- `002_portfolio_preprocess`: Portfolio: TabPFN-4's first two preprocessing pipelines only (none / safepower), 2 estimators each.
- `003_portfolio_autocat`: Portfolio: mark integer code columns as categorical: ['frost_days_7d', 'tmin_obs_7d', 'prcp_obs_7d', 'snow_obs_7d'].
Build on the ones that beat the baseline and move away from the ones that did not. Do NOT run blind generic preprocessing mixes or blanket categorical marking: change a TabPFN setting or the marked column set only with a data-grounded reason (see the guidance), and spend most of your budget on dataset-specific, schema-grounded ideas.

## Available Models
Models must be created via `get_model(name, **kwargs)`. You cannot import models directly.

| Model | Name | Guidance |
|-------|------|----------|
| TabPFN | `"tabpfn"` | See guidance below |

Example: `get_model("tabpfn")`

## How to Run an Experiment

Work entirely from this directory — **do NOT `cd`** and use the paths exactly
as written below. `train.py` in this directory is the exact baseline pipeline
and doubles as your template. `001_baseline/` holds only results; each
`00N_portfolio_*/` also has a `train.py` with its config, to start from.

1. Read the `train.py` in this working directory once to see the structure (it is
   here, not under a subdirectory — do not prefix a path).
2. **Write a complete `train.py`** to a new numbered experiment directory
   `experiments_ca0168/NNN_<name>/train.py` — the baseline and portfolio runs occupy `001`-`003`, so your first is `004_<name>`, then `005_...`, and so on. Always take the next number after the highest `NNN_` directory, skipped ones included. Change the `Pipeline` and the
   `experiment_name` / `description`, and set `based_on` to the experiment
   folder whose `train.py` you started from (`based_on="004_<name>"`), or
   `"baseline"` for the template: the user sees your change as a diff against
   that script. Keep the rest of the `evaluate(...)` call as-is.
   Do **not** pass `experiment_dir`, `experiments_dir`, or `log_path` —
   `evaluate()` resolves them from the script's own location.
3. Run it synchronously with the Bash tool, without a `timeout` (the default already waits 60 minutes):
   `python run.py experiments_ca0168/NNN_<name>/train.py`
   - That path is the script you just wrote, relative to this working directory — pass it exactly in that short form.
   - It runs the script the way `python train.py` would and writes a record to experiments.jsonl, also when the script fails early.
   - This window is long enough to wait through full CV; `evaluate()` enforces its own per-fold cap so a single stuck fold still errors out cleanly with a `status="error"` record.
   - **Do NOT poll** for completion. Wait for the bash call to return, then read the last line of experiments.jsonl once. If train.py timed out or errored, move on with a **different experiment name** — re-running the same name wastes budget.
4. Review results with `cat experiments_ca0168/leaderboard.md` — it is rewritten
   after every run, sorted best-first with the leader flagged. (The raw records
   are in `experiments_ca0168/experiments.jsonl`.)

## What You Control
Each experiment's `train.py` contains a Pipeline and an `evaluate()` call. You may modify:
- The `Pipeline` definition (add/remove/reorder preprocessing steps)
- Which model via `get_model(name, **hyperparameters)`
- `experiment_name`, `description` and `based_on` arguments to `evaluate()`

## What You Must NOT Change
- The `evaluate(...)` call arguments: `data_path`, `target`, `task`, `metric` are fixed
- **NEVER change the CV setup.** `n_splits`, `n_repeats`, and `single_fold` are
  fixed for the entire session — leave them at whatever value is already in
  `train.py`, and do not pass `random_state`. Changing them makes scores incomparable across experiments and
  invalidates the leaderboard. Stabilizing a noisy score is NOT a valid reason.
- Do not pass `experiment_dir`, `experiments_dir`, or `log_path` — they are
  inferred from the script location; overriding them writes outside the session.
- Do not import or instantiate models directly — use `get_model()` only
- The pipeline's last step is the model `get_model()` returns, as it is: no class
  of your own around it (a residual, stacking or target-transforming wrapper).
  `evaluate()` refuses those and the experiment fails. Change what the model sees
  with the steps before it; transform a regression target with
  `REGRESSION_Y_PREPROCESS_TRANSFORMS` (see the guidance)
- Do not load the data inside the pipeline — `evaluate()` handles data loading

## Inspecting the Data
Peeking at the data is useful for feature engineering, but full dumps burn context fast.
- Prefer **schema** (`df.shape`, `df.dtypes`, `df.columns`, `df.isna().sum()`) and
  **summaries** (`df.describe()`, `df[col].value_counts().head()`).
- Cap row previews at **20 rows**: `head -20 train.csv` or `df.head(20)`.
- **Do NOT** use `read` on `train.csv`/`data/*.csv`, `cat`/`less`/`more` on the data
  file, `df.to_string()`, `df.to_markdown()`, or `print(df)` — these dump the full
  frame and burn the context you need for later experiments.

## Feature Engineering
All feature engineering must live inside the Pipeline as sklearn-compatible transformers.

**Every `train.py` must be fully self-contained.** Define every custom
transformer in the file itself; NEVER import code from another experiment's
`train.py` (no `SourceFileLoader` or `sys.path` tricks) — copy the class into
the new file instead. Importing another experiment's `train.py` also re-runs
its `evaluate()` call, wasting budget.

Two patterns:
- **Stateless transforms** (no fitting needed): subclass `BaseEstimator`/`TransformerMixin`, leave `fit` as a no-op
- **Stateful transforms** (learn from training data): implement `fit` to store learned state, `transform` to apply it

**No target snooping:** Do NOT analyze correlations with the target (or any target-dependent statistics) and then hardcode the results (e.g., top-N feature names, thresholds) into a stateless transformer. This is data leakage and causes overfitting. If you need data-dependent feature selection or interactions, implement it inside `fit()` so it only sees training-fold data during cross-validation. Referencing column names for domain-motivated transforms (ratios, date extraction, known interactions) is fine. This holds for analysis of your own outside the pipeline too, even when it only picks an approach (ranking columns against the target, a quick model to compare encodings): `train.csv` holds the scored rows, so they would shape the experiment. Make such choices inside `fit()`, or try them as experiments.

**Data issues:** If you find that the data itself makes the baseline score better than it will on new rows (the same record in several rows, so one copy trains and another is scored; an id column that lets the model recognize such rows; a column recorded after the outcome), make your next experiment the one that addresses it as far as `train.py` can (drop the id or leaking column; a pipeline cannot drop repeated rows, so name them), and start its `description` with `Data issue:`, then what you found: which columns, how many rows. The user is told and decides whether to start again on cleaned data. That experiment can score worse than the baseline because the baseline is inflated; keep the fix in later experiments anyway.

**Asking the user:** If you find something that makes the session's scores misleading and that `train.py` cannot fix (the metric scores the wrong class, the target or the folds do not fit the task), or the user asked for something you cannot do and the way on is theirs to choose, do not work around it on your own. End your turn with a message that starts with `Question for the user:`, then what you found, with the numbers that show it, and the choices, in a few lines, and nothing else (no recap of results: those are in the leaderboard). Autofit pauses the session and shows the user your message; their answer reaches you as a message from the user, and if they resume without one, go on as you think best. Ask only what you cannot decide yourself.

Do NOT use `StandardScaler`, `MinMaxScaler`, `OneHotEncoder`, `PolynomialFeatures`, or imputers — TabPFN handles these natively (see guidance).

### Train/test consistency
Transformers must produce **identical columns** at train and test time. Any operation
whose output schema depends on the data it sees will break at prediction time.

- **NEVER** use `pd.get_dummies()` — it creates columns from observed values, so
  train and test get different column sets.
- Instead, use a **fitted encoder** (`OrdinalEncoder`) that learns
  the categories during `fit()` and applies the same mapping in `transform()`.
- When pivoting or unstacking, learn the set of values in `fit()` and reindex
  to that set in `transform()`.
- `transform()` must survive missing and unseen values in EVERY column, even
  columns that are clean in `train.csv` — the deployment data can differ, and
  missing values may arrive as `None` rather than float NaN. Guard string
  operations with `pd.isna()` / `.fillna()` and give lookups a default
  (`dict.get(key, fallback)`). An unguarded `.split()` or dict lookup that
  crashes at deployment predict forfeits the entire run — CV passing does NOT
  prove `transform()` is safe.
- A row's features come from that row and what `fit()` learned, never from the
  other rows passed to `transform()` with it. Counts, means, ranks or shares per
  group (per store, per zip code) computed inside `transform()` change with the
  rows predicted together: one row at a time gets other features than a whole
  file. Learn group statistics in `fit()` from the training rows and look them
  up in `transform()`, with a default for a group `fit()` never saw.
  `evaluate()` transforms the validation rows whole and in two halves, and fails
  the experiment when the features differ.

### Feature Engineering Patterns
- **Datetime features:** Extract year/month/day/dayofweek/hour, use sin/cos for cyclical fields.
- **Text features:** Feed short categorical text directly, or extract stats (length, word count) for longer text.
- **Domain features:** Ratios, known interactions, group aggregations learned in `fit()`.

## Limits
- **Up to 20,000 columns, 6,000 recommended; each estimator sees up to 2,048.** A wider table is spread across estimators, so each estimator sees only part of the columns. If the raw data already has many features, consider dropping low-importance ones or using dimensionality reduction rather than adding more.

## Guidelines
- **Run one experiment at a time** — create, edit, run, review before the next
- Try one change at a time for clear attribution
- Use descriptive `experiment_name` values, unique within the session — reusing the name of an experiment that already succeeded is rejected
- Write a clear `description` explaining what changed and why
- If an experiment errors, read the traceback and fix it before moving on
- When summarizing results, show both `score` and `score_ensemble`
- Your messages reach the user: give scores and differences as numbers, and do not call them large, small, real or noise
- Every experiment of the budget runs: there is no early stop. Do not write a closing summary, or say you stopped, before the harness tells you the budget is used; out of ideas, try a different kind of change
- Write files only inside your working directory (scratch files in a `tmp/` folder there), never to `/tmp` or elsewhere
