"""Average the 4 sub-models' probabilities instead of their raw scores."""
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

pipeline = Pipeline([
    ("model", get_model("tabpfn", average_before_softmax=False)),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="avg_probs",
    description=(
        "Same data as the baseline. The model is internally 4 slightly different sub-models; here their "
        "final snow chances are averaged directly, instead of averaging their raw scores first. This often "
        "gives better-calibrated chances (less over-confident), which is what the score rewards."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
