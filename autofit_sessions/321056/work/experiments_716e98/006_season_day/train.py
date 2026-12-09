"""Add a single 'day of the snow season' number from doy_sin / doy_cos."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.pipeline import Pipeline

from autofit.core import evaluate, get_model


class SeasonDay(BaseEstimator, TransformerMixin):
    """Days since July 1 (0..365), recovered from the sine/cosine day-of-year columns."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()
        s = pd.to_numeric(X["doy_sin"], errors="coerce")
        c = pd.to_numeric(X["doy_cos"], errors="coerce")
        doy = (np.arctan2(s, c) % (2 * np.pi)) / (2 * np.pi) * 365.25
        X["season_day"] = (doy - 182.0) % 365.25
        return X


pipeline = Pipeline([
    ("season", SeasonDay()),
    ("model", get_model("tabpfn")),
])

evaluate(
    pipeline,
    data_path="train.csv",
    target="target",
    task="classification",
    metric="log_loss",
    experiment_name="season_day",
    description=(
        "Adds one number: how many days into the snow season (counted from July 1) the target date is. "
        "The data only stores the date as two wave-shaped columns, which makes 'later in the winter' hard "
        "to read; a plain day count lets the model follow how snow builds up through the season."
    ),
    based_on="baseline",
    single_fold=False,
    # The folds come from the data's `fold` column.
    timeout=1800,
)
