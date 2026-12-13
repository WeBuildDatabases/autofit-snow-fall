"""Down-weight rows from earlier winters."""
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model


class WinterWeight(BaseEstimator, TransformerMixin):
    """Rows of this winter count fully, rows of earlier winters count less."""

    def __init__(self, history_weight=0.3):
        self.history_weight = history_weight

    def fit(self, X, y=None):
        return self

    def fit_transform(self, X, y=None):
        w = np.where(X["this_winter"] == 1, 1.0, self.history_weight)
        return X.assign(row_weight=w)

    def transform(self, X):
        return X.assign(row_weight=1.0)


pipeline = Pipeline([
    ("weight", WinterWeight(history_weight=0.3)),
    ("model", get_model("tabpfn", sample_weight_column="row_weight")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="weight_this_winter",
    description=(
        "Keeps every row, but when the model learns, a row from an earlier winter counts "
        "only 0.3 as much as a row from this winter. Snow was much more common in past "
        "winters (42% of rows) than this winter (21%), so leaning on this winter's rows "
        "should give probabilities that fit the current week better."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
