"""Experiment template."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model(
        "tabpfn",
        categorical_features=["frost_days_7d", "tmin_obs_7d", "prcp_obs_7d", "snow_obs_7d"],
    )),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="portfolio_autocat",
    description="Portfolio: mark integer code columns as categorical: ['frost_days_7d', 'tmin_obs_7d', 'prcp_obs_7d', 'snow_obs_7d'].",
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
