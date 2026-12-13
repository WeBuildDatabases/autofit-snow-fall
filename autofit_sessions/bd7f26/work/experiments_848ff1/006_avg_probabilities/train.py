"""Average the estimators' probabilities instead of their logits."""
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
    experiment_name="avg_probabilities",
    description=(
        "The model is a team of four sub-models. Here their answers are combined by "
        "averaging their final probabilities directly, instead of averaging their raw "
        "scores first. Averaging probabilities tends to give more cautious, less "
        "overconfident answers, which the score used here (log loss) rewards."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
