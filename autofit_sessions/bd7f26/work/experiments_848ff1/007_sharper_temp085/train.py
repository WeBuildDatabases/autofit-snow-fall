"""Sharper probabilities via softmax temperature 0.85."""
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
    experiment_name="sharper_temp085",
    description=(
        "Makes the model a bit more confident: its probabilities are pushed slightly "
        "further toward 0 or 1 (temperature 0.85 instead of 1.0). Making it more cautious "
        "scored worse, which hints its answers are a little too timid for this week's data."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
