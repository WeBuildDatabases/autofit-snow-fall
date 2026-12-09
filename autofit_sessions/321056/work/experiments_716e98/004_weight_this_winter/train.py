"""Give older-winter rows less weight than this winter's rows."""
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model

HISTORY_WEIGHT = 0.3


class WinterWeight(BaseEstimator, TransformerMixin):
    """Row weight: 1 for this winter's rows, HISTORY_WEIGHT for older winters."""

    def __init__(self, history_weight=HISTORY_WEIGHT):
        self.history_weight = history_weight

    def fit(self, X, y=None):
        return self

    def fit_transform(self, X, y=None):
        w = np.where(X["this_winter"].fillna(0).values == 1, 1.0, self.history_weight)
        return X.assign(row_w=w)

    def transform(self, X):
        return X.assign(row_w=1.0)


pipeline = Pipeline([
    ("weight", WinterWeight()),
    ("model", get_model("tabpfn", sample_weight_column="row_w")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="weight_this_winter",
    description=(
        "Rows from older winters now count only 0.3 as much as rows from this winter when the "
        "model learns. Winters differ from each other (older winters had snow 42% of the time, "
        "this winter 22%), so leaning on this winter's own rows should match the week we predict better."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
