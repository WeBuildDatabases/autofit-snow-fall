"""Sharper probabilities (temperature 0.85) combined with averaging probabilities."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model("tabpfn", softmax_temperature=0.85, average_before_softmax=False)),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="temp085_avgprobs",
    description=(
        "Combines the two settings that came closest to the baseline: slightly more decisive snow chances "
        "(temperature 0.85) and averaging the 4 sub-models' final chances directly. Each one alone scored "
        "near the baseline; together they may add up."
    ),
    based_on="009_temp_0_85",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
