"""Experiment template."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model("tabpfn")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="baseline",
    description="Baseline, no preprocessing",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
