"""Sharpen predicted probabilities slightly (softmax temperature 0.85)."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model("tabpfn", softmax_temperature=0.85)),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="temp_0_85",
    description=(
        "Same data as the baseline, but the model's snow chances are pushed a little further from 50/50 "
        "(more decisive). Softer chances made the score worse, and snow on the ground usually stays, "
        "so many cases are near-certain; being a bit more decisive may fit them better."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
