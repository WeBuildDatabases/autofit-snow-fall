"""Soften predicted probabilities slightly (softmax temperature 1.15)."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model("tabpfn", softmax_temperature=1.15)),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="temp_1_15",
    description=(
        "Same data as the baseline, but the model's snow chances are pulled a little toward 50/50 "
        "(less extreme). This winter differs from past winters, so the model may be too sure of itself; "
        "the score punishes confident mistakes heavily, so softer chances can lower it."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
